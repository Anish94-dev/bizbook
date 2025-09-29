"""
URL configuration for bizbook_platform project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse
from accounts.views import home

def api_home(request):
    return JsonResponse({
        'message': 'Welcome to BIZBOOK API',
        'version': '1.0',
        'status': 'active',
        'endpoints': {
            'admin': '/admin/',
            'api': '/api/v1/',
            'accounts': '/api/v1/accounts/',
            'content': '/api/v1/content/',
            'business': '/api/v1/business/',
            'advertisements': '/api/v1/advertisements/',
            'interactions': '/api/v1/interactions/',
        }
    })

urlpatterns = [
    # Main Routes
    path('', home, name='home'),
    path('accounts/', include(('accounts.urls', 'accounts'), namespace='accounts')),
    path('business/', include('business.urls')),
    path('content/', include('content.urls')),
    path('ads/', include('advertisements.urls')),
    path('messages/', include('interactions.urls')),
    
    # Dashboard Routes
    path('accounts/dashboard/', include('accounts.dashboard_urls')),
    path('business/dashboard/', include('business.dashboard_urls', namespace='business_dashboard')),
    
    # Alternative Dashboard Routes (for user convenience)
    path('dashboard/business/', include('business.dashboard_urls', namespace='alt_business_dashboard')),
    path('dashboard/', include('accounts.dashboard_urls', namespace='alt_dashboard')),
    
    # API Routes for Dashboard
    path('api/business/', include('business.api_urls', namespace='business_api')),
    
    # Interactions API
    path('api/interactions/', include('interactions.api_urls', namespace='interactions_api')),
    
    # Facebook-Style Interactions API
    path('', include('interactions.facebook_urls', namespace='facebook_interactions')),
    
    # Chat and Interactions
    path('interactions/', include('interactions.urls', namespace='interactions')),
    path('messages/', include('interactions.urls', namespace='messages')),  # Alternative route
    
    # Admin and API Routes
    path('admin/', admin.site.urls),
    path('api/', api_home, name='api_home'),
    path('tinymce/', include('tinymce.urls')),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    
    # Debug toolbar
    import debug_toolbar
    urlpatterns = [
        path('__debug__/', include(debug_toolbar.urls)),
    ] + urlpatterns
