from django.urls import path
from rest_framework.routers import DefaultRouter
from . import views, chat_views

app_name = 'interactions'

router = DefaultRouter()

# Chat system URLs
chat_patterns = [
    # Main chat interface
    path('chat/', chat_views.chat_interface, name='chat_interface'),
    
    # Conversation management
    path('api/conversations/', chat_views.get_user_conversations, name='get_conversations'),
    path('api/conversations/create/', chat_views.create_conversation, name='create_conversation'),
    path('api/conversations/<uuid:conversation_id>/', chat_views.conversation_detail, name='conversation_detail'),
    path('api/conversations/<uuid:conversation_id>/delete/', chat_views.delete_conversation, name='delete_conversation'),
    
    # Message management
    path('api/messages/send/', chat_views.send_message, name='send_message'),
    
    # User management
    path('api/users/search/', chat_views.search_users, name='search_users'),
    path('api/users/block/', chat_views.block_user, name='block_user'),
    path('api/users/unblock/', chat_views.unblock_user, name='unblock_user'),
    
    # Settings and encryption
    path('api/encryption/setup/', chat_views.setup_encryption, name='setup_encryption'),
    path('api/settings/update/', chat_views.update_chat_settings, name='update_chat_settings'),
    
    # Data export (GDPR compliance)
    path('api/export/', chat_views.export_chat_data, name='export_chat_data'),
]

# Basic frontend patterns (to be expanded)
frontend_patterns = [
    # Add other interaction-specific URLs here
]

urlpatterns = router.urls + chat_patterns + frontend_patterns
