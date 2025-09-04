from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.contrib import messages
from functools import wraps


def business_owner_required(view_func):
    """
    Decorator to require business owner access.
    User must be logged in and have business owner privileges.
    """
    @wraps(view_func)
    @login_required
    def wrapped_view(request, *args, **kwargs):
        if not request.user.user_type == 'business':
            messages.error(request, 'Access denied. Business owner privileges required.')
            return redirect('dashboard:dashboard')
        return view_func(request, *args, **kwargs)
    return wrapped_view


def admin_required(view_func):
    """
    Decorator to require super admin access.
    """
    @wraps(view_func)
    @login_required
    def wrapped_view(request, *args, **kwargs):
        if not request.user.is_superuser:
            messages.error(request, 'Access denied. Administrator privileges required.')
            return redirect('dashboard:dashboard')
        return view_func(request, *args, **kwargs)
    return wrapped_view


def user_dashboard_required(view_func):
    """
    Decorator to require authenticated user access to dashboard.
    """
    @wraps(view_func)
    @login_required
    def wrapped_view(request, *args, **kwargs):
        # All authenticated users can access user dashboard
        return view_func(request, *args, **kwargs)
    return wrapped_view


class BusinessOwnerRequiredMixin(LoginRequiredMixin):
    """
    Mixin to require business owner access for class-based views.
    """
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        
        if request.user.user_type != 'business':
            messages.error(request, 'Access denied. Business owner privileges required.')
            return redirect('dashboard:dashboard')
        
        return super().dispatch(request, *args, **kwargs)


class AdminRequiredMixin(LoginRequiredMixin):
    """
    Mixin to require super admin access for class-based views.
    """
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        
        if not request.user.is_superuser:
            messages.error(request, 'Access denied. Administrator privileges required.')
            return redirect('dashboard:dashboard')
        
        return super().dispatch(request, *args, **kwargs)


class UserDashboardMixin(LoginRequiredMixin):
    """
    Mixin for user dashboard access.
    """
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        
        return super().dispatch(request, *args, **kwargs)


def get_dashboard_redirect(user):
    """
    Get appropriate dashboard redirect based on user type.
    """
    if user.is_superuser:
        return 'admin:index'
    elif user.user_type == 'business':
        return 'business:dashboard'
    else:
        return 'accounts:dashboard'


def has_business_permission(user, business):
    """
    Check if user has permission to manage a specific business.
    """
    if user.is_superuser:
        return True
    if user.user_type == 'business' and business.owner == user:
        return True
    return False


def has_content_permission(user, content):
    """
    Check if user has permission to manage specific content.
    """
    if user.is_superuser:
        return True
    if content.author == user:
        return True
    return False
