from django.urls import path
from . import dashboard_views, enhanced_views

app_name = 'business_dashboard'

# Business Dashboard URL patterns
urlpatterns = [
    # Main Business Dashboard - Enhanced Version
    path('', enhanced_views.BusinessDashboardView.as_view(), name='dashboard'),
    
    # Business Creation - Enhanced
    path('create-business/', enhanced_views.CreateBusinessView.as_view(), name='create_business'),
    
    # Content Management - Enhanced
    path('content/', enhanced_views.BusinessContentView.as_view(), name='content'),
    path('create-post/', enhanced_views.CreateBusinessPostView.as_view(), name='create_post'),
    path('create-reel/', enhanced_views.CreateBusinessReelView.as_view(), name='create_reel'),
    
    # Analytics - Enhanced
    path('analytics/', enhanced_views.BusinessAnalyticsView.as_view(), name='analytics'),
    
    # Profile Management - Enhanced
    path('profile/', enhanced_views.BusinessProfileView.as_view(), name='profile'),
    
    # Legacy Views (maintain compatibility)
    path('legacy/profile/', dashboard_views.BusinessProfileView.as_view(), name='legacy_profile'),
    path('legacy/profile/edit/', dashboard_views.BusinessProfileEditView.as_view(), name='profile_edit'),
    path('gallery/', dashboard_views.BusinessGalleryView.as_view(), name='gallery'),
    path('services/', dashboard_views.BusinessServicesView.as_view(), name='services'),
    
    # Legacy Analytics & Reports
    path('legacy/analytics/customers/', dashboard_views.CustomerAnalyticsView.as_view(), name='customer_analytics'),
    path('legacy/analytics/content/', dashboard_views.ContentAnalyticsView.as_view(), name='content_analytics'),
    
    # Advertisement Management
    path('ads/', dashboard_views.AdCampaignListView.as_view(), name='ads'),
    path('ads/create/', dashboard_views.AdCampaignCreateView.as_view(), name='ads_create'),
    path('ads/<int:campaign_id>/', dashboard_views.AdCampaignDetailView.as_view(), name='ads_detail'),
    path('ads/<int:campaign_id>/edit/', dashboard_views.AdCampaignEditView.as_view(), name='ads_edit'),
    path('ads/<int:campaign_id>/analytics/', dashboard_views.AdAnalyticsView.as_view(), name='ads_analytics'),
    
    # Content Management
    path('content/', dashboard_views.BusinessContentView.as_view(), name='content'),
    path('content/posts/', dashboard_views.BusinessPostsView.as_view(), name='posts'),
    path('content/reels/', dashboard_views.BusinessReelsView.as_view(), name='reels'),
    path('content/create/', dashboard_views.ContentCreateView.as_view(), name='content_create'),
    
    # Customer Management
    path('customers/', dashboard_views.CustomerManagementView.as_view(), name='customers'),
    path('customers/followers/', dashboard_views.FollowersManagementView.as_view(), name='followers'),
    path('customers/reviews/', dashboard_views.ReviewsManagementView.as_view(), name='reviews'),
    path('customers/messages/', dashboard_views.CustomerMessagesView.as_view(), name='messages'),
    
    # Billing & Payments
    path('billing/', dashboard_views.BillingDashboardView.as_view(), name='billing'),
    path('billing/invoices/', dashboard_views.InvoicesView.as_view(), name='invoices'),
    path('billing/payment-methods/', dashboard_views.PaymentMethodsView.as_view(), name='payment_methods'),
    
    # Settings
    path('settings/', dashboard_views.BusinessSettingsView.as_view(), name='settings'),
    path('settings/team/', dashboard_views.TeamManagementView.as_view(), name='team'),
    
    # Multi-Business Management (for users with multiple businesses)
    path('switch/<int:business_id>/', dashboard_views.SwitchBusinessView.as_view(), name='switch_business'),
    path('list/', dashboard_views.BusinessListView.as_view(), name='list'),
]
