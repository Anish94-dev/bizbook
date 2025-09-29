# Dashboard API Views - Professional Implementation
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from django.views import View
from django.utils import timezone
from django.db.models import Count, Q, Sum, Avg, F
from datetime import timedelta, datetime
import json

from business.models import Business, BusinessFollower
from content.models import Post, Comment, Reel, PostMedia
from interactions.models import Like, Share


class DashboardAPIView(View):
    """Base API view for dashboard endpoints"""
    
    @method_decorator(login_required)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)
    
    def get_user_business(self):
        """Get the current user's business"""
        return Business.objects.filter(owner=self.request.user).first()


class WeeklyStatsAPIView(DashboardAPIView):
    """API endpoint for weekly performance statistics"""
    
    def get(self, request):
        business = self.get_user_business()
        if not business:
            return JsonResponse({'error': 'No business found'}, status=404)
        
        # Get weekly data
        today = timezone.now().date()
        week_start = today - timedelta(days=6)
        
        weekly_data = {
            'labels': [],
            'posts': [],
            'likes': [],
            'comments': []
        }
        
        for i in range(7):
            date = week_start + timedelta(days=i)
            day_name = date.strftime('%a')
            
            # Posts created on this day
            posts_count = Post.objects.filter(
                business=business,
                created_at__date=date
            ).count()
            
            # Likes received on this day
            likes_count = Like.objects.filter(
                post__business=business,
                created_at__date=date
            ).count()
            
            # Comments received on this day
            comments_count = Comment.objects.filter(
                post__business=business,
                created_at__date=date
            ).count()
            
            weekly_data['labels'].append(day_name)
            weekly_data['posts'].append(posts_count)
            weekly_data['likes'].append(likes_count)
            weekly_data['comments'].append(comments_count)
        
        return JsonResponse({
            'success': True,
            'chart_data': weekly_data
        })


class RealTimeStatsAPIView(DashboardAPIView):
    """API endpoint for real-time dashboard statistics"""
    
    def get(self, request):
        business = self.get_user_business()
        if not business:
            return JsonResponse({'error': 'No business found'}, status=404)
        
        # Calculate real-time statistics
        today = timezone.now().date()
        week_ago = today - timedelta(days=7)
        
        # Basic counts
        total_posts = Post.objects.filter(business=business).count()
        total_reels = Reel.objects.filter(business=business).count()
        posts_this_week = Post.objects.filter(
            business=business,
            created_at__date__gte=week_ago
        ).count()
        
        # Engagement metrics
        total_likes = Like.objects.filter(post__business=business).count()
        total_comments = Comment.objects.filter(post__business=business).count()
        
        # Follower metrics
        followers_count = BusinessFollower.objects.filter(business=business).count()
        followers_this_week = BusinessFollower.objects.filter(
            business=business,
            created_at__date__gte=week_ago
        ).count()
        
        # Engagement rate calculation
        if total_posts > 0:
            engagement_rate = round(((total_likes + total_comments) / total_posts), 2)
        else:
            engagement_rate = 0
        
        # Growth rate calculation
        if followers_count > 0:
            week_growth_rate = round((followers_this_week / followers_count * 100), 1)
        else:
            week_growth_rate = 0
        
        stats = {
            'total_posts': total_posts,
            'total_reels': total_reels,
            'posts_this_week': posts_this_week,
            'total_likes': total_likes,
            'total_comments': total_comments,
            'followers': followers_count,
            'followers_this_week': followers_this_week,
            'engagement_rate': engagement_rate,
            'week_growth_rate': week_growth_rate,
            'avg_likes_per_post': round(total_likes / total_posts, 1) if total_posts > 0 else 0,
            'avg_comments_per_post': round(total_comments / total_posts, 1) if total_posts > 0 else 0,
        }
        
        return JsonResponse({
            'success': True,
            'stats': stats
        })


class TopPostsAPIView(DashboardAPIView):
    """API endpoint for top performing posts"""
    def get(self, request):
        business = self.get_user_business()
        if not business:
            return JsonResponse({'error': 'No business found'}, status=404)
        posts = Post.objects.filter(business=business).annotate(
            like_count=Count('likes'),
            comment_count=Count('comments')
        ).order_by('-like_count', '-comment_count')[:10]
        posts_data = [
            {
                'id': p.id,
                'content_preview': (p.content[:60] + '...') if len(p.content) > 60 else p.content,
                'likes': p.like_count,
                'comments': p.comment_count,
                'created_at': p.created_at.strftime('%Y-%m-%d'),
            }
            for p in posts
        ]
        return JsonResponse({'success': True, 'posts': posts_data})


class DetailedStatsAPIView(DashboardAPIView):
    """API endpoint for detailed statistics by type"""
    
    def get(self, request, stat_type):
        business = self.get_user_business()
        if not business:
            return JsonResponse({'error': 'No business found'}, status=404)
        
        if stat_type == 'followers':
            return self.get_follower_details(business)
        elif stat_type == 'posts':
            return self.get_post_details(business)
        elif stat_type == 'likes':
            return self.get_engagement_details(business, 'likes')
        elif stat_type == 'comments':
            return self.get_engagement_details(business, 'comments')
        else:
            return JsonResponse({'error': 'Invalid stat type'}, status=400)
    
    def get_follower_details(self, business):
        """Get detailed follower analytics"""
        today = timezone.now().date()
        month_ago = today - timedelta(days=30)
        
        # Daily follower growth for the past month
        daily_growth = []
        for i in range(30):
            date = month_ago + timedelta(days=i)
            count = BusinessFollower.objects.filter(
                business=business,
                created_at__date=date
            ).count()
            daily_growth.append({
                'date': date.strftime('%Y-%m-%d'),
                'count': count
            })
        
        # Recent followers
        recent_followers = BusinessFollower.objects.filter(
            business=business
        ).select_related('user').order_by('-created_at')[:10]
        
        followers_data = []
        for follower in recent_followers:
            followers_data.append({
                'username': follower.user.username,
                'date_followed': follower.created_at.strftime('%Y-%m-%d'),
                'profile_image': getattr(follower.user, 'profile_image', {}).get('url') if hasattr(follower.user, 'profile_image') else None
            })
        
        return JsonResponse({
            'daily_growth': daily_growth,
            'recent_followers': followers_data,
            'total_followers': business.followers.count()
        })
    
    def get_post_details(self, business):
        """Get detailed post analytics"""
        posts = Post.objects.filter(business=business).annotate(
            like_count=Count('likes'),
            comment_count=Count('comments')
        ).order_by('-created_at')[:20]
        
        posts_data = []
        for post in posts:
            posts_data.append({
                'id': post.id,
                'content_preview': post.content[:50] + '...',
                'like_count': post.like_count,
                'comment_count': post.comment_count,
                'created_at': post.created_at.strftime('%Y-%m-%d %H:%M'),
                'engagement_rate': round((post.like_count + post.comment_count) / max(business.followers.count(), 1) * 100, 2)
            })
        
        return JsonResponse({
            'posts': posts_data,
            'total_posts': Post.objects.filter(business=business).count()
        })
    
    def get_engagement_details(self, business, engagement_type):
        """Get detailed engagement analytics"""
        if engagement_type == 'likes':
            engagement_data = Like.objects.filter(
                post__business=business
            ).values('created_at__date').annotate(
                count=Count('id')
            ).order_by('-created_at__date')[:30]
        else:
            engagement_data = Comment.objects.filter(
                post__business=business
            ).values('created_at__date').annotate(
                count=Count('id')
            ).order_by('-created_at__date')[:30]
        
        return JsonResponse({
            'daily_engagement': list(engagement_data),
            'total_count': sum(item['count'] for item in engagement_data)
        })


class NotificationsAPIView(DashboardAPIView):
    """Stub notifications API - notifications disabled"""
    def get(self, request):
        return JsonResponse({'count': 0, 'notifications': []})


class TrackActionAPIView(DashboardAPIView):
    """API endpoint for tracking user actions"""
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            action = data.get('action')
            timestamp = data.get('timestamp')
            
            # Here you could save to a UserAction model or analytics service
            # For now, we'll just log it
            import logging
            logger = logging.getLogger(__name__)
            logger.info(f"User {request.user.id} performed action: {action} at {timestamp}")
            
            return JsonResponse({'status': 'success'})
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)


# Utility functions for dashboard data
def get_business_analytics_summary(business):
    """Get comprehensive analytics summary for a business"""
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)
    month_ago = today - timedelta(days=30)
    
    # Time-based metrics
    weekly_posts = Post.objects.filter(
        business=business,
        created_at__date__gte=week_ago
    ).count()
    
    monthly_posts = Post.objects.filter(
        business=business,
        created_at__date__gte=month_ago
    ).count()
    
    # Engagement metrics
    total_engagement = Like.objects.filter(
        post__business=business
    ).count() + Comment.objects.filter(
        post__business=business
    ).count()
    
    # Growth metrics
    follower_growth = BusinessFollower.objects.filter(
        business=business,
        created_at__date__gte=week_ago
    ).count()
    
    return {
        'weekly_posts': weekly_posts,
        'monthly_posts': monthly_posts,
        'total_engagement': total_engagement,
        'follower_growth': follower_growth,
        'engagement_rate': calculate_engagement_rate(business),
        'top_performing_post': get_top_performing_post(business)
    }


def calculate_engagement_rate(business):
    """Calculate overall engagement rate for a business"""
    total_posts = Post.objects.filter(business=business).count()
    if total_posts == 0:
        return 0
    
    total_likes = Like.objects.filter(post__business=business).count()
    total_comments = Comment.objects.filter(post__business=business).count()
    followers = BusinessFollower.objects.filter(business=business).count()
    
    if followers == 0:
        return 0
    
    return round(((total_likes + total_comments) / (total_posts * followers)) * 100, 2)


def get_top_performing_post(business):
    """Get the top performing post for a business"""
    return Post.objects.filter(business=business).annotate(
        engagement_score=Count('likes') + Count('comments')
    ).order_by('-engagement_score').first()


# Search API Views
def business_search_api(request):
    """API endpoint for business search autocomplete"""
    from .models import BusinessCategory, Service
    
    query = request.GET.get('q', '').strip()
    
    if len(query) < 2:
        return JsonResponse({'results': []})
    
    # Search businesses
    businesses = Business.objects.filter(
        Q(name__icontains=query) |
        Q(tagline__icontains=query) |
        Q(category__name__icontains=query),
        is_active=True
    ).select_related('category')[:8]
    
    # Search services
    services = Service.objects.filter(
        Q(name__icontains=query) |
        Q(description__icontains=query),
        is_active=True,
        business__is_active=True
    ).select_related('business')[:5]
    
    # Search categories
    categories = BusinessCategory.objects.filter(
        name__icontains=query,
        is_active=True
    )[:3]
    
    results = []
    
    # Add businesses
    for business in businesses:
        results.append({
            'type': 'business',
            'name': business.name,
            'description': business.tagline or business.category.name if business.category else '',
            'url': f'/business/{business.id}/',
            'verified': business.verification_status == 'verified',
            'followers': business.followers_count
        })
    
    # Add services
    for service in services:
        results.append({
            'type': 'service',
            'name': service.name,
            'description': f'by {service.business.name}',
            'url': f'/business/{service.business.id}/#service-{service.id}',
            'price': str(service.price) if service.price else None,
            'price_type': service.get_price_type_display()
        })
    
    # Add categories
    for category in categories:
        results.append({
            'type': 'category',
            'name': category.name,
            'description': 'Browse category',
            'url': f'/business/directory/?category={category.id}',
        })
    
    return JsonResponse({'results': results})


def business_filters_api(request):
    """API endpoint for getting filter options"""
    from .models import BusinessCategory
    
    return JsonResponse({
        'categories': [
            {'id': cat.id, 'name': cat.name} 
            for cat in BusinessCategory.objects.filter(is_active=True).order_by('name')
        ],
        'business_types': [
            {'value': value, 'label': label} 
            for value, label in Business.BUSINESS_TYPE_CHOICES
        ],
        'sort_options': [
            {'value': 'rating', 'label': 'Highest Rated'},
            {'value': 'followers', 'label': 'Most Followers'},
            {'value': 'newest', 'label': 'Newest'},
            {'value': 'name', 'label': 'Name A-Z'},
        ]
    })
