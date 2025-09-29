from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _
from django.core.validators import FileExtensionValidator
from PIL import Image, ImageSequence
import os
import uuid

User = get_user_model()


class HashTag(models.Model):
    """Hashtag model for content tagging"""
    
    name = models.CharField(max_length=100, unique=True, db_index=True)
    usage_count = models.PositiveIntegerField(default=0)
    is_trending = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Hash Tag')
        verbose_name_plural = _('Hash Tags')
        ordering = ['-usage_count', 'name']
    
    def __str__(self):
        return f"#{self.name}"


class Post(models.Model):
    """Main Post model for text, image, and mixed content"""
    
    POST_TYPE_CHOICES = [
        ('text', 'Text Only'),
        ('image', 'Image Post'),
        ('video', 'Video Post'),
        ('mixed', 'Mixed Content'),
    ]
    
    PRIVACY_CHOICES = [
        ('public', 'Public'),
        ('followers', 'Followers Only'),
        ('private', 'Private'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='posts')
    business = models.ForeignKey(
        'business.Business',
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='posts'
    )
    
    post_type = models.CharField(max_length=20, choices=POST_TYPE_CHOICES, default='text')
    content = models.TextField(max_length=5000)
    privacy = models.CharField(max_length=20, choices=PRIVACY_CHOICES, default='public')
    
    # Engagement metrics
    likes_count = models.PositiveIntegerField(default=0)
    comments_count = models.PositiveIntegerField(default=0)
    shares_count = models.PositiveIntegerField(default=0)
    views_count = models.PositiveIntegerField(default=0)
    saves_count = models.PositiveIntegerField(default=0)
    
    # Content moderation
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    is_trending = models.BooleanField(default=False)
    is_reported = models.BooleanField(default=False)
    moderation_status = models.CharField(
        max_length=20,
        choices=[
            ('pending', 'Pending'),
            ('approved', 'Approved'),
            ('rejected', 'Rejected'),
        ],
        default='approved'
    )
    
    # SEO and discovery
    hashtags = models.ManyToManyField(HashTag, blank=True, related_name='posts')
    mentions = models.ManyToManyField(User, blank=True, related_name='mentioned_in_posts')
    
    # Location
    location = models.CharField(max_length=200, blank=True)
    latitude = models.FloatField(blank=True, null=True)
    longitude = models.FloatField(blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Post')
        verbose_name_plural = _('Posts')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['author', '-created_at']),
            models.Index(fields=['post_type', '-created_at']),
        ]
    
    def __str__(self):
        return f"{self.author.username} - {self.post_type.title()} Post"
    
    @property
    def engagement_rate(self):
        total_engagement = self.likes_count + self.comments_count + self.shares_count
        if self.views_count > 0:
            return (total_engagement / self.views_count) * 100
        return 0


class PostMedia(models.Model):
    """Media files attached to posts"""
    
    MEDIA_TYPE_CHOICES = [
        ('image', 'Image'),
        ('video', 'Video'),
        ('gif', 'GIF'),
    ]
    
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='media_files')
    media_type = models.CharField(max_length=10, choices=MEDIA_TYPE_CHOICES)
    file = models.FileField(
        upload_to='post_media/',
        validators=[FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png', 'gif', 'mp4', 'mov', 'avi'])]
    )
    thumbnail = models.ImageField(upload_to='post_thumbnails/', blank=True, null=True)
    alt_text = models.CharField(max_length=200, blank=True)
    order = models.PositiveIntegerField(default=0)
    
    # Media metadata
    width = models.PositiveIntegerField(blank=True, null=True)
    height = models.PositiveIntegerField(blank=True, null=True)
    file_size = models.PositiveIntegerField(blank=True, null=True)
    duration = models.FloatField(blank=True, null=True, help_text="Duration in seconds for videos")
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = _('Post Media')
        verbose_name_plural = _('Post Media')
        ordering = ['order', 'created_at']
    
    def __str__(self):
        return f"{self.post.author.username} - {self.media_type.title()}"
    
    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        
        if self.media_type == 'image' and self.file:
            self._process_image()
        elif self.media_type == 'video' and self.file:
            self._generate_video_thumbnail()
    
    def _process_image(self):
        """Process and optimize image"""
        if os.path.exists(self.file.path):
            with Image.open(self.file.path) as img:
                # Store original dimensions
                self.width, self.height = img.size
                
                # Create thumbnail
                if not self.thumbnail:
                    thumb = img.copy()
                    thumb.thumbnail((300, 300), Image.Resampling.LANCZOS)
                    thumb_path = self.file.path.replace('.', '_thumb.')
                    thumb.save(thumb_path, optimize=True, quality=85)
                    self.thumbnail = thumb_path.split('/')[-1]  # Store relative path
                
                # Optimize main image
                if max(img.size) > 1920:
                    img.thumbnail((1920, 1920), Image.Resampling.LANCZOS)
                    img.save(self.file.path, optimize=True, quality=90)
                
                # Update file size
                self.file_size = os.path.getsize(self.file.path)
                
                super().save(update_fields=['width', 'height', 'file_size', 'thumbnail'])
    
    def _generate_video_thumbnail(self):
        """Generate thumbnail for video (placeholder - requires FFmpeg)"""
        # This would require FFmpeg integration for actual video thumbnail generation
        pass


class Reel(models.Model):
    """TikTok-style short video content"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reels')
    business = models.ForeignKey(
        'business.Business',
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='reels'
    )
    
    title = models.CharField(max_length=200, blank=True)
    description = models.TextField(max_length=2000, blank=True)
    
    # Video file and metadata
    video_file = models.FileField(
        upload_to='reels/',
        validators=[FileExtensionValidator(allowed_extensions=['mp4', 'mov', 'avi', 'webm'])]
    )
    thumbnail = models.ImageField(upload_to='reel_thumbnails/', blank=True, null=True)
    duration = models.FloatField(help_text="Duration in seconds (max 15s)")
    width = models.PositiveIntegerField(default=1080)
    height = models.PositiveIntegerField(default=1920)
    file_size = models.PositiveIntegerField(blank=True, null=True)
    
    # Video processing metadata
    original_duration = models.FloatField(blank=True, null=True, help_text="Original video duration before cropping")
    crop_start_time = models.FloatField(blank=True, null=True, help_text="Crop start time in seconds")
    crop_end_time = models.FloatField(blank=True, null=True, help_text="Crop end time in seconds")
    processing_status = models.CharField(
        max_length=20,
        choices=[
            ('pending', 'Pending'),
            ('processing', 'Processing'),
            ('completed', 'Completed'),
            ('failed', 'Failed'),
        ],
        default='pending'
    )
    
    # Audio
    original_audio = models.BooleanField(default=True)
    audio_name = models.CharField(max_length=200, blank=True)
    audio_artist = models.CharField(max_length=200, blank=True)
    
    # Effects and filters
    filters_used = models.JSONField(default=dict, blank=True)
    effects_used = models.JSONField(default=dict, blank=True)
    
    # Engagement metrics
    likes_count = models.PositiveIntegerField(default=0)
    comments_count = models.PositiveIntegerField(default=0)
    shares_count = models.PositiveIntegerField(default=0)
    views_count = models.PositiveIntegerField(default=0)
    saves_count = models.PositiveIntegerField(default=0)
    
    # Discoverability
    hashtags = models.ManyToManyField(HashTag, blank=True, related_name='reels')
    mentions = models.ManyToManyField(User, blank=True, related_name='mentioned_in_reels')
    is_trending = models.BooleanField(default=False)
    
    # Content moderation
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    age_restricted = models.BooleanField(default=False)
    
    # Location
    location = models.CharField(max_length=200, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Reel')
        verbose_name_plural = _('Reels')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['author', '-created_at']),
            models.Index(fields=['is_trending', '-views_count']),
        ]
    
    def __str__(self):
        return f"{self.author.username} - Reel ({self.duration}s)"
    
    @property
    def orientation(self):
        """Determine video orientation based on width and height"""
        if not self.width or not self.height:
            return 'portrait'  # Default to portrait for unknown dimensions
        
        aspect_ratio = self.width / self.height
        
        if aspect_ratio > 1.2:  # Landscape (wider than tall)
            return 'landscape'
        elif aspect_ratio < 0.8:  # Portrait (taller than wide)  
            return 'portrait'
        else:  # Square-ish
            return 'square'
    
    @property
    def orientation_class(self):
        """Get CSS class for video orientation"""
        return f'reel-container {self.orientation}'

    @property
    def engagement_rate(self):
        total_engagement = self.likes_count + self.comments_count + self.shares_count
        if self.views_count > 0:
            return (total_engagement / self.views_count) * 100
        return 0
    
    def save(self, *args, **kwargs):
        # Validate duration limit
        if self.duration and self.duration > 15:
            from django.core.exceptions import ValidationError
            raise ValidationError("Reel duration cannot exceed 15 seconds")
        
        super().save(*args, **kwargs)
        
        if self.video_file and os.path.exists(self.video_file.path):
            self.file_size = os.path.getsize(self.video_file.path)
            super().save(update_fields=['file_size'])

    def clean(self):
        """Model validation"""
        super().clean()
        if self.duration and self.duration > 15:
            from django.core.exceptions import ValidationError
            raise ValidationError({'duration': 'Reel duration cannot exceed 15 seconds'})
        
        if self.crop_start_time is not None and self.crop_end_time is not None:
            if self.crop_end_time <= self.crop_start_time:
                from django.core.exceptions import ValidationError
                raise ValidationError({'crop_end_time': 'End time must be after start time'})
            
            crop_duration = self.crop_end_time - self.crop_start_time
            if crop_duration > 14:
                from django.core.exceptions import ValidationError
                raise ValidationError({'crop_end_time': 'Crop duration cannot exceed 14 seconds'})

    @property
    def is_cropped(self):
        """Check if this reel was cropped from a longer video"""
        return self.crop_start_time is not None and self.crop_end_time is not None

    @property
    def crop_duration(self):
        """Get the duration of the crop"""
        if self.is_cropped:
            return self.crop_end_time - self.crop_start_time
        return self.duration


class Comment(models.Model):
    """Comments for posts and reels"""
    
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='comments')
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name='comments',
        blank=True,
        null=True
    )
    reel = models.ForeignKey(
        Reel,
        on_delete=models.CASCADE,
        related_name='comments',
        blank=True,
        null=True
    )
    parent_comment = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='replies'
    )
    
    content = models.TextField(max_length=1000)
    likes_count = models.PositiveIntegerField(default=0)
    replies_count = models.PositiveIntegerField(default=0)
    
    # Moderation
    is_active = models.BooleanField(default=True)
    is_edited = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Comment')
        verbose_name_plural = _('Comments')
        ordering = ['-created_at']
    
    def __str__(self):
        content_preview = self.content[:50] + "..." if len(self.content) > 50 else self.content
        return f"{self.author.username}: {content_preview}"
    
    @property
    def is_reply(self):
        return self.parent_comment is not None


class ContentReport(models.Model):
    """Content reporting system"""
    
    REPORT_TYPE_CHOICES = [
        ('spam', 'Spam'),
        ('harassment', 'Harassment'),
        ('hate_speech', 'Hate Speech'),
        ('violence', 'Violence'),
        ('nudity', 'Nudity/Sexual Content'),
        ('misinformation', 'False Information'),
        ('copyright', 'Copyright Violation'),
        ('other', 'Other'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('reviewed', 'Reviewed'),
        ('resolved', 'Resolved'),
        ('dismissed', 'Dismissed'),
    ]
    
    reporter = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reports_made')
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='reports'
    )
    reel = models.ForeignKey(
        Reel,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='reports'
    )
    comment = models.ForeignKey(
        Comment,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='reports'
    )
    
    report_type = models.CharField(max_length=20, choices=REPORT_TYPE_CHOICES)
    description = models.TextField(max_length=500)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Admin review
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='reports_reviewed'
    )
    admin_notes = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Content Report')
        verbose_name_plural = _('Content Reports')
        ordering = ['-created_at']
    
    def __str__(self):
        content_type = "Post" if self.post else "Reel" if self.reel else "Comment"
        return f"Report: {content_type} - {self.report_type}"
