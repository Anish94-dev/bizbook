"""
URL Configuration for Facebook-Style Interactions API
"""

from django.urls import path
from . import facebook_api_views

app_name = 'facebook_interactions'

urlpatterns = [
    # Core interaction endpoints
    path('api/interactions/like/', facebook_api_views.facebook_like_content, name='like'),
    path('api/interactions/comment/', facebook_api_views.facebook_add_comment, name='add_comment'),
    path('api/interactions/comments/', facebook_api_views.facebook_get_comments, name='get_comments'),
    path('api/interactions/share/', facebook_api_views.facebook_share_content, name='share'),
    path('api/interactions/save/', facebook_api_views.facebook_save_content, name='save'),
    
    # Engagement statistics
    path('api/interactions/<str:content_type>/<int:content_id>/stats/', 
         facebook_api_views.facebook_get_engagement_stats, name='engagement_stats'),
]