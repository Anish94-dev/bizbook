from django.urls import path
from rest_framework.routers import DefaultRouter
from . import views
from . import reel_views
from . import engagement_api

app_name = 'content'

router = DefaultRouter()

urlpatterns = [
    # Post management
    path('create-post/', views.create_post, name='create_post'),
    path('post/<uuid:post_id>/', views.post_detail, name='post_detail'),
    
    # Reels management
    path('save-camera-reel/', reel_views.save_camera_reel, name='save_camera_reel'),
    path('crop-reel/', reel_views.crop_reel, name='crop_reel'),
    path('reels/', reel_views.reels_feed, name='reels_feed'),
    path('reels/<uuid:reel_id>/', reel_views.reel_detail, name='reel_detail'),
    path('my-reels/', reel_views.my_reels, name='my_reels'),
    path('reels/<uuid:reel_id>/delete/', reel_views.delete_reel, name='delete_reel'),
    
    # Reel interactions
    path('reels/<uuid:reel_id>/like/', reel_views.reel_like, name='reel_like'),
    
    # Video processing API
    path('video-info/', reel_views.video_info_api, name='video_info_api'),
    
    # Enhanced Engagement API - Production Ready
    path('api/engagement/like/', engagement_api.toggle_like, name='toggle_like'),
    path('api/engagement/reaction/set/', engagement_api.set_reaction, name='set_reaction'),
    path('api/engagement/reaction/remove/', engagement_api.remove_reaction, name='remove_reaction'),
    path('api/engagement/comment/', engagement_api.add_comment, name='add_comment'),
    path('api/engagement/share/', engagement_api.share_content, name='share_content'),
    path('api/engagement/save/', engagement_api.toggle_save, name='toggle_save'),
    path('api/engagement/<str:content_type>/<uuid:content_id>/', engagement_api.get_content_engagement, name='get_content_engagement'),
    path('api/engagement/<str:content_type>/<uuid:content_id>/comments/', engagement_api.get_comments, name='get_comments'),
    path('api/engagement/<str:content_type>/<uuid:content_id>/reactions/', engagement_api.get_content_reactions, name='get_content_reactions'),
    path('api/engagement/<str:content_type>/<uuid:content_id>/summary/', engagement_api.get_content_engagement_summary, name='get_content_engagement_summary'),
    
    # Legacy AJAX endpoints for interactions (backward compatibility)
    path('api/like/', views.like_content, name='like_content'),
    
    # CRUD API endpoints for posts and reels
    path('api/posts/<uuid:post_id>/', views.get_post, name='get_post'),
    path('api/posts/<uuid:post_id>/update/', views.update_post, name='update_post'),
    path('api/posts/<uuid:post_id>/delete/', views.delete_post, name='delete_post'),
    path('api/reels/<uuid:reel_id>/', views.get_reel, name='get_reel'),
    path('api/reels/<uuid:reel_id>/update/', views.update_reel, name='update_reel'),
    path('api/reels/<uuid:reel_id>/delete/', views.delete_reel, name='delete_reel'),
    path('api/comment/', views.comment_content, name='comment_content'),
    path('api/share/', views.share_content, name='share_content'),
    
    # Legacy endpoints (backward compatibility)
    path('api/like/post/<uuid:post_id>/', views.like_content, name='like_post'),
    path('api/comment/post/<uuid:post_id>/', views.comment_content, name='comment_post'),
]
