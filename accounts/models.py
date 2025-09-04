from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from django.contrib.sessions.models import Session
import uuid


class User(AbstractUser):
    """Custom User Model"""
    
    USER_TYPE_CHOICES = [
        ('regular', 'Regular User'),
        ('business', 'Business Owner'),
        ('admin', 'Admin'),
    ]
    
    email = models.EmailField(_('email address'), unique=True)
    user_type = models.CharField(
        max_length=20,
        choices=USER_TYPE_CHOICES,
        default='regular'
    )
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    is_verified = models.BooleanField(default=False)
    profile_picture = models.ImageField(
        upload_to='profile_pictures/',
        blank=True,
        null=True
    )
    cover_photo = models.ImageField(
        upload_to='cover_photos/',
        blank=True,
        null=True,
        help_text='Recommended size: 1200x320 pixels'
    )
    date_of_birth = models.DateField(blank=True, null=True)
    bio = models.TextField(max_length=500, blank=True)
    website = models.URLField(blank=True, null=True)
    location = models.CharField(max_length=100, blank=True)
    
    # Social media links
    facebook = models.URLField(blank=True, null=True)
    twitter = models.URLField(blank=True, null=True)
    instagram = models.URLField(blank=True, null=True)
    linkedin = models.URLField(blank=True, null=True)
    
    # Privacy settings
    is_profile_public = models.BooleanField(default=True)
    allow_messages = models.BooleanField(default=True)
    
    # User engagement metrics
    posts_count = models.PositiveIntegerField(default=0)
    followers_count = models.PositiveIntegerField(default=0)
    following_count = models.PositiveIntegerField(default=0)
    
    # Session and activity tracking
    last_seen = models.DateTimeField(auto_now=True)
    is_online = models.BooleanField(default=False)
    total_login_count = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username', 'first_name', 'last_name']
    
    class Meta:
        db_table = 'auth_user'
        indexes = [
            models.Index(fields=['email']),
            models.Index(fields=['user_type']),
            models.Index(fields=['is_verified']),
            models.Index(fields=['last_seen']),
        ]
    
    def __str__(self):
        return f"{self.get_full_name()} ({self.email})"
    
    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip() or self.username
    
    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()
    
    @property
    def is_business_user(self):
        return self.user_type == 'business'
    
    @property
    def is_regular_user(self):
        return self.user_type == 'regular'
    
    def update_online_status(self, is_online=True):
        """Update user's online status"""
        self.is_online = is_online
        self.last_seen = timezone.now()
        if is_online:
            self.total_login_count += 1
        self.save(update_fields=['is_online', 'last_seen', 'total_login_count'])

    class Meta:
        verbose_name = _('User')
        verbose_name_plural = _('Users')


class UserSession(models.Model):
    """Track user sessions for analytics and security"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='user_sessions')
    session_key = models.CharField(max_length=40, unique=True)
    
    # Session details
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField()
    device_type = models.CharField(max_length=50, blank=True)  # mobile, desktop, tablet
    browser = models.CharField(max_length=100, blank=True)
    os = models.CharField(max_length=100, blank=True)
    
    # Location (optional)
    country = models.CharField(max_length=100, blank=True)
    city = models.CharField(max_length=100, blank=True)
    
    # Session lifecycle
    login_time = models.DateTimeField(auto_now_add=True)
    last_activity = models.DateTimeField(auto_now=True)
    logout_time = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        verbose_name = _('User Session')
        verbose_name_plural = _('User Sessions')
        ordering = ['-login_time']
        indexes = [
            models.Index(fields=['user', '-login_time']),
            models.Index(fields=['session_key']),
            models.Index(fields=['is_active']),
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.login_time}"
    
    def mark_logout(self):
        """Mark session as logged out"""
        self.logout_time = timezone.now()
        self.is_active = False
        self.save(update_fields=['logout_time', 'is_active'])


class UserActivity(models.Model):
    """Track user activities for analytics and feed personalization"""
    
    ACTIVITY_TYPES = [
        ('login', 'Login'),
        ('logout', 'Logout'),
        ('post_create', 'Post Created'),
        ('post_like', 'Post Liked'),
        ('post_comment', 'Post Commented'),
        ('post_share', 'Post Shared'),
        ('profile_view', 'Profile Viewed'),
        ('business_follow', 'Business Followed'),
        ('user_follow', 'User Followed'),
        ('search', 'Search Performed'),
        ('page_view', 'Page Viewed'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='account_activities')
    session = models.ForeignKey(UserSession, on_delete=models.CASCADE, related_name='session_activities', null=True)
    
    activity_type = models.CharField(max_length=20, choices=ACTIVITY_TYPES)
    description = models.TextField(blank=True)
    
    # Related objects (generic foreign key could be used here)
    related_object_type = models.CharField(max_length=50, blank=True)  # 'post', 'user', 'business'
    related_object_id = models.CharField(max_length=100, blank=True)
    
    # Metadata
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = _('User Activity')
        verbose_name_plural = _('User Activities')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['activity_type', '-created_at']),
            models.Index(fields=['session']),
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.get_activity_type_display()}"


class UserPreferences(models.Model):
    """Store user preferences and settings"""
    
    NOTIFICATION_FREQUENCY = [
        ('instant', 'Instant'),
        ('daily', 'Daily Digest'),
        ('weekly', 'Weekly Digest'),
        ('never', 'Never'),
    ]
    
    FEED_ALGORITHM = [
        ('chronological', 'Chronological'),
        ('personalized', 'Personalized'),
        ('trending', 'Trending First'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='preferences')
    
    # Notification preferences
    email_notifications = models.BooleanField(default=True)
    push_notifications = models.BooleanField(default=True)
    sms_notifications = models.BooleanField(default=False)
    notification_frequency = models.CharField(max_length=20, choices=NOTIFICATION_FREQUENCY, default='instant')
    
    # Feed preferences
    feed_algorithm = models.CharField(max_length=20, choices=FEED_ALGORITHM, default='personalized')
    show_suggested_posts = models.BooleanField(default=True)
    show_trending_hashtags = models.BooleanField(default=True)
    
    # Privacy preferences
    profile_visibility = models.CharField(
        max_length=20,
        choices=[('public', 'Public'), ('followers', 'Followers Only'), ('private', 'Private')],
        default='public'
    )
    allow_search_by_email = models.BooleanField(default=True)
    allow_search_by_phone = models.BooleanField(default=False)
    
    # Content preferences
    preferred_languages = models.JSONField(default=list, blank=True)
    blocked_keywords = models.JSONField(default=list, blank=True)
    blocked_users = models.ManyToManyField(User, blank=True, related_name='blocked_by')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('User Preferences')
        verbose_name_plural = _('User Preferences')
    
    def __str__(self):
        return f"{self.user.username} Preferences"


class UserProfile(models.Model):
    """Extended User Profile"""
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    cover_photo = models.ImageField(
        upload_to='cover_photos/',
        blank=True,
        null=True
    )
    interests = models.TextField(blank=True, help_text="Comma-separated interests")
    skills = models.TextField(blank=True, help_text="Comma-separated skills")
    experience_level = models.CharField(
        max_length=20,
        choices=[
            ('beginner', 'Beginner'),
            ('intermediate', 'Intermediate'),
            ('expert', 'Expert'),
        ],
        blank=True
    )
    
    # Privacy settings
    show_email = models.BooleanField(default=False)
    show_phone = models.BooleanField(default=False)
    show_birth_date = models.BooleanField(default=False)
    
    # Notification preferences
    email_notifications = models.BooleanField(default=True)
    push_notifications = models.BooleanField(default=True)
    marketing_emails = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('User Profile')
        verbose_name_plural = _('User Profiles')
    
    def __str__(self):
        return f"{self.user.username}'s Profile"


class UserSettings(models.Model):
    """User Application Settings"""
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='settings')
    
    # Theme preferences
    theme = models.CharField(
        max_length=10,
        choices=[
            ('light', 'Light'),
            ('dark', 'Dark'),
            ('auto', 'Auto'),
        ],
        default='light'
    )
    
    # Language preference
    language = models.CharField(
        max_length=10,
        choices=[
            ('en', 'English'),
            ('es', 'Spanish'),
            ('fr', 'French'),
            ('de', 'German'),
        ],
        default='en'
    )
    
    # Feed preferences
    feed_algorithm = models.CharField(
        max_length=20,
        choices=[
            ('chronological', 'Chronological'),
            ('recommended', 'Recommended'),
            ('trending', 'Trending'),
        ],
        default='recommended'
    )
    
    # Content preferences
    show_sensitive_content = models.BooleanField(default=False)
    auto_play_videos = models.BooleanField(default=True)
    data_saver_mode = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('User Settings')
        verbose_name_plural = _('User Settings')
    
    def __str__(self):
        return f"{self.user.username}'s Settings"
