from django.urls import path
from rest_framework.routers import DefaultRouter
from . import views, enhanced_views

app_name = 'business'

# API Router for DRF views (if any)
router = DefaultRouter()

# Frontend URLs
frontend_patterns = [
    path('', views.business_directory, name='directory'),
    path('create/', views.create_business, name='create'),
    path('my-businesses/', views.my_businesses, name='my_businesses'),
    path('<int:business_id>/', views.business_detail, name='detail'),
    path('<int:business_id>/follow/', views.follow_business, name='follow'),
    path('<int:business_id>/review/', views.add_review, name='add_review'),
    
    # Public Business Pages - Enhanced
    path('profile/<slug:slug>/', enhanced_views.business_page, name='public_profile'),
    
    # API Endpoints
    path('api/follow/', enhanced_views.follow_business, name='api_follow_business'),
]

urlpatterns = router.urls + frontend_patterns
