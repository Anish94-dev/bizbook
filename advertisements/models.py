from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _
from django.core.validators import MinValueValidator, MaxValueValidator
import uuid

User = get_user_model()


class AdCampaign(models.Model):
    """Advertisement Campaign Model"""
    
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('active', 'Active'),
        ('paused', 'Paused'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]
    
    CAMPAIGN_TYPE_CHOICES = [
        ('brand_awareness', 'Brand Awareness'),
        ('traffic', 'Website Traffic'),
        ('engagement', 'Engagement'),
        ('conversions', 'Conversions'),
        ('lead_generation', 'Lead Generation'),
        ('app_installs', 'App Installs'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    advertiser = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ad_campaigns')
    business = models.ForeignKey(
        'business.Business',
        on_delete=models.CASCADE,
        related_name='ad_campaigns'
    )
    
    name = models.CharField(max_length=200)
    description = models.TextField(max_length=1000, blank=True)
    campaign_type = models.CharField(max_length=20, choices=CAMPAIGN_TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    
    # Budget and scheduling
    daily_budget = models.DecimalField(max_digits=10, decimal_places=2)
    total_budget = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    start_date = models.DateTimeField()
    end_date = models.DateTimeField(blank=True, null=True)
    
    # Targeting
    target_locations = models.JSONField(default=list, blank=True)
    target_age_min = models.PositiveIntegerField(
        validators=[MinValueValidator(13), MaxValueValidator(100)],
        default=18
    )
    target_age_max = models.PositiveIntegerField(
        validators=[MinValueValidator(13), MaxValueValidator(100)],
        default=65
    )
    target_gender = models.CharField(
        max_length=10,
        choices=[
            ('all', 'All'),
            ('male', 'Male'),
            ('female', 'Female'),
            ('other', 'Other'),
        ],
        default='all'
    )
    target_interests = models.JSONField(default=list, blank=True)
    target_keywords = models.JSONField(default=list, blank=True)
    
    # Performance metrics
    total_spend = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_impressions = models.PositiveIntegerField(default=0)
    total_clicks = models.PositiveIntegerField(default=0)
    total_conversions = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Ad Campaign')
        verbose_name_plural = _('Ad Campaigns')
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} - {self.business.name}"
    
    @property
    def click_through_rate(self):
        if self.total_impressions > 0:
            return (self.total_clicks / self.total_impressions) * 100
        return 0
    
    @property
    def cost_per_click(self):
        if self.total_clicks > 0:
            return float(self.total_spend) / self.total_clicks
        return 0
    
    @property
    def conversion_rate(self):
        if self.total_clicks > 0:
            return (self.total_conversions / self.total_clicks) * 100
        return 0


class Advertisement(models.Model):
    """Individual Advertisement Model"""
    
    AD_TYPE_CHOICES = [
        ('image', 'Image Ad'),
        ('video', 'Video Ad'),
        ('carousel', 'Carousel Ad'),
        ('story', 'Story Ad'),
        ('reel', 'Reel Ad'),
        ('text', 'Text Ad'),
    ]
    
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('pending_review', 'Pending Review'),
        ('approved', 'Approved'),
        ('active', 'Active'),
        ('paused', 'Paused'),
        ('rejected', 'Rejected'),
        ('completed', 'Completed'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    campaign = models.ForeignKey(AdCampaign, on_delete=models.CASCADE, related_name='advertisements')
    
    # Ad content
    title = models.CharField(max_length=200)
    description = models.TextField(max_length=500)
    ad_type = models.CharField(max_length=20, choices=AD_TYPE_CHOICES)
    
    # Call to action
    cta_text = models.CharField(
        max_length=20,
        choices=[
            ('learn_more', 'Learn More'),
            ('shop_now', 'Shop Now'),
            ('sign_up', 'Sign Up'),
            ('contact_us', 'Contact Us'),
            ('download', 'Download'),
            ('book_now', 'Book Now'),
            ('get_quote', 'Get Quote'),
            ('call_now', 'Call Now'),
        ],
        default='learn_more'
    )
    cta_url = models.URLField()
    
    # Media
    primary_image = models.ImageField(upload_to='ad_images/', blank=True, null=True)
    video_file = models.FileField(upload_to='ad_videos/', blank=True, null=True)
    
    # Status and review
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    review_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='reviewed_ads'
    )
    reviewed_at = models.DateTimeField(blank=True, null=True)
    
    # Performance metrics
    impressions = models.PositiveIntegerField(default=0)
    clicks = models.PositiveIntegerField(default=0)
    conversions = models.PositiveIntegerField(default=0)
    spend = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Advertisement')
        verbose_name_plural = _('Advertisements')
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.title} - {self.campaign.name}"


class AdMedia(models.Model):
    """Media files for carousel and multi-media ads"""
    
    advertisement = models.ForeignKey(
        Advertisement,
        on_delete=models.CASCADE,
        related_name='media_files'
    )
    image = models.ImageField(upload_to='ad_carousel/', blank=True, null=True)
    video = models.FileField(upload_to='ad_carousel/', blank=True, null=True)
    caption = models.CharField(max_length=200, blank=True)
    order = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = _('Ad Media')
        verbose_name_plural = _('Ad Media')
        ordering = ['order', 'created_at']
    
    def __str__(self):
        return f"{self.advertisement.title} - Media {self.order}"


class AdInteraction(models.Model):
    """Track user interactions with advertisements"""
    
    INTERACTION_TYPE_CHOICES = [
        ('impression', 'Impression'),
        ('click', 'Click'),
        ('conversion', 'Conversion'),
        ('share', 'Share'),
        ('save', 'Save'),
        ('report', 'Report'),
    ]
    
    advertisement = models.ForeignKey(
        Advertisement,
        on_delete=models.CASCADE,
        related_name='interactions'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='ad_interactions'
    )
    interaction_type = models.CharField(max_length=20, choices=INTERACTION_TYPE_CHOICES)
    
    # Analytics data
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    user_agent = models.TextField(blank=True)
    device_type = models.CharField(
        max_length=20,
        choices=[
            ('desktop', 'Desktop'),
            ('mobile', 'Mobile'),
            ('tablet', 'Tablet'),
        ],
        blank=True
    )
    location = models.CharField(max_length=100, blank=True)
    referrer_url = models.URLField(blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = _('Ad Interaction')
        verbose_name_plural = _('Ad Interactions')
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.interaction_type} - {self.advertisement.title}"


class AdBudgetSpend(models.Model):
    """Track daily ad budget spending"""
    
    campaign = models.ForeignKey(AdCampaign, on_delete=models.CASCADE, related_name='daily_spends')
    date = models.DateField()
    amount_spent = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    impressions = models.PositiveIntegerField(default=0)
    clicks = models.PositiveIntegerField(default=0)
    conversions = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Ad Budget Spend')
        verbose_name_plural = _('Ad Budget Spends')
        unique_together = ('campaign', 'date')
        ordering = ['-date']
    
    def __str__(self):
        return f"{self.campaign.name} - {self.date} - ${self.amount_spent}"


class PromotedPost(models.Model):
    """Posts promoted as advertisements"""
    
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('paused', 'Paused'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]
    
    post = models.ForeignKey('content.Post', on_delete=models.CASCADE, related_name='promotions')
    reel = models.ForeignKey('content.Reel', on_delete=models.CASCADE, related_name='promotions', blank=True, null=True)
    campaign = models.ForeignKey(AdCampaign, on_delete=models.CASCADE, related_name='promoted_posts')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    budget_allocated = models.DecimalField(max_digits=10, decimal_places=2)
    amount_spent = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    # Performance metrics
    boosted_impressions = models.PositiveIntegerField(default=0)
    boosted_clicks = models.PositiveIntegerField(default=0)
    boosted_engagements = models.PositiveIntegerField(default=0)
    
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Promoted Post')
        verbose_name_plural = _('Promoted Posts')
        ordering = ['-created_at']
    
    def __str__(self):
        content_type = "Post" if self.post else "Reel"
        return f"Promoted {content_type} - {self.campaign.name}"
