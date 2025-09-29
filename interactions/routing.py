from django.urls import re_path, path
from . import simple_consumers

websocket_urlpatterns = [
    # Simple Chat WebSocket connections (no encryption)
    re_path(r'ws/chat/', simple_consumers.SimpleChatConsumer.as_asgi()),
    re_path(r'ws/notifications/', simple_consumers.SimpleNotificationConsumer.as_asgi()),
    re_path(r'ws/engagement/$', simple_consumers.EngagementConsumer.as_asgi()),
    
    # Room-based connections (for future group chat features)
    re_path(r'ws/chat/(?P<room_name>\w+)/$', simple_consumers.SimpleChatConsumer.as_asgi()),
]
