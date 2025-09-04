from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, Http404
from django.views.generic import View, ListView, CreateView, UpdateView, DeleteView
from django.utils.decorators import method_decorator
from django.db.models import Q, Count, Sum, Avg, F
from django.core.paginator import Paginator
from django.urls import reverse_lazy
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from datetime import datetime, timedelta
import json

from accounts.permissions import BusinessOwnerRequiredMixin, business_owner_required
from business.models import Business, BusinessFollower
from content.models import Post, Reel, HashTag, Comment
from interactions.models import Like
from advertisements.models import Advertisement, AdCampaign


@method_decorator(business_owner_required, name='dispatch')
class BusinessDashboardView(View):
    """Main business dashboard with enhanced features"""
    
    def get(self, request):
        # Get user's business
        business = Business.objects.filter(owner=request.user).first()
        
        if not business:
            # Show create business prompt
            return render(request, 'dashboards/business/no_business.html')
        
        # Analytics data
        today = timezone.now().date()
        week_ago = today - timedelta(days=7)
        month_ago = today - timedelta(days=30)
        
        # Content analytics
        total_posts = Post.objects.filter(business=business).count()
        total_reels = Reel.objects.filter(business=business).count()
        posts_this_week = Post.objects.filter(
            business=business,
            created_at__date__gte=week_ago
        ).count()
        
        # Engagement analytics
        business_posts = Post.objects.filter(business=business)
        business_reels = Reel.objects.filter(business=business)
        
        total_likes = Like.objects.filter(
            Q(post__in=business_posts) | Q(reel__in=business_reels)
        ).count()
        total_comments = Comment.objects.filter(
            Q(post__in=business_posts) | Q(reel__in=business_reels)
        ).count()
        
        # Follower analytics
        followers_count = BusinessFollower.objects.filter(business=business).count()
        followers_this_week = BusinessFollower.objects.filter(
            business=business,
            created_at__date__gte=week_ago
        ).count()
        
        # Recent activity
        recent_posts = Post.objects.filter(business=business).order_by('-created_at')[:5]
        recent_followers = BusinessFollower.objects.filter(
            business=business
        ).select_related('user').order_by('-created_at')[:5]
        
        # Notifications (temporarily disabled)
        unread_notifications = 0  # Placeholder until notification system reimplemented
        
        # Weekly stats for charts
        weekly_stats = self._get_weekly_stats(business)
        
        # Additional analytics
        engagement_rate = self._calculate_engagement_rate(business)
        top_performing_posts = self._get_top_performing_posts(business)
        follower_growth = self._get_follower_growth(business)
        monthly_analytics = self._get_monthly_analytics(business)
        
        context = {
            'business': business,
            'current_business': business,  # Add this for template compatibility
            'total_posts': total_posts,
            'total_reels': total_reels,
            'posts_this_week': posts_this_week,
            'total_likes': total_likes,
            'total_comments': total_comments,
            'followers_count': followers_count,
            'followers_this_week': followers_this_week,
            'recent_posts': recent_posts,
            'recent_followers': recent_followers,
            'unread_notifications': unread_notifications,
            'weekly_stats': weekly_stats,
            'engagement_rate': engagement_rate,
            'top_performing_posts': top_performing_posts,
            'follower_growth': follower_growth,
            'monthly_analytics': monthly_analytics,
        }
        
        return render(request, 'dashboards/business/dashboard.html', context)
    
    def _get_weekly_stats(self, business):
        """Get weekly performance statistics for charts"""
        week_ago = timezone.now() - timedelta(days=7)
        stats = []
        
        for i in range(7):
            date = week_ago + timedelta(days=i)
            day_posts = Post.objects.filter(
                business=business,
                created_at__date=date.date()
            ).count()
            day_likes = Like.objects.filter(
                post__business=business,
                created_at__date=date.date()
            ).count()
            
            stats.append({
                'date': date.strftime('%Y-%m-%d'),
                'day': date.strftime('%a'),
                'posts': day_posts,
                'likes': day_likes,
            })
        
        return stats
    
    def _calculate_engagement_rate(self, business):
        """Calculate overall engagement rate"""
        total_posts = Post.objects.filter(business=business).count()
        if total_posts == 0:
            return 0
        
        total_likes = Like.objects.filter(post__business=business).count()
        total_comments = Comment.objects.filter(post__business=business).count()
        
        # Simple engagement rate calculation
        engagement_rate = ((total_likes + total_comments) / total_posts) if total_posts > 0 else 0
        return round(engagement_rate, 2)
    
    def _get_top_performing_posts(self, business):
        """Get top 3 performing posts by engagement"""
        posts = Post.objects.filter(business=business).annotate(
            engagement_score=F('likes_count') + F('comments_count')
        ).order_by('-engagement_score')[:3]
        
        return posts
    
    def _get_follower_growth(self, business):
        """Calculate follower growth trends"""
        week_ago = timezone.now() - timedelta(days=7)
        month_ago = timezone.now() - timedelta(days=30)
        
        followers_this_week = BusinessFollower.objects.filter(
            business=business,
            created_at__gte=week_ago
        ).count()
        
        followers_this_month = BusinessFollower.objects.filter(
            business=business,
            created_at__gte=month_ago
        ).count()
        
        total_followers = BusinessFollower.objects.filter(business=business).count()
        
        # Calculate growth rate
        week_growth_rate = (followers_this_week / total_followers * 100) if total_followers > 0 else 0
        month_growth_rate = (followers_this_month / total_followers * 100) if total_followers > 0 else 0
        
        return {
            'week_growth': followers_this_week,
            'month_growth': followers_this_month,
            'week_growth_rate': round(week_growth_rate, 1),
            'month_growth_rate': round(month_growth_rate, 1),
            'total': total_followers
        }
    
    def _get_monthly_analytics(self, business):
        """Get monthly performance analytics"""
        month_ago = timezone.now() - timedelta(days=30)
        
        monthly_posts = Post.objects.filter(
            business=business,
            created_at__gte=month_ago
        ).count()
        
        monthly_likes = Like.objects.filter(
            post__business=business,
            created_at__gte=month_ago
        ).count()
        
        monthly_comments = Comment.objects.filter(
            post__business=business,
            created_at__gte=month_ago
        ).count()
        
        # Calculate averages
        avg_daily_posts = monthly_posts / 30 if monthly_posts > 0 else 0
        avg_engagement_per_post = (monthly_likes + monthly_comments) / monthly_posts if monthly_posts > 0 else 0
        
        return {
            'monthly_posts': monthly_posts,
            'monthly_likes': monthly_likes,
            'monthly_comments': monthly_comments,
            'avg_daily_posts': round(avg_daily_posts, 1),
            'avg_engagement_per_post': round(avg_engagement_per_post, 1)
        }


@method_decorator(business_owner_required, name='dispatch')
class CreateBusinessView(View):
    """Interactive business creation form"""
    
    def get(self, request):
        # Check if user already has a business
        if Business.objects.filter(owner=request.user).exists():
            messages.info(request, 'You already have a business profile.')
            return redirect('business_dashboard:dashboard')
        
        context = {}
        return render(request, 'dashboards/business/create_business.html', context)
    
    def post(self, request):
        data = request.POST
        files = request.FILES
        
        # Validate required fields
        required_fields = [
            'name', 'business_type', 'email', 'phone',
            'street_address', 'city', 'state', 'postal_code', 'country',
            'description'
        ]
        
        for field in required_fields:
            if not data.get(field):
                messages.error(request, f'{field.replace("_", " ").title()} is required')
                return render(request, 'dashboards/business/create_business.html', {})
        
        # Check if business name is unique
        if Business.objects.filter(name=data['name']).exists():
            messages.error(request, 'A business with this name already exists')
            return render(request, 'dashboards/business/create_business.html', {})
        
        try:
            # Create business
            from django.utils.text import slugify
            
            business = Business.objects.create(
                owner=request.user,
                name=data['name'],
                slug=slugify(data['name']),
                business_type=data['business_type'],
                email=data['email'],
                phone=data['phone'],
                street_address=data['street_address'],
                city=data['city'],
                state=data['state'],
                postal_code=data['postal_code'],
                country=data['country'],
                description=data['description'],
                tagline=data.get('tagline', ''),
                website=data.get('website', ''),
                founded_year=data.get('founded_year') or None,
                employee_count=data.get('employee_count', ''),
                # Social media
                facebook_url=data.get('facebook_url', ''),
                twitter_url=data.get('twitter_url', ''),
                instagram_url=data.get('instagram_url', ''),
                linkedin_url=data.get('linkedin_url', ''),
                youtube_url=data.get('youtube_url', ''),
                # Business hours
                hours_monday=data.get('hours_monday', '9:00 AM - 5:00 PM'),
                hours_tuesday=data.get('hours_tuesday', '9:00 AM - 5:00 PM'),
                hours_wednesday=data.get('hours_wednesday', '9:00 AM - 5:00 PM'),
                hours_thursday=data.get('hours_thursday', '9:00 AM - 5:00 PM'),
                hours_friday=data.get('hours_friday', '9:00 AM - 5:00 PM'),
                hours_saturday=data.get('hours_saturday', 'Closed'),
                hours_sunday=data.get('hours_sunday', 'Closed'),
                # Media
                logo=files.get('logo'),
                cover_image=files.get('cover_image'),
            )
            
            messages.success(request, f'Business "{business.name}" created successfully!')
            return redirect('business_dashboard:dashboard')
            
        except Exception as e:
            messages.error(request, f'Error creating business: {str(e)}')
            return render(request, 'dashboards/business/create_business.html', {})


@method_decorator(business_owner_required, name='dispatch')
class BusinessContentView(View):
    """Manage business content (posts and reels)"""
    
    def get(self, request):
        business = get_object_or_404(Business, owner=request.user)
        
        # Get content
        posts = Post.objects.filter(business=business).order_by('-created_at')
        reels = Reel.objects.filter(business=business).order_by('-created_at')
        
        # Pagination
        posts_paginator = Paginator(posts, 10)
        posts_page = posts_paginator.get_page(request.GET.get('posts_page'))
        
        reels_paginator = Paginator(reels, 10)
        reels_page = reels_paginator.get_page(request.GET.get('reels_page'))
        
        context = {
            'business': business,
            'posts': posts_page,
            'reels': reels_page,
        }
        
        return render(request, 'dashboards/business/content.html', context)


@method_decorator(business_owner_required, name='dispatch')
class CreateBusinessPostView(View):
    """Create business post"""
    
    def get(self, request):
        business = get_object_or_404(Business, owner=request.user)
        
        context = {
            'business': business,
        }
        return render(request, 'dashboards/business/create_post.html', context)
    
    def post(self, request):
        business = get_object_or_404(Business, owner=request.user)
        data = request.POST
        files = request.FILES
        
        # Validate content
        if not data.get('content'):
            messages.error(request, 'Post content is required')
            return render(request, 'dashboards/business/create_post.html', {'business': business})
        
        try:
            # Create post
            post = Post.objects.create(
                author=request.user,
                business=business,
                content=data['content'],
                post_type='text',  # Default to text, will update based on media
                is_active=True
            )
            
            # Handle media files
            has_media = False
            if files.get('image'):
                from content.models import PostMedia
                PostMedia.objects.create(
                    post=post,
                    media_type='image',
                    file=files['image']
                )
                has_media = True
                
            if files.get('video'):
                from content.models import PostMedia
                PostMedia.objects.create(
                    post=post,
                    media_type='video',
                    file=files['video']
                )
                has_media = True
            
            # Update post type based on media
            if has_media:
                if files.get('image') and files.get('video'):
                    post.post_type = 'mixed'
                elif files.get('image'):
                    post.post_type = 'image'
                elif files.get('video'):
                    post.post_type = 'video'
                post.save()
            
            # Add hashtags if any
            hashtags = self._extract_hashtags(data['content'])
            for tag_name in hashtags:
                hashtag, created = HashTag.objects.get_or_create(name=tag_name)
                post.hashtags.add(hashtag)
                if created:
                    hashtag.usage_count = 1
                else:
                    hashtag.usage_count += 1
                hashtag.save()
            
            # Update business posts count
            business.posts_count = Post.objects.filter(business=business, is_active=True).count()
            business.save()
            
            messages.success(request, 'Post created successfully!')
            return redirect('business_dashboard:content')
            
        except Exception as e:
            messages.error(request, f'Error creating post: {str(e)}')
            return render(request, 'dashboards/business/create_post.html', {'business': business})
    
    def _extract_hashtags(self, content):
        """Extract hashtags from content"""
        import re
        hashtag_pattern = re.compile(r'#(\w+)')
        return hashtag_pattern.findall(content)


@method_decorator(business_owner_required, name='dispatch')
class CreateBusinessReelView(View):
    """Create business reel"""
    
    def get(self, request):
        business = get_object_or_404(Business, owner=request.user)
        
        context = {
            'business': business,
        }
        return render(request, 'dashboards/business/create_reel.html', context)
    
    def post(self, request):
        business = get_object_or_404(Business, owner=request.user)
        data = request.POST
        files = request.FILES
        
        # Validate required fields
        if not data.get('title') or not files.get('video'):
            messages.error(request, 'Title and video are required')
            return render(request, 'dashboards/business/create_reel.html', {'business': business})
        
        try:
            # Create reel
            reel = Reel.objects.create(
                author=request.user,
                business=business,
                title=data['title'],
                description=data.get('description', ''),
                video=files['video'],
                thumbnail=files.get('thumbnail'),
                is_active=True
            )
            
            # Add hashtags if any
            content_with_hashtags = f"{data['title']} {data.get('description', '')}"
            hashtags = self._extract_hashtags(content_with_hashtags)
            for tag_name in hashtags:
                hashtag, created = HashTag.objects.get_or_create(name=tag_name)
                reel.hashtags.add(hashtag)
                if created:
                    hashtag.usage_count = 1
                else:
                    hashtag.usage_count += 1
                hashtag.save()
            
            messages.success(request, 'Reel created successfully!')
            return redirect('business_dashboard:content')
            
        except Exception as e:
            messages.error(request, f'Error creating reel: {str(e)}')
            return render(request, 'dashboards/business/create_reel.html', {'business': business})
    
    def _extract_hashtags(self, content):
        """Extract hashtags from content"""
        import re
        hashtag_pattern = re.compile(r'#(\w+)')
        return hashtag_pattern.findall(content)


@method_decorator(business_owner_required, name='dispatch')
class BusinessAnalyticsView(View):
    """Business analytics and insights"""
    
    def get(self, request):
        business = get_object_or_404(Business, owner=request.user)
        
        # Time periods
        today = timezone.now().date()
        week_ago = today - timedelta(days=7)
        month_ago = today - timedelta(days=30)
        
        # Content performance
        top_posts = Post.objects.filter(business=business).order_by('-likes_count')[:5]
        top_reels = Reel.objects.filter(business=business).order_by('-likes_count')[:5]
        
        # Engagement trends
        engagement_data = self._get_engagement_trends(business)
        follower_growth = self._get_follower_growth(business)
        
        # Demographics (if available)
        follower_demographics = self._get_follower_demographics(business)
        
        context = {
            'business': business,
            'top_posts': top_posts,
            'top_reels': top_reels,
            'engagement_data': engagement_data,
            'follower_growth': follower_growth,
            'follower_demographics': follower_demographics,
        }
        
        return render(request, 'dashboards/business/analytics.html', context)
    
    def _get_engagement_trends(self, business):
        """Get engagement trends for the last 30 days"""
        thirty_days_ago = timezone.now() - timedelta(days=30)
        trends = []
        
        for i in range(30):
            date = thirty_days_ago + timedelta(days=i)
            day_likes = Like.objects.filter(
                Q(post__business=business) | Q(reel__business=business),
                created_at__date=date.date()
            ).count()
            day_comments = Comment.objects.filter(
                Q(post__business=business) | Q(reel__business=business),
                created_at__date=date.date()
            ).count()
            
            trends.append({
                'date': date.strftime('%Y-%m-%d'),
                'likes': day_likes,
                'comments': day_comments,
                'total_engagement': day_likes + day_comments
            })
        
        return trends
    
    def _get_follower_growth(self, business):
        """Get follower growth for the last 30 days"""
        thirty_days_ago = timezone.now() - timedelta(days=30)
        growth = []
        
        for i in range(30):
            date = thirty_days_ago + timedelta(days=i)
            new_followers = BusinessFollower.objects.filter(
                business=business,
                created_at__date=date.date()
            ).count()
            
            growth.append({
                'date': date.strftime('%Y-%m-%d'),
                'new_followers': new_followers
            })
        
        return growth
    
    def _get_follower_demographics(self, business):
        """Get follower demographics"""
        # This would be enhanced with user profile data
        return {
            'total_followers': BusinessFollower.objects.filter(business=business).count(),
            'engagement_rate': 0,  # Calculate based on your metrics
        }


@method_decorator(business_owner_required, name='dispatch')
class BusinessProfileView(View):
    """Manage business profile"""
    
    def get(self, request):
        business = get_object_or_404(Business, owner=request.user)
        
        context = {
            'business': business,
        }
        return render(request, 'dashboards/business/profile.html', context)
    
    def post(self, request):
        business = get_object_or_404(Business, owner=request.user)
        data = request.POST
        files = request.FILES
        
        try:
            # Update business information
            business.name = data['name']
            business.business_type = data['business_type']
            business.email = data['email']
            business.phone = data['phone']
            business.website = data.get('website', '')
            business.description = data['description']
            business.tagline = data.get('tagline', '')
            business.founded_year = data.get('founded_year') or None
            business.employee_count = data.get('employee_count', '')
            
            # Address
            business.street_address = data['street_address']
            business.city = data['city']
            business.state = data['state']
            business.postal_code = data['postal_code']
            business.country = data['country']
            
            # Social media
            business.facebook_url = data.get('facebook_url', '')
            business.twitter_url = data.get('twitter_url', '')
            business.instagram_url = data.get('instagram_url', '')
            business.linkedin_url = data.get('linkedin_url', '')
            business.youtube_url = data.get('youtube_url', '')
            
            # Business hours
            business.hours_monday = data.get('hours_monday', '9:00 AM - 5:00 PM')
            business.hours_tuesday = data.get('hours_tuesday', '9:00 AM - 5:00 PM')
            business.hours_wednesday = data.get('hours_wednesday', '9:00 AM - 5:00 PM')
            business.hours_thursday = data.get('hours_thursday', '9:00 AM - 5:00 PM')
            business.hours_friday = data.get('hours_friday', '9:00 AM - 5:00 PM')
            business.hours_saturday = data.get('hours_saturday', 'Closed')
            business.hours_sunday = data.get('hours_sunday', 'Closed')
            
            # Update media if provided
            if files.get('logo'):
                business.logo = files['logo']
            if files.get('cover_image'):
                business.cover_image = files['cover_image']
            
            business.save()
            
            messages.success(request, 'Business profile updated successfully!')
            return redirect('business_dashboard:profile')
            
        except Exception as e:
            messages.error(request, f'Error updating business: {str(e)}')
            return render(request, 'dashboards/business/profile.html', {
                'business': business
            })


# Public Business Views
def business_page(request, slug):
    """Public business profile page"""
    business = get_object_or_404(Business, slug=slug, is_active=True)
    
    # Check if user follows this business
    is_following = False
    if request.user.is_authenticated:
        is_following = BusinessFollower.objects.filter(
            business=business,
            user=request.user
        ).exists()
    
    # Get business content
    posts = Post.objects.filter(
        business=business,
        is_active=True
    ).order_by('-created_at')[:12]
    
    reels = Reel.objects.filter(
        business=business,
        is_active=True
    ).order_by('-created_at')[:8]
    
    # Get recent reviews
    reviews = business.reviews.filter(is_active=True).select_related('reviewer').order_by('-created_at')[:5]
    
    # Business stats
    followers_count = BusinessFollower.objects.filter(business=business).count()
    total_posts = Post.objects.filter(business=business, is_active=True).count()
    total_reels = Reel.objects.filter(business=business, is_active=True).count()
    
    # Prepare business data for JavaScript
    business_data = {
        'id': business.id,
        'name': business.name,
        'tagline': business.tagline or business.description[:100] if business.description else ''
    }
    
    context = {
        'business': business,
        'is_following': is_following,
        'posts': posts,
        'reels': reels,
        'reviews': reviews,
        'followers_count': followers_count,
        'total_posts': total_posts,
        'total_reels': total_reels,
        'business_data': business_data,
    }
    
    return render(request, 'business/public_profile.html', context)


@csrf_exempt
@login_required
def follow_business(request):
    """Follow/Unfollow business via AJAX"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid method'}, status=405)
    
    try:
        data = json.loads(request.body)
        business_id = data.get('business_id')
        business = get_object_or_404(Business, id=business_id, is_active=True)
        
        follow, created = BusinessFollower.objects.get_or_create(
            business=business,
            user=request.user
        )
        
        if not created:
            follow.delete()
            following = False
        else:
            following = True
            
            # TODO: Create notification for business owner when notification system added
            # Notification.objects.create(...)
        
        # Update followers count
        business.followers_count = BusinessFollower.objects.filter(business=business).count()
        business.save()
        
        return JsonResponse({
            'following': following,
            'followers_count': business.followers_count
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
