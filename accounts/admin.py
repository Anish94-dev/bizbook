from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.translation import gettext_lazy as _
from .models import User, UserProfile, UserSettings


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        (_('Personal info'), {
            'fields': (
                'first_name', 'last_name', 'email', 'phone_number', 
                'date_of_birth', 'bio', 'profile_picture', 'location'
            )
        }),
        (_('User Type'), {'fields': ('user_type', 'is_verified')}),
        (_('Social Media'), {
            'fields': ('website', 'facebook', 'twitter', 'instagram', 'linkedin'),
            'classes': ('collapse',)
        }),
        (_('Privacy'), {
            'fields': ('is_profile_public', 'allow_messages'),
            'classes': ('collapse',)
        }),
        (_('Permissions'), {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions'),
            'classes': ('collapse',)
        }),
        (_('Important dates'), {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'password1', 'password2', 'user_type'),
        }),
    )
    list_display = (
        'username', 'email', 'first_name', 'last_name', 
        'user_type', 'is_verified', 'is_staff', 'created_at'
    )
    list_filter = ('user_type', 'is_verified', 'is_staff', 'is_active', 'created_at')
    search_fields = ('username', 'first_name', 'last_name', 'email')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at')


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'experience_level', 'email_notifications', 'created_at')
    list_filter = ('experience_level', 'email_notifications', 'push_notifications', 'created_at')
    search_fields = ('user__username', 'user__email', 'interests', 'skills')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        (_('User'), {'fields': ('user',)}),
        (_('Profile Details'), {
            'fields': ('cover_photo', 'interests', 'skills', 'experience_level')
        }),
        (_('Privacy Settings'), {
            'fields': ('show_email', 'show_phone', 'show_birth_date'),
            'classes': ('collapse',)
        }),
        (_('Notifications'), {
            'fields': ('email_notifications', 'push_notifications', 'marketing_emails'),
            'classes': ('collapse',)
        }),
        (_('Timestamps'), {'fields': ('created_at', 'updated_at')}),
    )


@admin.register(UserSettings)
class UserSettingsAdmin(admin.ModelAdmin):
    list_display = ('user', 'theme', 'language', 'feed_algorithm', 'created_at')
    list_filter = ('theme', 'language', 'feed_algorithm', 'auto_play_videos', 'data_saver_mode')
    search_fields = ('user__username', 'user__email')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        (_('User'), {'fields': ('user',)}),
        (_('Appearance'), {'fields': ('theme', 'language')}),
        (_('Feed Preferences'), {'fields': ('feed_algorithm',)}),
        (_('Content Settings'), {
            'fields': ('show_sensitive_content', 'auto_play_videos', 'data_saver_mode')
        }),
        (_('Timestamps'), {'fields': ('created_at', 'updated_at')}),
    )
