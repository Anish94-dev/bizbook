from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.core.paginator import Paginator
from django.db.models import Q, Max
from django.utils import timezone
from django.conf import settings
import json

from .chat_models import (
    Conversation, ConversationParticipant, Message, ChatSettings, 
    BlockedUser, UserEncryptionKey
)
from .chat_utils import ChatEncryption, KeyManager, MessageProcessor, SecurityUtils

User = get_user_model()


@login_required
def chat_interface(request):
    """Simple chat interface page without encryption"""
    
    # Get user's conversations
    conversations = Conversation.objects.filter(
        participants=request.user
    ).select_related().prefetch_related(
        'participants__user'
    ).order_by('-last_message_at')
    
    context = {
        'conversations': conversations,
        'user': request.user,
    }
    
    return render(request, 'interactions/simple_chat.html', context)


@login_required
def conversation_detail(request, conversation_id):
    """Get conversation details and messages"""
    conversation = get_object_or_404(
        Conversation, 
        id=conversation_id, 
        participants=request.user
    )
    
    # Get messages with pagination
    page = int(request.GET.get('page', 1))
    messages = conversation.messages.select_related('sender').order_by('-sent_at')
    paginator = Paginator(messages, 50)  # 50 messages per page
    messages_page = paginator.get_page(page)
    
    # Mark conversation as read
    participant = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=request.user
    ).first()
    
    if participant:
        participant.mark_as_read()
    
    # Serialize messages for JSON response
    messages_data = []
    for message in messages_page:
        messages_data.append({
            'id': str(message.id),
            'sender': {
                'id': str(message.sender.id),
                'username': message.sender.username,
                'full_name': message.sender.get_full_name(),
                'profile_picture': message.sender.profile_picture.url if message.sender.profile_picture else None,
            },
            'message_type': message.message_type,
            'encrypted_content': message.encrypted_content,
            'content_hash': message.content_hash,
            'sent_at': message.sent_at.isoformat(),
            'is_edited': message.is_edited,
            'edited_at': message.edited_at.isoformat() if message.edited_at else None,
            'reply_to': str(message.reply_to.id) if message.reply_to else None,
            'reactions': message.reactions,
            'file_attachment': message.file_attachment.url if message.file_attachment else None,
        })
    
    # Get conversation participants
    participants_data = []
    for participant in conversation.participants.all():
        if participant != request.user:
            participants_data.append({
                'id': str(participant.id),
                'username': participant.username,
                'full_name': participant.get_full_name(),
                'profile_picture': participant.profile_picture.url if participant.profile_picture else None,
                'is_online': hasattr(participant, 'online_status') and participant.online_status.is_online,
                'last_seen': participant.online_status.last_seen.isoformat() if hasattr(participant, 'online_status') and participant.online_status.last_seen else None,
            })
    
    data = {
        'conversation': {
            'id': str(conversation.id),
            'name': conversation.name,
            'conversation_type': conversation.conversation_type,
            'participants': participants_data,
            'created_at': conversation.created_at.isoformat(),
        },
        'messages': messages_data,
        'has_more': messages_page.has_next(),
        'next_page': messages_page.next_page_number() if messages_page.has_next() else None,
    }
    
    return JsonResponse(data)


@login_required
@require_http_methods(["POST"])
def create_conversation(request):
    """Create a new conversation"""
    try:
        data = json.loads(request.body)
        participant_ids = data.get('participants', [])
        conversation_type = data.get('type', 'direct')
        name = data.get('name', '')
        
        # Validate participants
        participants = User.objects.filter(id__in=participant_ids)
        if not participants.exists():
            return JsonResponse({'error': 'Invalid participants'}, status=400)
        
        # Check if direct conversation already exists
        if conversation_type == 'direct' and len(participant_ids) == 1:
            other_user = participants.first()
            existing_conversation = Conversation.objects.filter(
                conversation_type='direct',
                participants=request.user
            ).filter(participants=other_user).first()
            
            if existing_conversation:
                return JsonResponse({
                    'conversation_id': str(existing_conversation.id),
                    'exists': True
                })
        
        # Create conversation
        conversation = Conversation.objects.create(
            conversation_type=conversation_type,
            name=name if conversation_type == 'group' else '',
        )
        
        # Add current user as owner/admin
        ConversationParticipant.objects.create(
            conversation=conversation,
            user=request.user,
            role='owner' if conversation_type == 'group' else 'member'
        )
        
        # Add other participants
        for participant in participants:
            if participant != request.user:
                ConversationParticipant.objects.create(
                    conversation=conversation,
                    user=participant,
                    role='member'
                )
        
        return JsonResponse({
            'conversation_id': str(conversation.id),
            'exists': False
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def send_message(request):
    """Send a message via HTTP API (alternative to WebSocket)"""
    try:
        data = json.loads(request.body)
        conversation_id = data.get('conversation_id')
        content = data.get('content', '')
        message_type = data.get('message_type', 'text')
        reply_to_id = data.get('reply_to_id')
        
        # Rate limiting
        if SecurityUtils.is_rate_limited(request.user.id, 'send_message', max_requests=60, window_minutes=1):
            return JsonResponse({'error': 'Rate limit exceeded'}, status=429)
        
        # Get conversation
        conversation = get_object_or_404(
            Conversation, 
            id=conversation_id, 
            participants=request.user
        )
        
        # Check if user is blocked
        participants = conversation.participants.exclude(id=request.user.id)
        for participant in participants:
            if BlockedUser.objects.filter(
                blocker=participant, 
                blocked_user=request.user
            ).exists():
                return JsonResponse({'error': 'Message blocked'}, status=403)
        
        # Encrypt message
        recipients = list(participants)
        message_data = MessageProcessor.prepare_message_for_sending(
            request.user, recipients, content
        )
        
        # Create message
        message = Message.objects.create(
            conversation=conversation,
            sender=request.user,
            message_type=message_type,
            encrypted_content=message_data['encrypted_content'],
            content_hash=message_data['content_hash'],
            reply_to_id=reply_to_id
        )
        
        # Update conversation
        conversation.last_message_at = timezone.now()
        conversation.save(update_fields=['last_message_at'])
        
        # Log security event
        SecurityUtils.log_security_event(
            request.user, 
            'message_sent', 
            {'conversation_id': str(conversation_id), 'message_id': str(message.id)},
            request
        )
        
        return JsonResponse({
            'message_id': str(message.id),
            'sent_at': message.sent_at.isoformat(),
            'success': True
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def setup_encryption(request):
    """Setup encryption keys for user"""
    try:
        data = json.loads(request.body)
        password = data.get('password')
        
        if not password:
            return JsonResponse({'error': 'Password required'}, status=400)
        
        # Create encryption keys
        user_key = KeyManager.create_user_keys(request.user, password)
        
        return JsonResponse({
            'success': True,
            'public_key': user_key.public_key,
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def get_user_conversations(request):
    """Get user's conversations list - simplified"""
    conversations = Conversation.objects.filter(
        participants=request.user
    ).prefetch_related('participants__user', 'messages').order_by('-last_message_at')
    
    conversations_data = []
    for conversation in conversations:
        # Get other participants (exclude current user)
        other_participants = conversation.participants.exclude(user=request.user)
        
        # Get last message
        last_message = conversation.messages.order_by('-sent_at').first()
        
        participants_data = []
        for participant in other_participants:
            participants_data.append({
                'id': str(participant.id),
                'user': {
                    'id': str(participant.user.id),
                    'username': participant.user.username,
                    'full_name': participant.user.get_full_name(),
                    'email': participant.user.email
                },
                'joined_at': participant.joined_at.isoformat() if participant.joined_at else None,
            })
        
        conversation_data = {
            'id': str(conversation.id),
            'conversation_type': conversation.conversation_type,
            'title': conversation.title or '',
            'description': conversation.description or '',
            'created_at': conversation.created_at.isoformat(),
            'last_message_at': conversation.last_message_at.isoformat() if conversation.last_message_at else None,
            'participants': participants_data,
            'last_message': {
                'content': last_message.content if last_message else '',
                'sent_at': last_message.sent_at.isoformat() if last_message else None,
                'sender': last_message.sender.username if last_message else ''
            } if last_message else None,
            'unread_count': 0  # Simplified - no unread count for now
        }
        
        conversations_data.append(conversation_data)
    
    return JsonResponse(conversations_data, safe=False)


@login_required
@require_http_methods(["POST"])
def update_chat_settings(request):
    """Update user's chat settings"""
    try:
        data = json.loads(request.body)
        
        chat_settings, created = ChatSettings.objects.get_or_create(user=request.user)
        
        # Update settings
        for key, value in data.items():
            if hasattr(chat_settings, key):
                setattr(chat_settings, key, value)
        
        chat_settings.save()
        
        return JsonResponse({'success': True})
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def block_user(request):
    """Block a user from messaging"""
    try:
        data = json.loads(request.body)
        user_id = data.get('user_id')
        reason = data.get('reason', '')
        
        blocked_user = get_object_or_404(User, id=user_id)
        
        # Create block record
        BlockedUser.objects.get_or_create(
            blocker=request.user,
            blocked_user=blocked_user,
            defaults={'reason': reason}
        )
        
        return JsonResponse({'success': True})
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def unblock_user(request):
    """Unblock a user"""
    try:
        data = json.loads(request.body)
        user_id = data.get('user_id')
        
        BlockedUser.objects.filter(
            blocker=request.user,
            blocked_user_id=user_id
        ).delete()
        
        return JsonResponse({'success': True})
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def search_users(request):
    """Search users for starting new conversations"""
    query = request.GET.get('q', '').strip()
    
    if len(query) < 2:
        return JsonResponse({'users': []})
    
    # Search users
    users = User.objects.filter(
        Q(username__icontains=query) | 
        Q(first_name__icontains=query) | 
        Q(last_name__icontains=query)
    ).exclude(id=request.user.id).exclude(
        # Exclude blocked users
        id__in=BlockedUser.objects.filter(
            blocker=request.user
        ).values_list('blocked_user_id', flat=True)
    )[:10]
    
    users_data = []
    for user in users:
        users_data.append({
            'id': str(user.id),
            'username': user.username,
            'full_name': user.get_full_name(),
            'profile_picture': user.profile_picture.url if user.profile_picture else None,
            'user_type': user.user_type,
        })
    
    return JsonResponse({'users': users_data})


@login_required
@require_http_methods(["DELETE"])
def delete_conversation(request, conversation_id):
    """Delete/leave a conversation"""
    try:
        conversation = get_object_or_404(
            Conversation, 
            id=conversation_id, 
            participants=request.user
        )
        
        # Remove user from conversation
        ConversationParticipant.objects.filter(
            conversation=conversation,
            user=request.user
        ).delete()
        
        # If no participants left, delete conversation
        if not conversation.participants.exists():
            conversation.delete()
        
        return JsonResponse({'success': True})
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def export_chat_data(request):
    """Export user's chat data (GDPR compliance)"""
    try:
        conversations = Conversation.objects.filter(participants=request.user)
        
        # This would need to decrypt messages with user's password
        # For now, returning metadata only
        
        export_data = {
            'user_id': str(request.user.id),
            'export_date': timezone.now().isoformat(),
            'conversations_count': conversations.count(),
            'conversations': []
        }
        
        for conversation in conversations:
            conversation_data = {
                'id': str(conversation.id),
                'type': conversation.conversation_type,
                'created_at': conversation.created_at.isoformat(),
                'participants': [p.username for p in conversation.participants.all()],
                'messages_count': conversation.messages.count(),
            }
            export_data['conversations'].append(conversation_data)
        
        return JsonResponse(export_data)
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
