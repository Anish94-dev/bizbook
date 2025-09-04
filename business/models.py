from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _
from django.core.validators import RegexValidator
from PIL import Image
import os

User = get_user_model()


class BusinessCategory(models.Model):
    """Business Categories"""
    
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon = models.ImageField(upload_to='category_icons/', blank=True, null=True)
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='subcategories'
    )
    is_active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Business Category')
        verbose_name_plural = _('Business Categories')
        ordering = ['order', 'name']
    
    def __str__(self):
        return self.name


class Business(models.Model):
    """Business Profile"""
    
    BUSINESS_TYPE_CHOICES = [
        ('sole_proprietorship', 'Sole Proprietorship'),
        ('partnership', 'Partnership'),
        ('corporation', 'Corporation'),
        ('llc', 'Limited Liability Company'),
        ('nonprofit', 'Non-Profit Organization'),
        ('other', 'Other'),
    ]
    
    VERIFICATION_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('verified', 'Verified'),
        ('rejected', 'Rejected'),
        ('suspended', 'Suspended'),
    ]
    
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='businesses')
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    business_type = models.CharField(
        max_length=30,
        choices=BUSINESS_TYPE_CHOICES,
        default='sole_proprietorship'
    )
    category = models.ForeignKey(
        BusinessCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    
    # Contact Information
    email = models.EmailField()
    phone_regex = RegexValidator(
        regex=r'^\+?1?\d{9,15}$',
        message="Phone number format: '+999999999'. Up to 15 digits allowed."
    )
    phone = models.CharField(validators=[phone_regex], max_length=17)
    website = models.URLField(blank=True, null=True)
    
    # Address
    street_address = models.CharField(max_length=200)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    country = models.CharField(max_length=100)
    latitude = models.FloatField(blank=True, null=True)
    longitude = models.FloatField(blank=True, null=True)
    
    # Business Details
    description = models.TextField(max_length=2000)
    tagline = models.CharField(max_length=200, blank=True)
    founded_year = models.PositiveIntegerField(blank=True, null=True)
    employee_count = models.CharField(
        max_length=20,
        choices=[
            ('1-10', '1-10 employees'),
            ('11-50', '11-50 employees'),
            ('51-200', '51-200 employees'),
            ('201-500', '201-500 employees'),
            ('500+', '500+ employees'),
        ],
        blank=True
    )
    
    # Media
    logo = models.ImageField(upload_to='business_logos/', blank=True, null=True)
    cover_image = models.ImageField(upload_to='business_covers/', blank=True, null=True)
    
    # Business Hours
    hours_monday = models.CharField(max_length=20, blank=True, default="9:00 AM - 5:00 PM")
    hours_tuesday = models.CharField(max_length=20, blank=True, default="9:00 AM - 5:00 PM")
    hours_wednesday = models.CharField(max_length=20, blank=True, default="9:00 AM - 5:00 PM")
    hours_thursday = models.CharField(max_length=20, blank=True, default="9:00 AM - 5:00 PM")
    hours_friday = models.CharField(max_length=20, blank=True, default="9:00 AM - 5:00 PM")
    hours_saturday = models.CharField(max_length=20, blank=True, default="Closed")
    hours_sunday = models.CharField(max_length=20, blank=True, default="Closed")
    
    # Social Media
    facebook_url = models.URLField(blank=True, null=True)
    twitter_url = models.URLField(blank=True, null=True)
    instagram_url = models.URLField(blank=True, null=True)
    linkedin_url = models.URLField(blank=True, null=True)
    youtube_url = models.URLField(blank=True, null=True)
    
    # Status and Verification
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    verification_status = models.CharField(
        max_length=20,
        choices=VERIFICATION_STATUS_CHOICES,
        default='pending'
    )
    verification_documents = models.FileField(
        upload_to='verification_docs/',
        blank=True,
        null=True
    )
    
    # Stats
    followers_count = models.PositiveIntegerField(default=0)
    posts_count = models.PositiveIntegerField(default=0)
    average_rating = models.FloatField(default=0.0)
    total_reviews = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Business')
        verbose_name_plural = _('Businesses')
        ordering = ['-created_at']
    
    def __str__(self):
        return self.name
    
    @property
    def full_address(self):
        return f"{self.street_address}, {self.city}, {self.state} {self.postal_code}, {self.country}"
    
    @property
    def is_verified(self):
        return self.verification_status == 'verified'
    
    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        
        # Resize logo if too large
        if self.logo:
            self._resize_image(self.logo.path, (200, 200))
        
        # Resize cover image if too large
        if self.cover_image:
            self._resize_image(self.cover_image.path, (1200, 400))
    
    def _resize_image(self, image_path, size):
        if os.path.exists(image_path):
            with Image.open(image_path) as img:
                img.thumbnail(size, Image.Resampling.LANCZOS)
                img.save(image_path, optimize=True, quality=85)


class BusinessFollower(models.Model):
    """Business Followers"""
    
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name='followers'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='following_businesses'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('business', 'user')
        verbose_name = _('Business Follower')
        verbose_name_plural = _('Business Followers')
    
    def __str__(self):
        return f"{self.user.username} follows {self.business.name}"


class BusinessReview(models.Model):
    """Business Reviews and Ratings"""
    
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name='reviews'
    )
    reviewer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='business_reviews'
    )
    rating = models.PositiveSmallIntegerField(
        choices=[(i, str(i)) for i in range(1, 6)],
        help_text="Rating from 1 to 5 stars"
    )
    title = models.CharField(max_length=200)
    review_text = models.TextField(max_length=1000)
    
    # Review metadata
    is_verified_purchase = models.BooleanField(default=False)
    helpful_votes = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ('business', 'reviewer')
        verbose_name = _('Business Review')
        verbose_name_plural = _('Business Reviews')
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.reviewer.username}'s review for {self.business.name} - {self.rating}⭐"


class BusinessGallery(models.Model):
    """Business Image Gallery"""
    
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name='gallery_images'
    )
    image = models.ImageField(upload_to='business_gallery/')
    caption = models.CharField(max_length=200, blank=True)
    order = models.PositiveIntegerField(default=0)
    is_featured = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = _('Business Gallery Image')
        verbose_name_plural = _('Business Gallery Images')
        ordering = ['order', '-created_at']
    
    def __str__(self):
        return f"{self.business.name} - Gallery Image"
    
    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        
        # Resize image if too large
        if self.image and os.path.exists(self.image.path):
            with Image.open(self.image.path) as img:
                img.thumbnail((800, 600), Image.Resampling.LANCZOS)
                img.save(self.image.path, optimize=True, quality=85)


class Service(models.Model):
    """Business Services/Products"""
    
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name='services'
    )
    name = models.CharField(max_length=200)
    description = models.TextField(max_length=1000)
    price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    price_type = models.CharField(
        max_length=20,
        choices=[
            ('fixed', 'Fixed Price'),
            ('hourly', 'Per Hour'),
            ('daily', 'Per Day'),
            ('monthly', 'Per Month'),
            ('custom', 'Custom Pricing'),
        ],
        default='fixed'
    )
    image = models.ImageField(upload_to='service_images/', blank=True, null=True)
    is_active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Service')
        verbose_name_plural = _('Services')
        ordering = ['order', 'name']
    
    def __str__(self):
        return f"{self.business.name} - {self.name}"
