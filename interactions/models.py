from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.conf import settings
import uuid

User = get_user_model()

# Import chat models
from .chat_models import (
    UserEncryptionKey, Conversation, ConversationParticipant, Message, 
    MessageReceipt, ChatSettings, BlockedUser, TypingStatus, OnlineStatus
)


class Follow(models.Model):
    """Enhanced user following system with analytics"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    follower = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='following'
    )
    following = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='followers'
    )
    
    # Analytics fields
    notification_sent = models.BooleanField(default=True)
    source = models.CharField(max_length=50, default='profile')  # profile, suggestions, search
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['follower', 'following']
        verbose_name = _('Follow')
        verbose_name_plural = _('Follows')
        indexes = [
            models.Index(fields=['follower', 'created_at'], name='follow_follower_created_idx'),
            models.Index(fields=['following', 'created_at'], name='follow_following_created_idx'),
        ]
    
    def clean(self):
        if self.follower == self.following:
            raise ValidationError(_("A user cannot follow themselves."))
    
    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.follower.username} follows {self.following.username}"


class BusinessFollow(models.Model):
    """Business following system"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='business_follows'
    )
    business = models.ForeignKey(
        'business.Business',
        on_delete=models.CASCADE,
        related_name='interaction_followers'  # renamed to avoid clash with BusinessFollower.followers
    )
    
    # Analytics
    notification_sent = models.BooleanField(default=True)
    source = models.CharField(max_length=50, default='profile')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['user', 'business']
        verbose_name = _('Business Follow')
        verbose_name_plural = _('Business Follows')
    
    def __str__(self):
        return f"{self.user.username} follows {self.business.name}"


class Like(models.Model):
    """Like model compatible with existing codebase (post/reel/comment) plus tracking"""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='interaction_likes'
    )
    post = models.ForeignKey(
        'content.Post',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='likes'
    )
    reel = models.ForeignKey(
        'content.Reel',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='likes'
    )
    comment = models.ForeignKey(
        'content.Comment',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='likes'
    )

    # Session tracking
    session_key = models.CharField(max_length=40, null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Like')
        verbose_name_plural = _('Likes')
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'post'],
                condition=models.Q(post__isnull=False),
                name='unique_like_post'
            ),
            models.UniqueConstraint(
                fields=['user', 'reel'],
                condition=models.Q(reel__isnull=False),
                name='unique_like_reel'
            ),
            models.UniqueConstraint(
                fields=['user', 'comment'],
                condition=models.Q(comment__isnull=False),
                name='unique_like_comment'
            ),
        ]
        indexes = [
            models.Index(fields=['user', 'created_at'], name='like_user_created_idx'),
            models.Index(fields=['post'], name='like_post_idx'),
            models.Index(fields=['reel'], name='like_reel_idx'),
        ]

    def clean(self):
        targets = [self.post, self.reel, self.comment]
        if sum(bool(t) for t in targets) != 1:
            raise ValidationError("Exactly one of post, reel, comment must be set for a Like")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        target = self.post or self.reel or self.comment
        target_type = 'post' if self.post else 'reel' if self.reel else 'comment'
        return f"{self.user.username} likes {target_type} {getattr(target, 'id', '')}"


class Comment(models.Model):
    """Professional comment system with threading and moderation"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='interaction_comments'  # Different related_name to avoid conflicts
    )
    
    # Generic foreign key for any content type
    # Allow nulls temporarily for smooth migration from legacy schema (post/reel fields) to generic relation
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')
    
    # Comment content
    content = models.TextField(max_length=2000)
    
    # Threading support
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='replies'
    )
    
    # Moderation
    is_approved = models.BooleanField(default=True)
    is_flagged = models.BooleanField(default=False)
    
    # Session tracking
    session_key = models.CharField(max_length=40, null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Comment')
        verbose_name_plural = _('Comments')
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['content_type', 'object_id'], name='comment_ct_obj_idx'),
            models.Index(fields=['user', 'created_at'], name='comment_user_created_idx'),
            models.Index(fields=['parent'], name='comment_parent_idx'),
        ]
    
    def __str__(self):
        return f"{self.user.username}: {self.content[:50]}..."


class Reaction(models.Model):
    """Emoji reactions for posts and reels (Facebook-style). Exactly one reaction per user per item."""

    REACTION_CHOICES = [
        ('like', 'Like'),
        ('love', 'Love'),
        ('care', 'Care'),
        ('haha', 'Haha'),
        ('wow', 'Wow'),
        ('sad', 'Sad'),
        ('angry', 'Angry'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reactions')
    post = models.ForeignKey('content.Post', on_delete=models.CASCADE, null=True, blank=True, related_name='reactions')
    reel = models.ForeignKey('content.Reel', on_delete=models.CASCADE, null=True, blank=True, related_name='reactions')
    reaction_type = models.CharField(max_length=10, choices=REACTION_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Reaction')
        verbose_name_plural = _('Reactions')
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                check=(
                    (models.Q(post__isnull=False) & models.Q(reel__isnull=True)) |
                    (models.Q(post__isnull=True) & models.Q(reel__isnull=False))
                ),
                name='reaction_exactly_one_target'
            ),
            models.UniqueConstraint(
                fields=['user', 'post'],
                condition=models.Q(post__isnull=False),
                name='unique_user_post_reaction'
            ),
            models.UniqueConstraint(
                fields=['user', 'reel'],
                condition=models.Q(reel__isnull=False),
                name='unique_user_reel_reaction'
            ),
        ]
        indexes = [
            models.Index(fields=['user', 'created_at'], name='reaction_user_created_idx'),
            models.Index(fields=['post'], name='reaction_post_idx'),
            models.Index(fields=['reel'], name='reaction_reel_idx'),
        ]

    def clean(self):
        targets = [self.post, self.reel]
        if sum(bool(t) for t in targets) != 1:
            raise ValidationError("Exactly one of post or reel must be set for a Reaction")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        target = self.post or self.reel
        target_type = 'post' if self.post else 'reel'
        return f"{self.user.username} reacted {self.reaction_type} to {target_type} {getattr(target, 'id', '')}"


class Share(models.Model):
    """Professional share system with tracking"""
    
    SHARE_TYPE_CHOICES = [
        ('internal', 'Internal Share'),
        ('external', 'External Share'),
        ('story', 'Share to Story'),
        ('message', 'Direct Message'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='interaction_shares'  # Different related_name to avoid conflicts
    )
    
    # Generic foreign key for any content type
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    # Use UUIDField to match Post/Reel primary keys
    object_id = models.UUIDField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')
    
    share_type = models.CharField(max_length=20, choices=SHARE_TYPE_CHOICES, default='internal')
    caption = models.TextField(max_length=500, blank=True)
    
    # Session tracking
    session_key = models.CharField(max_length=40, null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = _('Share')
        verbose_name_plural = _('Shares')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['content_type', 'object_id'], name='share_ct_obj_idx'),
            models.Index(fields=['user', 'created_at'], name='share_user_created_idx'),
        ]
    
    def __str__(self):
        return f"{self.user.username} shared {self.content_type.model} {self.object_id}"


# Analytics model for tracking user activity
class UserActivity(models.Model):
    """
    Comprehensive user activity tracking model
    """
    ACTIVITY_TYPES = [
        ('login', 'Login'),
        ('logout', 'Logout'),
        ('view_post', 'View Post'),
        ('create_post', 'Create Post'),
        ('like_post', 'Like Post'),
        ('comment_post', 'Comment Post'),
        ('share_post', 'Share Post'),
        ('view_profile', 'View Profile'),
        ('update_profile', 'Update Profile'),
        ('search', 'Search'),
        ('message_sent', 'Message Sent'),
        ('page_view', 'Page View'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='interaction_activities'  # Different related_name to avoid conflict
    )
    activity_type = models.CharField(max_length=50, choices=ACTIVITY_TYPES)
    description = models.TextField(blank=True, null=True)
    
    # Content tracking
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')
    
    # Session and device info
    session_key = models.CharField(max_length=40, null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    device_type = models.CharField(max_length=50, null=True, blank=True)
    browser = models.CharField(max_length=100, null=True, blank=True)
    os = models.CharField(max_length=100, null=True, blank=True)
    
    # Location data
    country = models.CharField(max_length=100, null=True, blank=True)
    city = models.CharField(max_length=100, null=True, blank=True)
    timezone = models.CharField(max_length=50, null=True, blank=True)
    
    # Metadata
    metadata = models.JSONField(default=dict, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'interactions_user_activity'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['user', 'activity_type'], name='ua_user_activity_idx'),
            models.Index(fields=['session_key'], name='ua_session_idx'),
            models.Index(fields=['timestamp'], name='ua_timestamp_idx'),
            models.Index(fields=['ip_address'], name='ua_ip_idx'),
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.activity_type} at {self.timestamp}"


class Notification(models.Model):
    """User notification model for social interactions (professional implementation)."""

    NOTIFICATION_TYPES = [
        ('follow', 'New Follower'),
        ('like', 'Like'),
        ('comment', 'Comment'),
        ('share', 'Share'),
        ('system', 'System'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_notifications', null=True, blank=True)
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    title = models.CharField(max_length=150)
    message = models.TextField(max_length=500, blank=True)

    # Optional generic relation to content
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')

    is_read = models.BooleanField(default=False)
    is_seen = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Notification')
        verbose_name_plural = _('Notifications')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read', 'created_at'], name='notif_rec_read_created_idx'),
            models.Index(fields=['recipient', 'created_at'], name='notif_rec_created_idx'),
        ]

    def __str__(self):
        return f"Notification to {self.recipient.username} - {self.notification_type}"

    def mark_read(self):
        if not self.is_read:
            self.is_read = True
            self.is_seen = True
            self.save(update_fields=['is_read', 'is_seen'])


class SavedContent(models.Model):
    """Model for saving content (posts, reels) for later viewing"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='saved_content'
    )
    content_type = models.CharField(
        max_length=20,
        choices=[
            ('post', 'Post'),
            ('reel', 'Reel'),
        ]
    )
    content_id = models.UUIDField()
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['user', 'content_type', 'content_id']
        verbose_name = _('Saved Content')
        verbose_name_plural = _('Saved Content')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'created_at'], name='saved_content_user_created_idx'),
            models.Index(fields=['user', 'content_type'], name='saved_content_user_type_idx'),
        ]
    
    def __str__(self):
        return f"{self.user.username} saved {self.content_type} {self.content_id}"
