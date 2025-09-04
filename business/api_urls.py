# API URL patterns for dashboard functionality
from django.urls import path
from . import api_views

app_name = 'business_api'

urlpatterns = [
    # Dashboard API endpoints
    path('dashboard/weekly-stats/', api_views.WeeklyStatsAPIView.as_view(), name='weekly_stats'),
    path('dashboard/real-time-stats/', api_views.RealTimeStatsAPIView.as_view(), name='real_time_stats'),
    path('dashboard/top-posts/', api_views.TopPostsAPIView.as_view(), name='top_posts'),
    path('dashboard/detailed-stats/<str:stat_type>/', api_views.DetailedStatsAPIView.as_view(), name='detailed_stats'),
    path('dashboard/track-action/', api_views.TrackActionAPIView.as_view(), name='track_action'),
    path('notifications/unread/', api_views.NotificationsAPIView.as_view(), name='notifications_unread'),  # stub
]
