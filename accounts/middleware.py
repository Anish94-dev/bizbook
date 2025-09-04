from django.contrib.sessions.models import Session
from django.contrib.auth import logout, get_user_model
from django.shortcuts import redirect
from django.contrib import messages
from django.utils import timezone
from django.core.cache import cache
try:
    from django.contrib.gis.geoip2 import GeoIP2  # Requires GeoIP libraries
except Exception:  # ImportError or missing libgeoip
    GeoIP2 = None
from accounts.models import UserSession, UserActivity
from datetime import timedelta
import logging

User = get_user_model()
logger = logging.getLogger(__name__)


class ProfessionalSessionMiddleware:
    """
    Professional session management with user tracking, analytics, and security
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        self.geo = None
        if GeoIP2 is not None:
            try:
                self.geo = GeoIP2()
            except Exception:
                logger.warning("GeoIP2 database not available for location tracking")
        else:
            logger.info("GeoIP2 not installed; skipping location enrichment")

    def __call__(self, request):
        # Process request
        if request.user.is_authenticated:
            # Track user session and activity
            self._handle_user_session(request)

            # Update last activity
            request.session['last_activity'] = timezone.now().isoformat()
            request.session['user_type'] = request.user.user_type

            # Set session timeout based on user type
            if request.user.user_type == 'business':
                request.session.set_expiry(60 * 60 * 8)  # 8 hours
            elif request.user.is_superuser:
                request.session.set_expiry(60 * 60 * 2)  # 2 hours
            else:
                request.session.set_expiry(60 * 60 * 4)  # 4 hours

            # Track user activity
            self._track_user_activity(request)

            # Update online status unless testing
            from django.conf import settings
            if not getattr(settings, 'TESTING', False):
                self._update_online_status(request)

        response = self.get_response(request)
        return response
    
    def _handle_user_session(self, request):
        """Handle user session tracking"""
        session_key = request.session.session_key
        if not session_key:
            request.session.create()
            session_key = request.session.session_key
        
        # Get IP address and user agent
        ip_address = self._get_client_ip(request)
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        
        # Get or create UserSession
        try:
            user_session, created = UserSession.objects.get_or_create(
                session_key=session_key,
                defaults={
                    'user': request.user,
                    'ip_address': ip_address,
                    'user_agent': user_agent,
                    'device_type': self._detect_device_type(user_agent),
                    'browser': self._detect_browser(user_agent),
                    'os': self._detect_os(user_agent),
                }
            )
            
            # Update location if available and this is a new session
            if created and self.geo and ip_address and ip_address != '127.0.0.1':
                try:
                    location = self.geo.city(ip_address)
                    user_session.country = location.country.name
                    user_session.city = location.city.name
                    user_session.save(update_fields=['country', 'city'])
                except Exception:
                    pass  # Location detection failed
            
            # Update last activity for existing sessions
            if not created:
                user_session.last_activity = timezone.now()
                user_session.save(update_fields=['last_activity'])
            
            # Store session in request for later use
            request.user_session = user_session
            
        except Exception as e:
            logger.error(f"Error handling user session: {e}")
    
    def _track_user_activity(self, request):
        """Track user activity for analytics"""
        if not request.session.get('session_started'):
            request.session['session_started'] = timezone.now().isoformat()
            request.session['page_views'] = 0
            
            # Create login activity
            if hasattr(request, 'user_session'):
                try:
                    UserActivity.objects.create(
                        user=request.user,
                        session=request.user_session,
                        activity_type='login',
                        description='User logged in',
                        ip_address=self._get_client_ip(request)
                    )
                except Exception as e:
                    logger.error(f"Error creating login activity: {e}")
        
        # Increment page views (exclude AJAX and static requests)
        if not request.headers.get('X-Requested-With') == 'XMLHttpRequest' and \
           not request.path.startswith('/static/') and \
           not request.path.startswith('/media/') and \
           not request.path.startswith('/__debug__/'):
            request.session['page_views'] = request.session.get('page_views', 0) + 1
            
            # Track important page views
            self._track_page_view(request)
    
    def _track_page_view(self, request):
        """Track specific page views with proper error handling"""
        trackable_paths = {
            '/accounts/feed/': 'Feed viewed',
            '/business/dashboard/': 'Business dashboard viewed',
            '/accounts/profile/': 'Profile viewed',
            '/business/directory/': 'Business directory viewed',
        }
        
        for path, description in trackable_paths.items():
            if request.path.startswith(path) and hasattr(request, 'user_session'):
                try:
                    # Avoid duplicate page views within 5 minutes
                    cache_key = f"page_view_{request.user.id}_{path}"
                    if not cache.get(cache_key):
                        UserActivity.objects.create(
                            user=request.user,
                            session=request.user_session,
                            activity_type='page_view',
                            description=description,
                            metadata={
                                'path': request.path,
                                'method': request.method,
                                'referrer': request.META.get('HTTP_REFERER', ''),
                            },
                            ip_address=self._get_client_ip(request)
                        )
                        cache.set(cache_key, True, timeout=300)  # 5 minutes
                except Exception as e:
                    # Cache failed - try direct database
                    logger.info(f"Cache unavailable for page tracking, using database: {e}")
                    try:
                        UserActivity.objects.create(
                            user=request.user,
                            session=request.user_session,
                            activity_type='page_view',
                            description=description,
                            metadata={
                                'path': request.path,
                                'method': request.method,
                                'referrer': request.META.get('HTTP_REFERER', ''),
                            },
                            ip_address=self._get_client_ip(request)
                        )
                    except Exception as db_error:
                        logger.warning(f"Failed to track page view: {db_error}")
                        # Don't break the request - continue without tracking
                        pass
                break
    
    def _update_online_status(self, request):
        """Update user's online status with proper error handling"""
        try:
            # Try to use cache (Redis) first for performance
            cache_key = f"user_online_{request.user.id}"
            user_data = {
                'user_id': request.user.id,
                'username': request.user.username,
                'full_name': request.user.get_full_name(),
                'last_seen': timezone.now().isoformat(),
                'user_type': request.user.user_type,
            }
            cache.set(cache_key, user_data, timeout=300)  # 5 minutes
            
            # Update database less frequently (every 2 minutes)
            last_update_key = f"user_last_update_{request.user.id}"
            if not cache.get(last_update_key):
                request.user.update_online_status(True)
                cache.set(last_update_key, True, timeout=120)  # 2 minutes
        except Exception as e:
            # Redis connection failed - fallback to database only
            logger.info(f"Cache unavailable for online status, using database fallback: {e}")
            try:
                request.user.update_online_status(is_online=True)
            except Exception as db_error:
                logger.error(f"Failed to update online status: {db_error}")
                # Don't break the request - just continue without updating status
                pass
    
    def _get_client_ip(self, request):
        """Get the real IP address of the client"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0].strip()
        else:
            ip = request.META.get('REMOTE_ADDR', '127.0.0.1')
        return ip
    
    def _detect_device_type(self, user_agent):
        """Detect device type from user agent"""
        user_agent = user_agent.lower()
        if any(mobile in user_agent for mobile in ['mobile', 'android', 'iphone', 'ipad']):
            if 'ipad' in user_agent or 'tablet' in user_agent:
                return 'tablet'
            return 'mobile'
        return 'desktop'
    
    def _detect_browser(self, user_agent):
        """Detect browser from user agent"""
        user_agent = user_agent.lower()
        browsers = {
            'chrome': 'Chrome',
            'firefox': 'Firefox',
            'safari': 'Safari',
            'edge': 'Edge',
            'opera': 'Opera',
            'ie': 'Internet Explorer'
        }
        
        for key, name in browsers.items():
            if key in user_agent:
                return name
        return 'Unknown'
    
    def _detect_os(self, user_agent):
        """Detect operating system from user agent"""
        user_agent = user_agent.lower()
        if 'windows' in user_agent:
            return 'Windows'
        elif 'mac' in user_agent:
            return 'macOS'
        elif 'linux' in user_agent:
            return 'Linux'
        elif 'android' in user_agent:
            return 'Android'
        elif 'ios' in user_agent or 'iphone' in user_agent or 'ipad' in user_agent:
            return 'iOS'
        return 'Unknown'


class UserActivityMiddleware:
    """
    Legacy middleware maintained for backward compatibility
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        """
        Update the user's last activity timestamp if they are authenticated
        """
        if request.user.is_authenticated:
            # Update last_login field to track activity
            User.objects.filter(pk=request.user.pk).update(last_login=timezone.now())

        response = self.get_response(request)
        return response


# Utility functions for getting analytics data
def get_online_users():
    """
    Get list of currently online users from cache
    """
    online_users = []
    try:
        # In a real production environment, you'd use Redis SCAN
        # This is a simplified version for development
        for key in cache._cache.keys():
            if key.startswith('user_online_'):
                user_data = cache.get(key)
                if user_data:
                    online_users.append(user_data)
    except Exception as e:
        logger.error(f"Error getting online users: {e}")
    
    return online_users


def get_user_analytics(user, days=30):
    """
    Get comprehensive user analytics for the specified number of days
    """
    from datetime import timedelta
    
    end_date = timezone.now()
    start_date = end_date - timedelta(days=days)
    
    try:
        activities = UserActivity.objects.filter(
            user=user,
            created_at__range=[start_date, end_date]
        )
        
        sessions = UserSession.objects.filter(
            user=user,
            login_time__range=[start_date, end_date]
        )
        
        analytics = {
            'total_activities': activities.count(),
            'total_sessions': sessions.count(),
            'activities_by_type': {},
            'sessions_by_device': {},
            'sessions_by_browser': {},
            'daily_activity': {},
            'average_session_duration': 0,
        }
        
        # Activity breakdown
        for activity in activities:
            activity_type = activity.get_activity_type_display()
            analytics['activities_by_type'][activity_type] = \
                analytics['activities_by_type'].get(activity_type, 0) + 1
        
        # Session breakdown by device
        for session in sessions:
            device = session.device_type or 'Unknown'
            browser = session.browser or 'Unknown'
            analytics['sessions_by_device'][device] = \
                analytics['sessions_by_device'].get(device, 0) + 1
            analytics['sessions_by_browser'][browser] = \
                analytics['sessions_by_browser'].get(browser, 0) + 1
        
        # Calculate average session duration
        active_sessions = sessions.filter(logout_time__isnull=False)
        if active_sessions.exists():
            total_duration = sum([
                (session.logout_time - session.login_time).total_seconds()
                for session in active_sessions
            ])
            analytics['average_session_duration'] = \
                total_duration / active_sessions.count() / 60  # in minutes
        
        return analytics
        
    except Exception as e:
        logger.error(f"Error getting user analytics: {e}")
        return {
            'total_activities': 0,
            'total_sessions': 0,
            'activities_by_type': {},
            'sessions_by_device': {},
            'sessions_by_browser': {},
            'daily_activity': {},
            'average_session_duration': 0,
        }


class UserTypeRedirectMiddleware:
    """Redirect users to appropriate dashboards based on their type"""
    
    def __init__(self, get_response):
        self.get_response = get_response
        self.protected_paths = {
            'business_dashboard': 'business',
            'dashboard': ['regular', 'business'],  # Both can access user dashboard
            'admin': 'admin'
        }

    def __call__(self, request):
        if request.user.is_authenticated:
            path = request.path
            
            # Check if user is accessing business dashboard
            if path.startswith('/business-dashboard/'):
                if request.user.user_type != 'business':
                    messages.warning(request, 'You need a business account to access the business dashboard.')
                    return redirect('dashboard:dashboard')
            
            # Check if user is accessing admin areas
            elif path.startswith('/admin/') and not request.user.is_staff:
                messages.warning(request, 'You do not have permission to access the admin area.')
                return redirect('dashboard:dashboard')
        
        response = self.get_response(request)
        return response


class SessionManagementMiddleware:
    """Backward compatibility stub. Handles legacy session constraints if needed."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Placeholder for legacy logic (e.g., single-session enforcement)
        return self.get_response(request)
