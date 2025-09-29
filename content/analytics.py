from django.db import models
from django.contrib.auth import get_user_model
import uuid

User = get_user_model()


class FeedAnalytics(models.Model):
    """Track feed usage patterns for better recommendations"""
    
    FEED_TYPES = [
        ('public', 'Public Feed'),
        ('following', 'Following Feed'),
        ('discover', 'Discover Page'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='feed_analytics')
    
    feed_type = models.CharField(max_length=20, choices=FEED_TYPES)
    session_duration = models.DurationField(null=True, blank=True)
    posts_viewed = models.PositiveIntegerField(default=0)
    reels_viewed = models.PositiveIntegerField(default=0)
    interactions_count = models.PositiveIntegerField(default=0)  # likes, comments, shares
    
    # Engagement metrics
    scroll_depth = models.FloatField(default=0)  # How far down they scrolled (0-100%)
    time_spent = models.PositiveIntegerField(default=0)  # seconds
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Feed Analytics'
        verbose_name_plural = 'Feed Analytics'
        ordering = ['-created_at']
        
    def __str__(self):
        return f"{self.user.username} - {self.feed_type} - {self.created_at.date()}"


class ContentRecommendation(models.Model):
    """Store content recommendations for users"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='recommendations')
    
    # Generic foreign key for recommended content
    content_type = models.ForeignKey(
        'contenttypes.ContentType', 
        on_delete=models.CASCADE,
        limit_choices_to={'model__in': ('post', 'reel', 'user', 'business')}
    )
    object_id = models.PositiveIntegerField()
    content_object = models.GenericForeignKey('content_type', 'object_id')
    
    # Recommendation metadata
    score = models.FloatField()  # 0-100 recommendation confidence
    reason = models.CharField(max_length=100)  # 'trending', 'similar_interests', 'friend_activity', etc.
    
    # Tracking
    shown = models.BooleanField(default=False)
    clicked = models.BooleanField(default=False)
    shown_at = models.DateTimeField(null=True, blank=True)
    clicked_at = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Content Recommendation'
        verbose_name_plural = 'Content Recommendations'
        unique_together = ['user', 'content_type', 'object_id']
        ordering = ['-score', '-created_at']
        
    def __str__(self):
        return f"Recommend {self.content_type.model} to {self.user.username} (score: {self.score})"
