import json
import asyncio
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.utils import timezone
from .chat_models import Conversation, Message, ConversationParticipant, TypingStatus, OnlineStatus

User = get_user_model()


class SimpleChatConsumer(AsyncWebsocketConsumer):
    """
    Simplified WebSocket consumer for basic chat functionality
    No encryption - simple message sending and receiving
    """
    
    async def connect(self):
        self.user = self.scope["user"]
        if not self.user.is_authenticated:
            await self.close()
            return
        
        # Add user to their personal notification group
        self.user_group_name = f"user_{self.user.id}"
        await self.channel_layer.group_add(
            self.user_group_name,
            self.channel_name
        )
        
        # Update online status
        await self.update_online_status(True)
        
        await self.accept()
        
        # Send initial connection confirmation
        await self.send(text_data=json.dumps({
            'type': 'connection_established',
            'user_id': str(self.user.id),
            'timestamp': timezone.now().isoformat()
        }))

    async def disconnect(self, close_code):
        if hasattr(self, 'user') and self.user.is_authenticated:
            # Remove from notification group
            await self.channel_layer.group_discard(
                self.user_group_name,
                self.channel_name
            )
            
            # Update online status
            await self.update_online_status(False)

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            if message_type == 'send_message':
                await self.handle_send_message(data)
            elif message_type == 'typing_start':
                await self.handle_typing_status(data, True)
            elif message_type == 'typing_stop':
                await self.handle_typing_status(data, False)
            elif message_type == 'mark_read':
                await self.handle_mark_read(data)
            elif message_type == 'join_conversation':
                await self.handle_join_conversation(data)
                
        except json.JSONDecodeError:
            await self.send_error("Invalid JSON format")
        except Exception as e:
            await self.send_error(f"Error processing message: {str(e)}")

    async def handle_send_message(self, data):
        """Handle sending a new message"""
        try:
            conversation_id = data.get('conversation_id')
            content = data.get('content', '').strip()
            
            if not content:
                await self.send_error("Message content cannot be empty")
                return
                
            if not conversation_id:
                await self.send_error("Conversation ID is required")
                return
            
            # Get conversation and verify user is participant
            conversation = await self.get_conversation(conversation_id)
            if not conversation:
                await self.send_error("Conversation not found")
                return
                
            is_participant = await self.is_user_participant(conversation_id, self.user.id)
            if not is_participant:
                await self.send_error("You are not a participant in this conversation")
                return
            
            # Create the message
            message = await self.create_message(conversation, content)
            
            # Get all participants for this conversation
            participants = await self.get_conversation_participants(conversation_id)
            
            # Prepare message data
            message_data = {
                'type': 'new_message',
                'message': {
                    'id': str(message.id),
                    'content': message.content,
                    'sender': {
                        'id': str(message.sender.id),
                        'username': message.sender.username,
                        'full_name': message.sender.get_full_name(),
                    },
                    'conversation_id': str(conversation.id),
                    'sent_at': message.sent_at.isoformat(),
                    'message_type': message.message_type,
                }
            }
            
            # Send to all participants
            for participant in participants:
                user_group = f"user_{participant.user.id}"
                await self.channel_layer.group_send(
                    user_group,
                    {
                        'type': 'chat_message',
                        'message': message_data
                    }
                )
            
            # Update conversation last message info
            await self.update_conversation_last_message(conversation, message)
            
        except Exception as e:
            await self.send_error(f"Failed to send message: {str(e)}")

    async def handle_typing_status(self, data, is_typing):
        """Handle typing indicators"""
        try:
            conversation_id = data.get('conversation_id')
            if not conversation_id:
                return
                
            # Update or create typing status
            await self.update_typing_status(conversation_id, is_typing)
            
            # Get other participants
            participants = await self.get_conversation_participants(conversation_id)
            
            # Send typing status to other participants
            typing_data = {
                'type': 'typing_status',
                'conversation_id': conversation_id,
                'user': {
                    'id': str(self.user.id),
                    'username': self.user.username,
                    'full_name': self.user.get_full_name(),
                },
                'is_typing': is_typing
            }
            
            for participant in participants:
                if participant.user.id != self.user.id:
                    user_group = f"user_{participant.user.id}"
                    await self.channel_layer.group_send(
                        user_group,
                        {
                            'type': 'typing_indicator',
                            'message': typing_data
                        }
                    )
                    
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error handling typing status: {e}", exc_info=True)

    async def handle_mark_read(self, data):
        """Handle marking messages as read"""
        try:
            conversation_id = data.get('conversation_id')
            if not conversation_id:
                return
                
            # Update read status for user
            await self.mark_conversation_read(conversation_id)
            
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error marking messages as read: {e}", exc_info=True)

    async def handle_join_conversation(self, data):
        """Handle joining a conversation"""
        try:
            conversation_id = data.get('conversation_id')
            if not conversation_id:
                return
                
            # Add user to conversation group
            conversation_group = f"conversation_{conversation_id}"
            await self.channel_layer.group_add(
                conversation_group,
                self.channel_name
            )
            
            # Send confirmation
            await self.send(text_data=json.dumps({
                'type': 'conversation_joined',
                'conversation_id': conversation_id
            }))
            
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error joining conversation: {e}", exc_info=True)

    # Channel layer message handlers
    async def chat_message(self, event):
        """Send message to WebSocket"""
        await self.send(text_data=json.dumps(event['message']))

    async def typing_indicator(self, event):
        """Send typing indicator to WebSocket"""
        await self.send(text_data=json.dumps(event['message']))

    async def send_error(self, error_message):
        """Send error message to client"""
        await self.send(text_data=json.dumps({
            'type': 'error',
            'error': error_message,
            'timestamp': timezone.now().isoformat()
        }))

    # Database operations
    @database_sync_to_async
    def get_conversation(self, conversation_id):
        try:
            return Conversation.objects.get(id=conversation_id)
        except Conversation.DoesNotExist:
            return None

    @database_sync_to_async
    def is_user_participant(self, conversation_id, user_id):
        return ConversationParticipant.objects.filter(
            conversation_id=conversation_id,
            user_id=user_id
        ).exists()

    @database_sync_to_async
    def get_conversation_participants(self, conversation_id):
        return list(ConversationParticipant.objects.filter(
            conversation_id=conversation_id
        ).select_related('user'))

    @database_sync_to_async
    def create_message(self, conversation, content):
        return Message.objects.create(
            conversation=conversation,
            sender=self.user,
            content=content,
            message_type='text'
        )

    @database_sync_to_async
    def update_conversation_last_message(self, conversation, message):
        conversation.last_message_at = timezone.now()
        conversation.save(update_fields=['last_message_at'])

    @database_sync_to_async
    def update_typing_status(self, conversation_id, is_typing):
        if is_typing:
            TypingStatus.objects.update_or_create(
                conversation_id=conversation_id,
                user=self.user,
                defaults={'is_typing': True, 'last_typed_at': timezone.now()}
            )
        else:
            TypingStatus.objects.filter(
                conversation_id=conversation_id,
                user=self.user
            ).delete()

    @database_sync_to_async
    def mark_conversation_read(self, conversation_id):
        ConversationParticipant.objects.filter(
            conversation_id=conversation_id,
            user=self.user
        ).update(last_read_at=timezone.now())

    @database_sync_to_async
    def update_online_status(self, is_online):
        if is_online:
            OnlineStatus.objects.update_or_create(
                user=self.user,
                defaults={
                    'is_online': True,
                    'last_seen': timezone.now()
                }
            )
        else:
            OnlineStatus.objects.filter(user=self.user).update(
                is_online=False,
                last_seen=timezone.now()
            )


class SimpleNotificationConsumer(AsyncWebsocketConsumer):
    """
    Simple consumer for real-time notifications
    """
    
    async def connect(self):
        self.user = self.scope["user"]
        if not self.user.is_authenticated:
            await self.close()
            return
        
        # Add to user's notification group
        self.notification_group_name = f"notifications_{self.user.id}"
        await self.channel_layer.group_add(
            self.notification_group_name,
            self.channel_name
        )
        
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, 'notification_group_name'):
            await self.channel_layer.group_discard(
                self.notification_group_name,
                self.channel_name
            )

    async def notification_message(self, event):
        """Send notification to WebSocket"""
        await self.send(text_data=json.dumps(event['message']))


class EngagementConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for real-time content engagement updates (reactions/likes saves counts).
    Clients subscribe to specific content keys and receive updates via channel layer groups.
    Group name format: engagement_{content_type}_{content_id}
    """

    async def connect(self):
        self.user = self.scope.get("user")
        if not self.user or not self.user.is_authenticated:
            await self.close()
            return
        self._eng_groups = set()
        await self.accept()

    async def disconnect(self, close_code):
        # Remove from all subscribed groups
        for grp in list(self._eng_groups):
            await self.channel_layer.group_discard(grp, self.channel_name)
        self._eng_groups.clear()

    async def receive(self, text_data=None, bytes_data=None):
        try:
            if not text_data:
                return
            data = json.loads(text_data)
            msg_type = data.get('type')
            if msg_type == 'subscribe':
                items = data.get('items', [])
                # Validate inputs and cap total groups per connection
                valid_types = {'post', 'reel'}
                added = 0
                for it in items:
                    if len(self._eng_groups) >= 200:
                        break
                    ctype = (it.get('content_type') or it.get('type') or '').lower()
                    cid = str(it.get('content_id') or it.get('id') or '').strip()
                    if not ctype or ctype not in valid_types:
                        continue
                    if not cid or len(cid) > 64:
                        continue
                    group = f"engagement_{ctype}_{cid}"
                    if group not in self._eng_groups:
                        await self.channel_layer.group_add(group, self.channel_name)
                        self._eng_groups.add(group)
                        added += 1
                await self.send(text_data=json.dumps({'type': 'subscribed', 'count': len(self._eng_groups)}))
            elif msg_type == 'unsubscribe':
                items = data.get('items', [])
                for it in items:
                    ctype = (it.get('content_type') or it.get('type') or '').lower()
                    cid = str(it.get('content_id') or it.get('id') or '').strip()
                    if not ctype or not cid:
                        continue
                    group = f"engagement_{ctype}_{cid}"
                    if group in self._eng_groups:
                        await self.channel_layer.group_discard(group, self.channel_name)
                        self._eng_groups.discard(group)
                await self.send(text_data=json.dumps({'type': 'unsubscribed', 'count': len(self._eng_groups)}))
            elif msg_type == 'ping':
                await self.send(text_data=json.dumps({'type': 'pong'}))
        except Exception as e:
            await self.send(text_data=json.dumps({'type': 'error', 'error': str(e)}))

    async def engagement_update(self, event):
        # Forward engagement update to client
        await self.send(text_data=json.dumps({
            'type': 'engagement_update',
            'content_type': event.get('content_type'),
            'content_id': event.get('content_id'),
            'likes_count': event.get('likes_count'),
            'saves_count': event.get('saves_count'),
            'reactions': event.get('reactions'),
        }))
