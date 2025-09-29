from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

app_name = 'accounts'

# API Router for DRF views (if any)
router = DefaultRouter()

# Frontend URLs
frontend_patterns = [
    # Authentication URLs
    path('login/', views.user_login, name='login'),
    path('register/', views.register, name='register'),
    path('logout/', views.user_logout, name='logout'),
    
    # Main app URLs
    path('feed/', views.feed, name='feed'),  # Public feed (default)
    path('following/', views.following_feed, name='following_feed'),  # Personal following feed
    path('liked/', views.liked_feed, name='liked'),  # Liked posts/reels
    path('saved/', views.saved_feed, name='saved'),  # Saved posts/reels
    path('discover/', views.discover, name='discover'),
    path('businesses/', views.businesses, name='businesses'),
    path('notifications/', views.notifications, name='notifications'),
    path('messages/', views.messages_view, name='messages'),
    path('search/', views.search, name='search'),
    
    # Profile URLs
    path('profile/<str:username>/', views.profile, name='profile'),
    
    # API endpoints for AJAX
    path('api/like/', views.api_like_content, name='api_like_content'),
    path('api/follow/', views.api_follow_user, name='api_follow_user'),
    
    # API v1 endpoints
    path('api/v1/', include('accounts.api_urls')),
]

urlpatterns = router.urls + frontend_patterns
