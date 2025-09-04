from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from django.core.paginator import Paginator
import logging

logger = logging.getLogger(__name__)

@login_required
@require_http_methods(["GET"])
def unread_notifications(request):
    """Get unread notifications for the current user"""
    try:
        # Try to import Notification model
        try:
            from interactions.models import Notification
            
            # Get unread notifications
            notifications = Notification.objects.filter(
                recipient=request.user,
                is_read=False
            ).order_by('-created_at')[:10]  # Latest 10 unread notifications
            
            # Format notifications for JSON response
            notifications_data = []
            for notification in notifications:
                notifications_data.append({
                    'id': notification.id,
                    'title': getattr(notification, 'title', 'Notification'),
                    'message': getattr(notification, 'message', 'You have a new notification'),
                    'type': getattr(notification, 'notification_type', 'info'),
                    'created_at': notification.created_at.isoformat() if hasattr(notification, 'created_at') else '',
                    'is_read': getattr(notification, 'is_read', False),
                })
            
            return JsonResponse({
                'success': True,
                'count': len(notifications_data),
                'notifications': notifications_data
            })
            
        except ImportError:
            # Notification model doesn't exist yet - return empty
            return JsonResponse({
                'success': True,
                'count': 0,
                'notifications': []
            })
        
    except Exception as e:
        logger.error(f"Error fetching notifications: {e}")
        return JsonResponse({
            'success': False,
            'error': 'Failed to fetch notifications',
            'count': 0,
            'notifications': []
        }, status=500)


@login_required 
@require_http_methods(["POST"])
def mark_notification_read(request, notification_id):
    """Mark a notification as read"""
    try:
        try:
            from interactions.models import Notification
            
            notification = Notification.objects.get(
                id=notification_id,
                recipient=request.user
            )
            notification.is_read = True
            notification.save()
            
            return JsonResponse({
                'success': True,
                'message': 'Notification marked as read'
            })
            
        except ImportError:
            return JsonResponse({
                'success': False,
                'error': 'Notifications not available'
            }, status=404)
            
    except Exception as e:
        logger.error(f"Error marking notification as read: {e}")
        return JsonResponse({
            'success': False,
            'error': 'Failed to mark notification as read'
        }, status=500)


@login_required
@require_http_methods(["GET"])
def notifications_list(request):
    """Get paginated list of all notifications"""
    try:
        try:
            from interactions.models import Notification
            
            page = int(request.GET.get('page', 1))
            per_page = int(request.GET.get('per_page', 20))
            
            # Get all notifications for the user
            notifications_queryset = Notification.objects.filter(
                recipient=request.user
            ).order_by('-created_at')
            
            # Paginate
            paginator = Paginator(notifications_queryset, per_page)
            notifications_page = paginator.get_page(page)
            
            # Format notifications
            notifications_data = []
            for notification in notifications_page:
                notifications_data.append({
                    'id': notification.id,
                    'title': getattr(notification, 'title', 'Notification'),
                    'message': getattr(notification, 'message', 'You have a new notification'),
                    'type': getattr(notification, 'notification_type', 'info'),
                    'created_at': notification.created_at.isoformat() if hasattr(notification, 'created_at') else '',
                    'is_read': getattr(notification, 'is_read', False),
                })
            
            return JsonResponse({
                'success': True,
                'notifications': notifications_data,
                'pagination': {
                    'page': page,
                    'per_page': per_page,
                    'total_pages': paginator.num_pages,
                    'total_count': paginator.count,
                    'has_next': notifications_page.has_next(),
                    'has_previous': notifications_page.has_previous(),
                }
            })
            
        except ImportError:
            return JsonResponse({
                'success': True,
                'notifications': [],
                'pagination': {
                    'page': 1,
                    'per_page': 20,
                    'total_pages': 0,
                    'total_count': 0,
                    'has_next': False,
                    'has_previous': False,
                }
            })
        
    except Exception as e:
        logger.error(f"Error fetching notifications list: {e}")
        return JsonResponse({
            'success': False,
            'error': 'Failed to fetch notifications',
            'notifications': [],
        }, status=500)
