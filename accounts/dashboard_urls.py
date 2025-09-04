from django.urls import path
from . import dashboard_views

app_name = 'dashboard'

# Dashboard URL patterns
urlpatterns = [
    # User Dashboard
    path('', dashboard_views.UserDashboardView.as_view(), name='dashboard'),
    
    # Profile Management
    path('profile/edit/', dashboard_views.ProfileEditView.as_view(), name='profile_edit'),
    path('profile/picture/', dashboard_views.ProfilePictureUpdateView.as_view(), name='profile_picture'),
    path('profile/cover-photo/', dashboard_views.CoverPhotoUploadView.as_view(), name='cover_photo_upload'),
    
    # Content Management
    path('content/', dashboard_views.UserContentView.as_view(), name='content'),
    path('content/posts/', dashboard_views.UserPostsView.as_view(), name='posts'),
    path('content/reels/', dashboard_views.UserReelsView.as_view(), name='reels'),
    path('content/saved/', dashboard_views.SavedContentView.as_view(), name='saved_content'),
    
    # Activity & Analytics
    path('activity/', dashboard_views.UserActivityView.as_view(), name='activity'),
    path('analytics/', dashboard_views.UserAnalyticsView.as_view(), name='analytics'),
    
    # Settings & Preferences  
    path('settings/', dashboard_views.UserSettingsView.as_view(), name='settings'),
    path('settings/privacy/', dashboard_views.PrivacySettingsView.as_view(), name='privacy_settings'),
    path('settings/notifications/', dashboard_views.NotificationSettingsView.as_view(), name='notification_settings'),
    
    # Social Features
    path('followers/', dashboard_views.FollowersView.as_view(), name='followers'),
    path('following/', dashboard_views.FollowingView.as_view(), name='following'),
    
    # Business Quick Actions (for regular users)
    path('create-business/', dashboard_views.QuickBusinessCreateView.as_view(), name='quick_business_create'),
]
