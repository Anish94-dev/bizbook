from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView, ListView, UpdateView, CreateView
from django.contrib import messages
from django.db.models import Count, Q
from django.urls import reverse_lazy
from django.http import JsonResponse
from django.core.paginator import Paginator
from datetime import datetime, timedelta
import logging

from .models import User, UserProfile, UserSettings
from .permissions import UserDashboardMixin
from content.models import Post, Reel
from business.models import Business
from interactions.models import Follow, Like

logger = logging.getLogger(__name__)


class UserDashboardView(UserDashboardMixin, TemplateView):
    """Main User Dashboard"""
    template_name = 'dashboards/user/dashboard.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Get user statistics
        user = self.request.user
        context.update({
            'posts_count': Post.objects.filter(author=user, is_active=True).count(),
            'followers_count': Follow.objects.filter(following=user).count(),
            'following_count': Follow.objects.filter(follower=user).count(),
            'likes_received': Like.objects.filter(post__author=user).count() + Like.objects.filter(reel__author=user).count(),
            'recent_posts': Post.objects.filter(author=user, is_active=True).order_by('-created_at')[:5],
            'recent_activity': self.get_recent_activity(),
            'engagement_stats': self.get_engagement_stats(),
            'businesses': Business.objects.filter(owner=user, is_active=True),
        })
        return context
    
    def get_recent_activity(self):
        """Get user's recent activity (notifications disabled)"""
        return []
    
    def get_engagement_stats(self):
        """Get user engagement statistics"""
        user = self.request.user
        last_30_days = datetime.now() - timedelta(days=30)
        
        posts_last_30 = Post.objects.filter(
            author=user, 
            created_at__gte=last_30_days,
            is_active=True
        ).count()
        
        likes_last_30 = Like.objects.filter(
            user=user,
            created_at__gte=last_30_days
        ).count()
        
        return {
            'posts_last_30': posts_last_30,
            'likes_last_30': likes_last_30,
        }


class ProfileEditView(UserDashboardMixin, UpdateView):
    """User Profile Edit"""
    model = User
    template_name = 'dashboards/user/profile_edit.html'
    fields = [
        'profile_picture', 'first_name', 'last_name', 'bio', 'phone_number', 
        'date_of_birth', 'location', 'website',
        'facebook', 'twitter', 'instagram', 'linkedin'
    ]
    success_url = reverse_lazy('dashboard:dashboard')
    
    def get_object(self):
        return self.request.user
    
    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        # Add custom widget for date field to show calendar
        if 'date_of_birth' in form.fields:
            form.fields['date_of_birth'].widget.attrs.update({
                'type': 'date',
                'class': 'form-control',
                'placeholder': 'Select your birth date'
            })
        # Add custom widget for profile picture
        if 'profile_picture' in form.fields:
            form.fields['profile_picture'].widget.attrs.update({
                'class': 'hidden',
                'accept': 'image/*',
                'id': 'profile-picture-input'
            })
        return form
    
    def form_valid(self, form):
        """Handle valid form submissions"""
        # Debug logging
        logger.info(f"ProfileEditView.form_valid called")
        logger.info(f"Is AJAX request: {self.request.headers.get('X-Requested-With') == 'XMLHttpRequest'}")
        logger.info(f"Form cleaned data: {form.cleaned_data}")
        logger.info(f"POST data: {dict(self.request.POST)}")
        logger.info(f"FILES data: {dict(self.request.FILES)}")
        
        # Check if this is a cover photo only upload
        is_cover_photo_only = self.request.POST.get('cover_photo_only') == 'true'
        logger.info(f"Cover photo only upload: {is_cover_photo_only}")
        
        # Handle AJAX requests
        if self.request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            try:
                if is_cover_photo_only and 'cover_photo' in self.request.FILES:
                    # Handle cover photo only upload
                    user = self.get_object()
                    user.cover_photo = self.request.FILES['cover_photo']
                    user.save()
                    logger.info(f"Cover photo updated for user: {user.username}")
                    
                    response_data = {
                        'success': True,
                        'message': 'Cover photo updated successfully!',
                        'cover_photo_url': user.cover_photo.url if user.cover_photo else None
                    }
                else:
                    # Handle regular profile update
                    form.save()
                    user = self.get_object()
                    logger.info(f"Profile saved successfully for user: {user.username}")
                    
                    response_data = {
                        'success': True,
                        'message': 'Profile updated successfully!',
                        'user': {
                            'first_name': user.first_name,
                            'last_name': user.last_name,
                            'profile_picture': user.profile_picture.url if user.profile_picture else None,
                            'bio': user.bio,
                            'location': user.location,
                        }
                    }
                logger.info(f"Returning JSON response: {response_data}")
                return JsonResponse(response_data)
            except Exception as e:
                logger.error(f"Error saving profile: {str(e)}")
                return JsonResponse({
                    'success': False,
                    'message': f'Error saving profile: {str(e)}',
                    'errors': {'__all__': [str(e)]}
                })
        
        # Handle regular form submission
        messages.success(self.request, 'Profile updated successfully!')
        return super().form_valid(form)
    
    def form_invalid(self, form):
        """Handle invalid form submissions"""
        logger.warning(f"ProfileEditView.form_invalid called")
        logger.warning(f"Form errors: {form.errors}")
        
        # Handle AJAX requests
        if self.request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            errors = {}
            for field, field_errors in form.errors.items():
                errors[field] = field_errors
            response_data = {
                'success': False,
                'errors': errors,
                'message': 'Please correct the errors below.'
            }
            logger.warning(f"Returning error JSON response: {response_data}")
            return JsonResponse(response_data)
        
        # Handle regular form submission
        return super().form_invalid(form)


class CoverPhotoUploadView(LoginRequiredMixin, TemplateView):
    """Handle cover photo uploads via AJAX"""
    
    def post(self, request, *args, **kwargs):
        try:
            logger.info(f"Cover photo upload attempt by user: {request.user.username}")
            logger.info(f"Files in request: {list(request.FILES.keys())}")
            
            if 'cover_photo' not in request.FILES:
                logger.warning("No cover_photo file in request")
                return JsonResponse({
                    'success': False,
                    'message': 'No file uploaded'
                })
            
            cover_photo = request.FILES['cover_photo']
            logger.info(f"Cover photo file: {cover_photo.name}, size: {cover_photo.size}, type: {cover_photo.content_type}")
            
            # Validate file size (5MB limit)
            if cover_photo.size > 5 * 1024 * 1024:
                logger.warning(f"File too large: {cover_photo.size} bytes")
                return JsonResponse({
                    'success': False,
                    'message': 'File size must be less than 5MB'
                })
            
            # Validate file type
            allowed_types = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp']
            if cover_photo.content_type not in allowed_types:
                logger.warning(f"Invalid file type: {cover_photo.content_type}")
                return JsonResponse({
                    'success': False,
                    'message': 'Only JPEG, PNG, and WebP files are allowed'
                })
            
            # Update user's cover photo
            user = request.user
            old_cover = user.cover_photo.name if user.cover_photo else 'None'
            user.cover_photo = cover_photo
            user.save()
            new_cover = user.cover_photo.name if user.cover_photo else 'None'
            
            logger.info(f"Cover photo updated for user {user.username}: {old_cover} -> {new_cover}")
            
            return JsonResponse({
                'success': True,
                'message': 'Cover photo updated successfully',
                'cover_photo_url': user.cover_photo.url if user.cover_photo else None
            })
            
        except Exception as e:
            logger.error(f"Error uploading cover photo: {str(e)}")
            return JsonResponse({
                'success': False,
                'message': 'An error occurred while uploading the cover photo'
            })


class UserContentView(UserDashboardMixin, ListView):
    """User's Content Management"""
    template_name = 'dashboards/user/content.html'
    context_object_name = 'posts'
    paginate_by = 12
    
    def get_queryset(self):
        return Post.objects.filter(
            author=self.request.user
        ).order_by('-created_at')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context.update({
            'reels_count': Reel.objects.filter(author=user, is_active=True).count(),
            'drafts_count': Post.objects.filter(author=user, is_active=False).count(),
            'total_views': sum(Post.objects.filter(author=user).values_list('views_count', flat=True)),
            'total_likes': sum(Post.objects.filter(author=user).values_list('likes_count', flat=True)),
        })
        return context


class UserPostsView(UserDashboardMixin, ListView):
    """User's Posts Management"""
    template_name = 'dashboards/user/posts.html'
    context_object_name = 'posts'
    paginate_by = 10
    
    def get_queryset(self):
        return Post.objects.filter(
            author=self.request.user
        ).order_by('-created_at')


class UserReelsView(UserDashboardMixin, ListView):
    """User's Reels Management"""
    template_name = 'dashboards/user/reels.html'
    context_object_name = 'reels'
    paginate_by = 12
    
    def get_queryset(self):
        return Reel.objects.filter(
            author=self.request.user
        ).order_by('-created_at')


class SavedContentView(UserDashboardMixin, ListView):
    """User's Saved Content"""
    template_name = 'dashboards/user/saved_content.html'
    context_object_name = 'saved_posts'
    paginate_by = 12
    
    def get_queryset(self):
        # This would need a SavedContent model
        # For now, return empty queryset
        return Post.objects.none()


class UserActivityView(UserDashboardMixin, TemplateView):
    """User Activity & History"""
    template_name = 'dashboards/user/activity.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        
        # Recent likes
        recent_likes = Like.objects.filter(user=user).order_by('-created_at')[:20]
        
        # Recent follows
        recent_follows = Follow.objects.filter(follower=user).order_by('-created_at')[:20]
        
        context.update({
            'recent_likes': recent_likes,
            'recent_follows': recent_follows,
            'login_history': [],  # Would implement with a LoginHistory model
        })
        return context


class UserAnalyticsView(UserDashboardMixin, TemplateView):
    """User Analytics & Insights"""
    template_name = 'dashboards/user/analytics.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        
        # Monthly post stats
        monthly_stats = []
        for i in range(6):
            start_date = datetime.now() - timedelta(days=(i+1)*30)
            end_date = datetime.now() - timedelta(days=i*30)
            
            posts_count = Post.objects.filter(
                author=user,
                created_at__range=[start_date, end_date],
                is_active=True
            ).count()
            
            monthly_stats.append({
                'month': start_date.strftime('%B'),
                'posts': posts_count
            })
        
        context.update({
            'monthly_stats': monthly_stats[::-1],  # Reverse for chronological order
            'top_posts': Post.objects.filter(author=user, is_active=True).order_by('-likes_count')[:10],
            'engagement_rate': self.calculate_engagement_rate(),
        })
        return context
    
    def calculate_engagement_rate(self):
        """Calculate user's average engagement rate"""
        user = self.request.user
        posts = Post.objects.filter(author=user, is_active=True)
        
        if not posts.exists():
            return 0
        
        total_engagement = sum((post.likes_count + post.comments_count) for post in posts)
        total_views = sum(post.views_count for post in posts)
        
        if total_views == 0:
            return 0
        
        return round((total_engagement / total_views) * 100, 2)


class UserSettingsView(UserDashboardMixin, UpdateView):
    """User Settings & Preferences"""
    model = UserSettings
    template_name = 'dashboards/user/settings.html'
    fields = [
        'theme', 'language', 'feed_algorithm', 
        'show_sensitive_content', 'auto_play_videos', 'data_saver_mode'
    ]
    success_url = reverse_lazy('dashboard:dashboard')
    
    def get_object(self):
        settings, created = UserSettings.objects.get_or_create(user=self.request.user)
        return settings
    
    def form_valid(self, form):
        messages.success(self.request, 'Settings updated successfully!')
        return super().form_valid(form)


class PrivacySettingsView(UserDashboardMixin, UpdateView):
    """Privacy Settings"""
    model = User
    template_name = 'dashboards/user/privacy_settings.html'
    fields = ['is_profile_public', 'allow_messages']
    success_url = reverse_lazy('dashboard:settings')
    
    def get_object(self):
        return self.request.user


class NotificationSettingsView(UserDashboardMixin, TemplateView):
    """Notification Settings"""
    template_name = 'dashboards/user/notification_settings.html'


class FollowersView(UserDashboardMixin, ListView):
    """User's Followers"""
    template_name = 'dashboards/user/followers.html'
    context_object_name = 'followers'
    paginate_by = 20
    
    def get_queryset(self):
        return Follow.objects.filter(
            following=self.request.user
        ).select_related('follower').order_by('-created_at')


class FollowingView(UserDashboardMixin, ListView):
    """Users being followed"""
    template_name = 'dashboards/user/following.html'
    context_object_name = 'following'
    paginate_by = 20
    
    def get_queryset(self):
        return Follow.objects.filter(
            follower=self.request.user
        ).select_related('following').order_by('-created_at')


class QuickBusinessCreateView(UserDashboardMixin, TemplateView):
    """Quick Business Creation for Users"""
    template_name = 'dashboards/user/create_business.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from business.models import BusinessCategory
        context['categories'] = BusinessCategory.objects.filter(is_active=True).order_by('name')
        return context
    
    def post(self, request, *args, **kwargs):
        # Handle business creation
        name = request.POST.get('name')
        category_id = request.POST.get('category')
        description = request.POST.get('description')
        
        if not all([name, category_id, description]):
            messages.error(request, 'Please fill in all required fields')
            return self.get(request, *args, **kwargs)
        
        # Create business
        business = Business.objects.create(
            name=name,
            category_id=category_id,
            description=description,
            owner=request.user
        )
        
        # Update user type to business
        request.user.user_type = 'business'
        request.user.save()
        
        messages.success(request, f'Business "{name}" created successfully!')
        return redirect('dashboard:dashboard')  # Will redirect to business dashboard when implemented


class ProfilePictureUpdateView(UserDashboardMixin, TemplateView):
    """Profile Picture Update"""
    template_name = 'dashboards/user/profile_picture.html'
    
    def post(self, request, *args, **kwargs):
        if 'profile_picture' in request.FILES:
            request.user.profile_picture = request.FILES['profile_picture']
            request.user.save()
            messages.success(request, 'Profile picture updated successfully!')
        else:
            messages.error(request, 'Please select an image file')
        
        return redirect('dashboard:dashboard')
