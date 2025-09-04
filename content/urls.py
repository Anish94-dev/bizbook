from django.urls import path
from rest_framework.routers import DefaultRouter

app_name = 'content'

router = DefaultRouter()

# Basic frontend patterns (to be expanded)
frontend_patterns = [
    # Add content-specific URLs here
]

from django.urls import path
from . import views

app_name = 'content'

urlpatterns = [
    # Post management
    path('create-post/', views.create_post, name='create_post'),
    path('post/<uuid:post_id>/', views.post_detail, name='post_detail'),
    
    # AJAX endpoints for interactions
    path('api/like/', views.like_content, name='like_content'),
    path('api/comment/', views.comment_content, name='comment_content'),
    path('api/share/', views.share_content, name='share_content'),
    
    # Legacy endpoints (backward compatibility)
    path('api/like/post/<uuid:post_id>/', views.like_content, name='like_post'),
    path('api/comment/post/<uuid:post_id>/', views.comment_content, name='comment_post'),
]
