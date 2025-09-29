"""
URL Configuration for Interactions API
"""

from django.urls import path
from . import views

app_name = 'interactions_api'

urlpatterns = [
    # Like functionality
    path('like/', views.like_content, name='like_content'),
    
    # Comment functionality
    path('comment/', views.add_comment, name='add_comment'),
    
    # Share functionality
    path('share/', views.share_content, name='share_content'),
    
    # Save functionality
    path('save/', views.save_content, name='save_content'),
]