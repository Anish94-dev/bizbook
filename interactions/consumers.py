import json
import asyncio
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.utils import timezone
from .chat_models import Conversation, Message, ConversationParticipant, TypingStatus, OnlineStatus
from .chat_utils import ChatEncryption, MessageProcessor

User = get_user_model()


class ChatConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for real-time chat functionality
    Handles message sending, typing indicators, presence, and delivery receipts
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
            
            # Route message based on type
            handlers = {
                'send_message': self.handle_send_message,
                'typing_start': self.handle_typing_start,
                'typing_stop': self.handle_typing_stop,
                'read_receipt': self.handle_read_receipt,
                'join_conversation': self.handle_join_conversation,
                'leave_conversation': self.handle_leave_conversation,
                'message_reaction': self.handle_message_reaction,
                'delete_message': self.handle_delete_message,
                'edit_message': self.handle_edit_message,
            }
            
            handler = handlers.get(message_type)
            if handler:
                await handler(data)
            else:
                await self.send_error(f"Unknown message type: {message_type}")
                
        except json.JSONDecodeError:
            await self.send_error("Invalid JSON format")
        except Exception as e:
            await self.send_error(f"Error processing message: {str(e)}")

    async def handle_send_message(self, data):
        """Handle sending a new message"""
        try:
            conversation_id = data.get('conversation_id')
            content = data.get('content', '')
            message_type = data.get('message_type', 'text')
            reply_to_id = data.get('reply_to_id')
            
            # Validate conversation access
            conversation = await self.get_conversation_with_access(conversation_id)
            if not conversation:
                await self.send_error("Conversation not found or access denied")
                return
            
            # Create and process message
            message = await self.create_message(
                conversation=conversation,
                content=content,
                message_type=message_type,
                reply_to_id=reply_to_id
            )
            
            if message:
                # Broadcast to all conversation participants
                await self.broadcast_to_conversation(conversation_id, {
                    'type': 'new_message',
                    'message': await self.serialize_message(message),
                    'conversation_id': str(conversation_id)
                })
                
                # Send delivery confirmation to sender
                await self.send(text_data=json.dumps({
                    'type': 'message_sent',
                    'message_id': str(message.id),
                    'timestamp': message.sent_at.isoformat()
                }))
                
        except Exception as e:
            await self.send_error(f"Failed to send message: {str(e)}")

    async def handle_typing_start(self, data):
        """Handle typing indicator start"""
        conversation_id = data.get('conversation_id')
        if conversation_id:
            await self.update_typing_status(conversation_id, True)
            await self.broadcast_to_conversation(conversation_id, {
                'type': 'typing_status',
                'user_id': str(self.user.id),
                'is_typing': True,
                'conversation_id': str(conversation_id)
            }, exclude_user=self.user.id)

    async def handle_typing_stop(self, data):
        """Handle typing indicator stop"""
        conversation_id = data.get('conversation_id')
        if conversation_id:
            await self.update_typing_status(conversation_id, False)
            await self.broadcast_to_conversation(conversation_id, {
                'type': 'typing_status',
                'user_id': str(self.user.id),
                'is_typing': False,
                'conversation_id': str(conversation_id)
            }, exclude_user=self.user.id)

    async def handle_read_receipt(self, data):
        """Handle message read receipt"""
        message_id = data.get('message_id')
        conversation_id = data.get('conversation_id')
        
        if message_id and conversation_id:
            await self.mark_message_as_read(message_id)
            await self.broadcast_to_conversation(conversation_id, {
                'type': 'read_receipt',
                'message_id': str(message_id),
                'user_id': str(self.user.id),
                'timestamp': timezone.now().isoformat()
            }, exclude_user=self.user.id)

    async def handle_join_conversation(self, data):
        """Handle user joining a conversation room"""
        conversation_id = data.get('conversation_id')
        conversation = await self.get_conversation_with_access(conversation_id)
        
        if conversation:
            # Add to conversation group
            conversation_group = f"conversation_{conversation_id}"
            await self.channel_layer.group_add(
                conversation_group,
                self.channel_name
            )
            
            # Mark user as active in conversation
            await self.mark_user_active_in_conversation(conversation_id)
            
            await self.send(text_data=json.dumps({
                'type': 'joined_conversation',
                'conversation_id': str(conversation_id)
            }))

    async def handle_leave_conversation(self, data):
        """Handle user leaving a conversation room"""
        conversation_id = data.get('conversation_id')
        conversation_group = f"conversation_{conversation_id}"
        
        await self.channel_layer.group_discard(
            conversation_group,
            self.channel_name
        )

    async def handle_message_reaction(self, data):
        """Handle adding/removing reactions to messages"""
        message_id = data.get('message_id')
        reaction_type = data.get('reaction_type')
        action = data.get('action', 'add')  # 'add' or 'remove'
        
        if message_id and reaction_type:
            message = await self.get_message_with_access(message_id)
            if message:
                if action == 'add':
                    await self.add_reaction_to_message(message, reaction_type)
                else:
                    await self.remove_reaction_from_message(message, reaction_type)
                
                # Broadcast reaction update
                await self.broadcast_to_conversation(str(message.conversation.id), {
                    'type': 'message_reaction_updated',
                    'message_id': str(message_id),
                    'reactions': message.reactions,
                    'user_id': str(self.user.id)
                })

    async def handle_delete_message(self, data):
        """Handle message deletion"""
        message_id = data.get('message_id')
        delete_for_everyone = data.get('delete_for_everyone', False)
        
        message = await self.get_message_with_access(message_id)
        if message and (message.sender == self.user or delete_for_everyone):
            await self.delete_message(message, delete_for_everyone)
            
            # Broadcast deletion
            await self.broadcast_to_conversation(str(message.conversation.id), {
                'type': 'message_deleted',
                'message_id': str(message_id),
                'delete_for_everyone': delete_for_everyone,
                'deleted_by': str(self.user.id)
            })

    async def handle_edit_message(self, data):
        """Handle message editing"""
        message_id = data.get('message_id')
        new_content = data.get('content', '')
        
        message = await self.get_message_with_access(message_id)
        if message and message.sender == self.user:
            await self.edit_message(message, new_content)
            
            # Broadcast edit
            await self.broadcast_to_conversation(str(message.conversation.id), {
                'type': 'message_edited',
                'message_id': str(message_id),
                'new_content': new_content,
                'edited_at': timezone.now().isoformat(),
                'edited_by': str(self.user.id)
            })

    # Group message handlers
    async def new_message(self, event):
        """Send new message to WebSocket"""
        await self.send(text_data=json.dumps(event))

    async def typing_status(self, event):
        """Send typing status to WebSocket"""
        await self.send(text_data=json.dumps(event))

    async def read_receipt(self, event):
        """Send read receipt to WebSocket"""
        await self.send(text_data=json.dumps(event))

    async def message_reaction_updated(self, event):
        """Send reaction update to WebSocket"""
        await self.send(text_data=json.dumps(event))

    async def message_deleted(self, event):
        """Send message deletion notification to WebSocket"""
        await self.send(text_data=json.dumps(event))

    async def message_edited(self, event):
        """Send message edit notification to WebSocket"""
        await self.send(text_data=json.dumps(event))

    async def user_status_changed(self, event):
        """Send user status change to WebSocket"""
        await self.send(text_data=json.dumps(event))

    # Database operations
    @database_sync_to_async
    def get_conversation_with_access(self, conversation_id):
        """Get conversation if user has access"""
        try:
            return Conversation.objects.filter(
                id=conversation_id,
                participants=self.user
            ).first()
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error getting conversation: {e}")
            return None

    @database_sync_to_async
    def get_message_with_access(self, message_id):
        """Get message if user has access"""
        try:
            return Message.objects.filter(
                id=message_id,
                conversation__participants=self.user
            ).first()
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error getting message: {e}")
            return None

    @database_sync_to_async
    def create_message(self, conversation, content, message_type='text', reply_to_id=None):
        """Create a new message"""
        try:
            # Encrypt message content
            encryption = ChatEncryption()
            encrypted_content, content_hash = encryption.encrypt_message(content)
            
            # Handle reply
            reply_to = None
            if reply_to_id:
                reply_to = Message.objects.filter(
                    id=reply_to_id,
                    conversation=conversation
                ).first()
            
            # Create message
            message = Message.objects.create(
                conversation=conversation,
                sender=self.user,
                message_type=message_type,
                encrypted_content=encrypted_content,
                content_hash=content_hash,
                reply_to=reply_to
            )
            
            # Update conversation last message time
            conversation.last_message_at = timezone.now()
            conversation.save(update_fields=['last_message_at'])
            
            return message
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error creating message: {e}", exc_info=True)
            return None

    @database_sync_to_async
    def serialize_message(self, message):
        """Serialize message for JSON response"""
        return {
            'id': str(message.id),
            'conversation_id': str(message.conversation.id),
            'sender_id': str(message.sender.id),
            'sender_username': message.sender.username,
            'sender_name': message.sender.get_full_name(),
            'message_type': message.message_type,
            'content': message.encrypted_content,  # Client will decrypt
            'sent_at': message.sent_at.isoformat(),
            'is_edited': message.is_edited,
            'edited_at': message.edited_at.isoformat() if message.edited_at else None,
            'reply_to': str(message.reply_to.id) if message.reply_to else None,
            'reactions': message.reactions,
        }

    @database_sync_to_async
    def update_online_status(self, is_online):
        """Update user's online status"""
        online_status, created = OnlineStatus.objects.get_or_create(
            user=self.user,
            defaults={'is_online': is_online}
        )
        
        online_status.is_online = is_online
        if not is_online:
            online_status.last_seen = timezone.now()
        online_status.save()

    @database_sync_to_async
    def update_typing_status(self, conversation_id, is_typing):
        """Update typing status for user in conversation"""
        try:
            conversation = Conversation.objects.get(
                id=conversation_id,
                participants=self.user
            )
            
            typing_status, created = TypingStatus.objects.get_or_create(
                conversation=conversation,
                user=self.user,
                defaults={'is_typing': is_typing}
            )
            
            typing_status.is_typing = is_typing
            typing_status.save()
            
        except Conversation.DoesNotExist:
            pass

    @database_sync_to_async
    def mark_message_as_read(self, message_id):
        """Mark message as read"""
        try:
            message = Message.objects.get(
                id=message_id,
                conversation__participants=self.user
            )
            
            # Update participant's last read time
            participant = ConversationParticipant.objects.filter(
                conversation=message.conversation,
                user=self.user
            ).first()
            
            if participant:
                participant.mark_as_read()
                
        except Message.DoesNotExist:
            pass

    @database_sync_to_async
    def mark_user_active_in_conversation(self, conversation_id):
        """Mark user as active in conversation"""
        try:
            participant = ConversationParticipant.objects.filter(
                conversation_id=conversation_id,
                user=self.user
            ).first()
            
            if participant:
                participant.last_active_at = timezone.now()
                participant.save(update_fields=['last_active_at'])
                
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error updating activity: {e}")
            pass

    @database_sync_to_async
    def add_reaction_to_message(self, message, reaction_type):
        """Add reaction to message"""
        message.add_reaction(self.user, reaction_type)

    @database_sync_to_async
    def remove_reaction_from_message(self, message, reaction_type):
        """Remove reaction from message"""
        message.remove_reaction(self.user, reaction_type)

    @database_sync_to_async
    def delete_message(self, message, delete_for_everyone):
        """Delete message"""
        if delete_for_everyone:
            message.is_deleted = True
            message.deleted_at = timezone.now()
            message.save(update_fields=['is_deleted', 'deleted_at'])
        # For "delete for me" functionality, you might want to implement per-user deletion

    @database_sync_to_async
    def edit_message(self, message, new_content):
        """Edit message content"""
        encryption = ChatEncryption()
        encrypted_content, content_hash = encryption.encrypt_message(new_content)
        
        message.encrypted_content = encrypted_content
        message.content_hash = content_hash
        message.is_edited = True
        message.edited_at = timezone.now()
        message.save(update_fields=['encrypted_content', 'content_hash', 'is_edited', 'edited_at'])

    # Utility methods
    async def broadcast_to_conversation(self, conversation_id, message, exclude_user=None):
        """Broadcast message to all participants in a conversation"""
        # Get all participants
        participants = await self.get_conversation_participants(conversation_id)
        
        for participant_id in participants:
            if exclude_user and participant_id == exclude_user:
                continue
                
            user_group = f"user_{participant_id}"
            await self.channel_layer.group_send(user_group, message)

    @database_sync_to_async
    def get_conversation_participants(self, conversation_id):
        """Get list of participant IDs for a conversation"""
        return list(
            ConversationParticipant.objects.filter(
                conversation_id=conversation_id
            ).values_list('user_id', flat=True)
        )

    async def send_error(self, error_message):
        """Send error message to client"""
        await self.send(text_data=json.dumps({
            'type': 'error',
            'message': error_message,
            'timestamp': timezone.now().isoformat()
        }))


class NotificationConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for general notifications
    Handles friend requests, mentions, system notifications, etc.
    """
    
    async def connect(self):
        self.user = self.scope["user"]
        if not self.user.is_authenticated:
            await self.close()
            return
        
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

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            if message_type == 'mark_notification_read':
                notification_id = data.get('notification_id')
                await self.mark_notification_read(notification_id)
                
        except json.JSONDecodeError:
            await self.send_error("Invalid JSON format")

    async def notification_message(self, event):
        """Send notification to WebSocket"""
        await self.send(text_data=json.dumps(event))

    @database_sync_to_async
    def mark_notification_read(self, notification_id):
        """Mark notification as read"""
        # Implementation depends on your notification model
        pass

    async def send_error(self, error_message):
        """Send error message to client"""
        await self.send(text_data=json.dumps({
            'type': 'error',
            'message': error_message,
            'timestamp': timezone.now().isoformat()
        }))
