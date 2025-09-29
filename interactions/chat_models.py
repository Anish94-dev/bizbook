from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
import uuid
import json

User = get_user_model()


class UserEncryptionKey(models.Model):
    """Store user's encryption keys for end-to-end encryption"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='encryption_key')
    public_key = models.TextField(help_text="RSA public key in PEM format")
    private_key_encrypted = models.TextField(help_text="Encrypted private key")
    key_created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    key_version = models.PositiveIntegerField(default=1)
    
    class Meta:
        verbose_name = 'User Encryption Key'
        verbose_name_plural = 'User Encryption Keys'
    
    def __str__(self):
        return f"Encryption key for {self.user.username}"


class Conversation(models.Model):
    """Chat conversation between users"""
    
    CONVERSATION_TYPES = [
        ('direct', 'Direct Message'),
        ('group', 'Group Chat'),
        ('business', 'Business Chat'),
        ('support', 'Support Chat'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation_type = models.CharField(max_length=20, choices=CONVERSATION_TYPES, default='direct')
    name = models.CharField(max_length=255, blank=True, null=True, help_text="Group chat name")
    description = models.TextField(blank=True, null=True)
    
    # Participants
    participants = models.ManyToManyField(User, through='ConversationParticipant', related_name='conversations')
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_message_at = models.DateTimeField(null=True, blank=True)
    
    # Settings
    is_encrypted = models.BooleanField(default=True)
    is_archived = models.BooleanField(default=False)
    auto_delete_messages = models.BooleanField(default=False)
    auto_delete_days = models.PositiveIntegerField(default=30, help_text="Days after which messages auto-delete")
    
    # Business chat specific
    business = models.ForeignKey(
        'business.Business', 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True,
        help_text="Associated business for business chats"
    )
    
    class Meta:
        verbose_name = 'Conversation'
        verbose_name_plural = 'Conversations'
        ordering = ['-last_message_at']
        indexes = [
            models.Index(fields=['conversation_type', 'last_message_at']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        if self.name:
            return self.name
        participants = self.participants.all()[:2]
        if len(participants) >= 2:
            return f"Chat between {participants[0].username} and {participants[1].username}"
        elif len(participants) == 1:
            return f"Chat with {participants[0].username}"
        return f"Conversation {str(self.id)[:8]}"
    
    @property
    def unread_count(self, user=None):
        """Get unread message count for a specific user"""
        if not user:
            return 0
        participant = self.participants_details.filter(user=user).first()
        if not participant:
            return 0
        
        return self.messages.filter(
            sent_at__gt=participant.last_read_at or timezone.now() - timezone.timedelta(days=365)
        ).exclude(sender=user).count()


class ConversationParticipant(models.Model):
    """Through model for conversation participants with additional metadata"""
    
    PARTICIPANT_ROLES = [
        ('member', 'Member'),
        ('admin', 'Admin'),
        ('owner', 'Owner'),
        ('moderator', 'Moderator'),
    ]
    
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='participants_details')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=PARTICIPANT_ROLES, default='member')
    
    # Timestamps
    joined_at = models.DateTimeField(auto_now_add=True)
    last_read_at = models.DateTimeField(null=True, blank=True)
    last_active_at = models.DateTimeField(null=True, blank=True)
    
    # Settings
    notifications_enabled = models.BooleanField(default=True)
    is_muted = models.BooleanField(default=False)
    muted_until = models.DateTimeField(null=True, blank=True)
    
    # Permissions
    can_add_participants = models.BooleanField(default=False)
    can_remove_participants = models.BooleanField(default=False)
    can_edit_group_info = models.BooleanField(default=False)
    
    class Meta:
        verbose_name = 'Conversation Participant'
        verbose_name_plural = 'Conversation Participants'
        unique_together = ['conversation', 'user']
        indexes = [
            models.Index(fields=['user', 'last_read_at']),
            models.Index(fields=['conversation', 'role']),
        ]
    
    def __str__(self):
        return f"{self.user.username} in {self.conversation}"
    
    def mark_as_read(self):
        """Mark conversation as read for this user"""
        self.last_read_at = timezone.now()
        self.save(update_fields=['last_read_at'])


class Message(models.Model):
    """Individual messages in conversations"""
    
    MESSAGE_TYPES = [
        ('text', 'Text Message'),
        ('image', 'Image'),
        ('video', 'Video'),
        ('audio', 'Voice Message'),
        ('file', 'File Attachment'),
        ('post_share', 'Shared Post'),
        ('business_card', 'Business Card Share'),
        ('location', 'Location Share'),
        ('system', 'System Message'),
        ('call', 'Call Message'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    message_type = models.CharField(max_length=20, choices=MESSAGE_TYPES, default='text')
    
    # Message content (encrypted)
    encrypted_content = models.TextField(help_text="Encrypted message content")
    content_hash = models.CharField(max_length=64, help_text="SHA-256 hash for integrity verification")
    
    # Plain text for system messages and search indexing (not encrypted for system msgs)
    plain_content = models.TextField(blank=True, null=True, help_text="Plain content for system messages")
    
    # File attachments
    file_attachment = models.FileField(upload_to='chat_files/%Y/%m/', null=True, blank=True)
    file_encryption_key = models.TextField(null=True, blank=True, help_text="Encrypted file key")
    file_name = models.CharField(max_length=255, blank=True, null=True)
    file_size = models.PositiveIntegerField(null=True, blank=True, help_text="File size in bytes")
    file_mime_type = models.CharField(max_length=100, blank=True, null=True)
    
    # Message metadata
    sent_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    is_edited = models.BooleanField(default=False)
    edited_at = models.DateTimeField(null=True, blank=True)
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    
    # Reply and forwarding
    reply_to = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='replies')
    forwarded_from = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL)
    
    # Shared content references
    shared_post = models.ForeignKey('content.Post', null=True, blank=True, on_delete=models.SET_NULL)
    shared_business = models.ForeignKey('business.Business', null=True, blank=True, on_delete=models.SET_NULL)
    
    # Location data (for location shares)
    location_data = models.JSONField(null=True, blank=True, help_text="Location coordinates and metadata")
    
    # Reactions
    reactions = models.JSONField(default=dict, help_text="Message reactions in JSON format")
    
    class Meta:
        verbose_name = 'Message'
        verbose_name_plural = 'Messages'
        ordering = ['sent_at']
        indexes = [
            models.Index(fields=['conversation', 'sent_at']),
            models.Index(fields=['sender', 'sent_at']),
            models.Index(fields=['message_type', 'sent_at']),
            models.Index(fields=['is_deleted', 'sent_at']),
        ]
    
    def __str__(self):
        content = self.plain_content or "Encrypted message"
        return f"Message from {self.sender.username}: {content[:50]}..."
    
    def add_reaction(self, user, reaction_type):
        """Add or update a reaction to the message"""
        if not self.reactions:
            self.reactions = {}
        
        if reaction_type not in self.reactions:
            self.reactions[reaction_type] = []
        
        # Remove user's previous reactions
        for reaction_list in self.reactions.values():
            if user.id in reaction_list:
                reaction_list.remove(user.id)
        
        # Add new reaction
        if user.id not in self.reactions[reaction_type]:
            self.reactions[reaction_type].append(user.id)
        
        self.save(update_fields=['reactions'])
    
    def remove_reaction(self, user, reaction_type):
        """Remove a user's reaction from the message"""
        if not self.reactions or reaction_type not in self.reactions:
            return
        
        if user.id in self.reactions[reaction_type]:
            self.reactions[reaction_type].remove(user.id)
            if not self.reactions[reaction_type]:
                del self.reactions[reaction_type]
            self.save(update_fields=['reactions'])


class MessageReceipt(models.Model):
    """Track message delivery and read status"""
    
    RECEIPT_STATUS = [
        ('sent', 'Sent'),
        ('delivered', 'Delivered'),
        ('read', 'Read'),
        ('failed', 'Failed'),
    ]
    
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='receipts')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=RECEIPT_STATUS)
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Message Receipt'
        verbose_name_plural = 'Message Receipts'
        unique_together = ['message', 'user', 'status']
        indexes = [
            models.Index(fields=['message', 'status']),
            models.Index(fields=['user', 'timestamp']),
        ]
    
    def __str__(self):
        return f"{self.status.title()} by {self.user.username} for message {self.message.id}"


class ChatSettings(models.Model):
    """User's chat preferences and settings"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='chat_settings')
    
    # Privacy settings
    who_can_message = models.CharField(
        max_length=20,
        choices=[
            ('everyone', 'Everyone'),
            ('followers', 'Followers Only'),
            ('connections', 'Connections Only'),
            ('nobody', 'Nobody'),
        ],
        default='followers'
    )
    
    # Notification settings
    desktop_notifications = models.BooleanField(default=True)
    mobile_notifications = models.BooleanField(default=True)
    email_notifications = models.BooleanField(default=False)
    sound_notifications = models.BooleanField(default=True)
    
    # Chat features
    read_receipts = models.BooleanField(default=True)
    typing_indicators = models.BooleanField(default=True)
    online_status = models.BooleanField(default=True)
    
    # Auto-features
    auto_download_media = models.BooleanField(default=True)
    auto_play_videos = models.BooleanField(default=False)
    
    # Backup and sync
    backup_messages = models.BooleanField(default=True)
    sync_across_devices = models.BooleanField(default=True)
    
    # Moderation
    filter_offensive_content = models.BooleanField(default=True)
    block_unknown_senders = models.BooleanField(default=False)
    
    class Meta:
        verbose_name = 'Chat Settings'
        verbose_name_plural = 'Chat Settings'
    
    def __str__(self):
        return f"Chat settings for {self.user.username}"


class BlockedUser(models.Model):
    """Track blocked users for chat"""
    blocker = models.ForeignKey(User, on_delete=models.CASCADE, related_name='chat_blocked_users')
    blocked_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='chat_blocked_by')
    blocked_at = models.DateTimeField(auto_now_add=True)
    reason = models.CharField(max_length=255, blank=True, null=True)
    
    class Meta:
        unique_together = ['blocker', 'blocked_user']
        verbose_name = 'Blocked User'
        verbose_name_plural = 'Blocked Users'
    
    def __str__(self):
        return f"{self.blocker.username} blocked {self.blocked_user.username}"


class TypingStatus(models.Model):
    """Track typing status in conversations"""
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    is_typing = models.BooleanField(default=False)
    last_typed = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['conversation', 'user']
        verbose_name = 'Typing Status'
        verbose_name_plural = 'Typing Statuses'
    
    def __str__(self):
        status = "typing" if self.is_typing else "not typing"
        return f"{self.user.username} is {status} in {self.conversation}"


class OnlineStatus(models.Model):
    """Track user online status"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='online_status')
    is_online = models.BooleanField(default=False)
    last_seen = models.DateTimeField(null=True, blank=True)
    current_device = models.CharField(max_length=50, blank=True, null=True)
    
    class Meta:
        verbose_name = 'Online Status'
        verbose_name_plural = 'Online Statuses'
    
    def __str__(self):
        status = "online" if self.is_online else f"last seen {self.last_seen}"
        return f"{self.user.username} is {status}"
