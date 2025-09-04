from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from .models import (
    BusinessCategory, Business, BusinessFollower, 
    BusinessReview, BusinessGallery, Service
)


@admin.register(BusinessCategory)
class BusinessCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'parent', 'is_active', 'order', 'created_at')
    list_filter = ('is_active', 'parent', 'created_at')
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}
    ordering = ('order', 'name')


class BusinessGalleryInline(admin.TabularInline):
    model = BusinessGallery
    extra = 1
    fields = ('image', 'caption', 'order', 'is_featured')


class ServiceInline(admin.TabularInline):
    model = Service
    extra = 1
    fields = ('name', 'price', 'price_type', 'is_active', 'order')


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'owner', 'category', 'verification_status', 
        'is_active', 'followers_count', 'average_rating', 'created_at'
    )
    list_filter = (
        'verification_status', 'is_active', 'is_featured', 
        'business_type', 'category', 'created_at'
    )
    search_fields = ('name', 'owner__username', 'email', 'description')
    prepopulated_fields = {'slug': ('name',)}
    readonly_fields = (
        'followers_count', 'posts_count', 'average_rating', 
        'total_reviews', 'created_at', 'updated_at'
    )
    inlines = [BusinessGalleryInline, ServiceInline]
    
    fieldsets = (
        (_('Basic Information'), {
            'fields': (
                'owner', 'name', 'slug', 'business_type', 'category',
                'description', 'tagline', 'founded_year', 'employee_count'
            )
        }),
        (_('Contact Information'), {
            'fields': ('email', 'phone', 'website'),
        }),
        (_('Address'), {
            'fields': (
                'street_address', 'city', 'state', 'postal_code', 
                'country', 'latitude', 'longitude'
            )
        }),
        (_('Media'), {
            'fields': ('logo', 'cover_image'),
        }),
        (_('Business Hours'), {
            'fields': (
                'hours_monday', 'hours_tuesday', 'hours_wednesday',
                'hours_thursday', 'hours_friday', 'hours_saturday', 'hours_sunday'
            ),
            'classes': ('collapse',)
        }),
        (_('Social Media'), {
            'fields': (
                'facebook_url', 'twitter_url', 'instagram_url', 
                'linkedin_url', 'youtube_url'
            ),
            'classes': ('collapse',)
        }),
        (_('Status & Verification'), {
            'fields': (
                'is_active', 'is_featured', 'verification_status', 
                'verification_documents'
            )
        }),
        (_('Statistics'), {
            'fields': (
                'followers_count', 'posts_count', 'average_rating', 'total_reviews'
            ),
            'classes': ('collapse',)
        }),
        (_('Timestamps'), {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(BusinessFollower)
class BusinessFollowerAdmin(admin.ModelAdmin):
    list_display = ('user', 'business', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('user__username', 'business__name')
    ordering = ('-created_at',)


@admin.register(BusinessReview)
class BusinessReviewAdmin(admin.ModelAdmin):
    list_display = ('business', 'reviewer', 'rating', 'title', 'created_at')
    list_filter = ('rating', 'is_verified_purchase', 'created_at')
    search_fields = ('business__name', 'reviewer__username', 'title', 'review_text')
    readonly_fields = ('helpful_votes', 'created_at', 'updated_at')
    ordering = ('-created_at',)


@admin.register(BusinessGallery)
class BusinessGalleryAdmin(admin.ModelAdmin):
    list_display = ('business', 'caption', 'order', 'is_featured', 'created_at')
    list_filter = ('is_featured', 'created_at')
    search_fields = ('business__name', 'caption')
    ordering = ('business', 'order', '-created_at')


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ('business', 'name', 'price', 'price_type', 'is_active', 'order')
    list_filter = ('price_type', 'is_active', 'created_at')
    search_fields = ('business__name', 'name', 'description')
    ordering = ('business', 'order', 'name')
