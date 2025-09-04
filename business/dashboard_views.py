from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView, ListView, UpdateView, CreateView, DetailView
from django.contrib import messages
from django.db.models import Count, Sum, Avg, Q
from django.urls import reverse_lazy
from django.http import JsonResponse
from django.core.paginator import Paginator
from datetime import datetime, timedelta
from django.utils import timezone

from .models import Business, BusinessCategory, BusinessReview, BusinessFollower, Service
from accounts.models import User
from accounts.permissions import BusinessOwnerRequiredMixin
from content.models import Post, Reel
from advertisements.models import AdCampaign, Advertisement
from interactions.models import Like


class BusinessDashboardView(BusinessOwnerRequiredMixin, TemplateView):
    """Main Business Dashboard"""
    template_name = 'dashboards/business/dashboard.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Get user's businesses
        user_businesses = Business.objects.filter(owner=self.request.user, is_active=True)
        
        # Get selected business or first business
        business_id = self.request.GET.get('business')
        if business_id:
            current_business = get_object_or_404(Business, id=business_id, owner=self.request.user)
        else:
            current_business = user_businesses.first()
        
        if current_business:
            # Business statistics
            followers_count = BusinessFollower.objects.filter(business=current_business).count()
            reviews_count = BusinessReview.objects.filter(business=current_business).count()
            posts_count = Post.objects.filter(business=current_business, is_active=True).count()
            
            # Recent activity
            recent_followers = BusinessFollower.objects.filter(
                business=current_business
            ).select_related('user').order_by('-created_at')[:5]
            
            recent_reviews = BusinessReview.objects.filter(
                business=current_business
            ).select_related('reviewer').order_by('-created_at')[:5]
            
            # Revenue from ads (if implemented)
            ad_campaigns = AdCampaign.objects.filter(business=current_business)
            total_ad_spend = ad_campaigns.aggregate(total=Sum('budget'))['total'] or 0
            
            context.update({
                'current_business': current_business,
                'user_businesses': user_businesses,
                'followers_count': followers_count,
                'reviews_count': reviews_count,
                'posts_count': posts_count,
                'recent_followers': recent_followers,
                'recent_reviews': recent_reviews,
                'ad_campaigns_count': ad_campaigns.count(),
                'total_ad_spend': total_ad_spend,
                'business_stats': self.get_business_stats(current_business),
            })
        else:
            context.update({
                'current_business': None,
                'user_businesses': user_businesses,
            })
        
        return context
    
    def get_business_stats(self, business):
        """Get business performance statistics"""
        last_30_days = timezone.now() - timedelta(days=30)
        
        # Followers growth
        new_followers = BusinessFollower.objects.filter(
            business=business,
            created_at__gte=last_30_days
        ).count()
        
        # Posts performance
        recent_posts = Post.objects.filter(
            business=business,
            created_at__gte=last_30_days,
            is_active=True
        )
        
        total_likes = recent_posts.aggregate(total=Sum('likes_count'))['total'] or 0
        total_views = recent_posts.aggregate(total=Sum('views_count'))['total'] or 0
        
        # Average rating
        avg_rating = BusinessReview.objects.filter(
            business=business
        ).aggregate(avg=Avg('rating'))['avg'] or 0
        
        return {
            'new_followers_30d': new_followers,
            'posts_30d': recent_posts.count(),
            'total_likes_30d': total_likes,
            'total_views_30d': total_views,
            'avg_rating': round(avg_rating, 1),
        }


class BusinessProfileView(BusinessOwnerRequiredMixin, TemplateView):
    """Business Profile Management"""
    template_name = 'dashboards/business/profile.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        business_id = self.kwargs.get('business_id') or self.request.GET.get('business')
        
        if business_id:
            business = get_object_or_404(Business, id=business_id, owner=self.request.user)
        else:
            business = Business.objects.filter(owner=self.request.user, is_active=True).first()
        
        context['business'] = business
        return context


class BusinessProfileEditView(BusinessOwnerRequiredMixin, UpdateView):
    """Business Profile Edit"""
    model = Business
    template_name = 'dashboards/business/profile_edit.html'
    fields = [
        'name', 'tagline', 'description', 'category', 'website', 'email', 'phone',
        'street_address', 'city', 'state', 'postal_code', 'country',
        'facebook_url', 'twitter_url', 'instagram_url', 'linkedin_url'
    ]
    
    def get_object(self):
        business_id = self.kwargs.get('business_id') or self.request.GET.get('business')
        if business_id:
            return get_object_or_404(Business, id=business_id, owner=self.request.user)
        else:
            return Business.objects.filter(owner=self.request.user, is_active=True).first()
    
    def get_success_url(self):
        return reverse_lazy('business_dashboard:profile') + f'?business={self.object.id}'
    
    def form_valid(self, form):
        messages.success(self.request, 'Business profile updated successfully!')
        return super().form_valid(form)


class BusinessAnalyticsView(BusinessOwnerRequiredMixin, TemplateView):
    """Business Analytics & Reports"""
    template_name = 'dashboards/business/analytics.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        business = self.get_business()
        
        if business:
            # Monthly followers growth
            monthly_followers = self.get_monthly_followers(business)
            
            # Content performance
            content_stats = self.get_content_performance(business)
            
            # Review analytics
            review_stats = self.get_review_analytics(business)
            
            context.update({
                'business': business,
                'monthly_followers': monthly_followers,
                'content_stats': content_stats,
                'review_stats': review_stats,
            })
        
        return context
    
    def get_business(self):
        business_id = self.request.GET.get('business')
        if business_id:
            return get_object_or_404(Business, id=business_id, owner=self.request.user)
        else:
            return Business.objects.filter(owner=self.request.user, is_active=True).first()
    
    def get_monthly_followers(self, business):
        """Get monthly follower growth data"""
        monthly_data = []
        for i in range(6):
            start_date = timezone.now() - timedelta(days=(i+1)*30)
            end_date = timezone.now() - timedelta(days=i*30)
            
            followers_count = BusinessFollower.objects.filter(
                business=business,
                created_at__range=[start_date, end_date]
            ).count()
            
            monthly_data.append({
                'month': start_date.strftime('%B'),
                'followers': followers_count
            })
        
        return monthly_data[::-1]  # Reverse for chronological order
    
    def get_content_performance(self, business):
        """Get content performance metrics"""
        posts = Post.objects.filter(business=business, is_active=True)
        
        return {
            'total_posts': posts.count(),
            'total_likes': posts.aggregate(total=Sum('likes_count'))['total'] or 0,
            'total_views': posts.aggregate(total=Sum('views_count'))['total'] or 0,
            'avg_engagement': self.calculate_engagement_rate(posts),
        }
    
    def get_review_analytics(self, business):
        """Get review analytics"""
        reviews = BusinessReview.objects.filter(business=business)
        
        rating_distribution = []
        for rating in range(1, 6):
            count = reviews.filter(rating=rating).count()
            rating_distribution.append({'rating': rating, 'count': count})
        
        return {
            'total_reviews': reviews.count(),
            'avg_rating': reviews.aggregate(avg=Avg('rating'))['avg'] or 0,
            'rating_distribution': rating_distribution,
        }
    
    def calculate_engagement_rate(self, posts):
        """Calculate average engagement rate"""
        if not posts.exists():
            return 0
        
        total_engagement = sum((post.likes_count + post.comments_count) for post in posts)
        total_views = sum(post.views_count for post in posts)
        
        if total_views == 0:
            return 0
        
        return round((total_engagement / total_views) * 100, 2)


class AdCampaignListView(BusinessOwnerRequiredMixin, ListView):
    """Advertisement Campaign Management"""
    template_name = 'dashboards/business/ads.html'
    context_object_name = 'campaigns'
    paginate_by = 10
    
    def get_queryset(self):
        business = self.get_business()
        if business:
            return AdCampaign.objects.filter(business=business).order_by('-created_at')
        return AdCampaign.objects.none()
    
    def get_business(self):
        business_id = self.request.GET.get('business')
        if business_id:
            return get_object_or_404(Business, id=business_id, owner=self.request.user)
        else:
            return Business.objects.filter(owner=self.request.user, is_active=True).first()
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['business'] = self.get_business()
        return context


class BusinessContentView(BusinessOwnerRequiredMixin, ListView):
    """Business Content Management"""
    template_name = 'dashboards/business/content.html'
    context_object_name = 'posts'
    paginate_by = 12
    
    def get_queryset(self):
        business = self.get_business()
        if business:
            return Post.objects.filter(business=business).order_by('-created_at')
        return Post.objects.none()
    
    def get_business(self):
        business_id = self.request.GET.get('business')
        if business_id:
            return get_object_or_404(Business, id=business_id, owner=self.request.user)
        else:
            return Business.objects.filter(owner=self.request.user, is_active=True).first()
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        business = self.get_business()
        context['business'] = business
        
        if business:
            context.update({
                'reels_count': Reel.objects.filter(business=business, is_active=True).count(),
                'drafts_count': Post.objects.filter(business=business, is_active=False).count(),
            })
        
        return context


class CustomerManagementView(BusinessOwnerRequiredMixin, TemplateView):
    """Customer Management Dashboard"""
    template_name = 'dashboards/business/customers.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        business = self.get_business()
        
        if business:
            # Get followers (customers)
            followers = BusinessFollower.objects.filter(
                business=business
            ).select_related('user').order_by('-created_at')
            
            # Paginate followers
            paginator = Paginator(followers, 20)
            page_number = self.request.GET.get('page')
            followers_page = paginator.get_page(page_number)
            
            # Get recent reviews
            recent_reviews = BusinessReview.objects.filter(
                business=business
            ).select_related('reviewer').order_by('-created_at')[:10]
            
            context.update({
                'business': business,
                'followers': followers_page,
                'recent_reviews': recent_reviews,
                'total_followers': followers.count(),
            })
        
        return context
    
    def get_business(self):
        business_id = self.request.GET.get('business')
        if business_id:
            return get_object_or_404(Business, id=business_id, owner=self.request.user)
        else:
            return Business.objects.filter(owner=self.request.user, is_active=True).first()


class BusinessSettingsView(BusinessOwnerRequiredMixin, UpdateView):
    """Business Settings"""
    model = Business
    template_name = 'dashboards/business/settings.html'
    fields = [
        'is_profile_public', 'allow_reviews', 'auto_approve_reviews',
        'hours_monday', 'hours_tuesday', 'hours_wednesday', 'hours_thursday',
        'hours_friday', 'hours_saturday', 'hours_sunday'
    ]
    
    def get_object(self):
        business_id = self.kwargs.get('business_id') or self.request.GET.get('business')
        if business_id:
            return get_object_or_404(Business, id=business_id, owner=self.request.user)
        else:
            return Business.objects.filter(owner=self.request.user, is_active=True).first()
    
    def get_success_url(self):
        return reverse_lazy('business_dashboard:settings') + f'?business={self.object.id}'
    
    def form_valid(self, form):
        messages.success(self.request, 'Business settings updated successfully!')
        return super().form_valid(form)


class SwitchBusinessView(BusinessOwnerRequiredMixin, TemplateView):
    """Switch between user's businesses"""
    
    def get(self, request, *args, **kwargs):
        business_id = kwargs.get('business_id')
        business = get_object_or_404(Business, id=business_id, owner=request.user)
        
        # Store selected business in session
        request.session['current_business_id'] = business_id
        
        messages.success(request, f'Switched to {business.name}')
        return redirect('business_dashboard:dashboard')


class BusinessListView(BusinessOwnerRequiredMixin, ListView):
    """List all user's businesses"""
    template_name = 'dashboards/business/list.html'
    context_object_name = 'businesses'
    
    def get_queryset(self):
        return Business.objects.filter(owner=self.request.user).order_by('-created_at')


# Placeholder views for features to be implemented
class BusinessGalleryView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/gallery.html'

class BusinessServicesView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/services.html'

class CustomerAnalyticsView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/customer_analytics.html'

class ContentAnalyticsView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/content_analytics.html'

class AdCampaignCreateView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/ads_create.html'

class AdCampaignDetailView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/ads_detail.html'

class AdCampaignEditView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/ads_edit.html'

class AdAnalyticsView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/ads_analytics.html'

class BusinessPostsView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/posts.html'

class BusinessReelsView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/reels.html'

class ContentCreateView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/content_create.html'

class FollowersManagementView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/followers.html'

class ReviewsManagementView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/reviews.html'

class CustomerMessagesView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/messages.html'

class BillingDashboardView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/billing.html'

class InvoicesView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/invoices.html'

class PaymentMethodsView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/payment_methods.html'

class TeamManagementView(BusinessOwnerRequiredMixin, TemplateView):
    template_name = 'dashboards/business/team.html'
