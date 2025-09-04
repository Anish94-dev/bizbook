from django.urls import path
from . import api_views

app_name = 'accounts_api'

urlpatterns = [
    # Notifications API
    path('notifications/unread/', api_views.unread_notifications, name='unread_notifications'),
    path('notifications/', api_views.notifications_list, name='notifications_list'),
    path('notifications/<int:notification_id>/read/', api_views.mark_notification_read, name='mark_notification_read'),
]
