from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.core.paginator import Paginator
from django.db.models import Q
import json

from .models import User, UserProfile, UserSettings
from .forms import UserEditForm, UserProfileEditForm
from business.models import Business, BusinessCategory
from content.models import Post, Reel, HashTag
from interactions.models import Follow, Like, Notification
from interactions.rate_limit import rate_limited
from interactions.models import SavedContent


def home(request):
    """Public landing page (no redirect for logged-in users)."""
    # Show landing content to everyone; logged-in users get a link to their feed in template
    trending_businesses = Business.objects.filter(
        is_active=True, 
        verification_status='verified'
    ).order_by('-followers_count', '-average_rating')[:8]
    
    recent_posts = Post.objects.filter(is_active=True).select_related('author').order_by('-created_at')[:6]
    trending_hashtags = HashTag.objects.order_by('-usage_count')[:10]
    
    context = {
        'trending_businesses': trending_businesses,
        'recent_posts': recent_posts,
        'trending_hashtags': trending_hashtags,
        'show_feed_link': request.user.is_authenticated,
    }
    return render(request, 'home.html', context)


def register(request):
    """User registration page"""
    if request.method == 'POST':
        # Handle registration
        data = request.POST
        
        # Log registration attempt for monitoring
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"Registration attempt: {data.get('username')}, {data.get('email')}, user_type: {data.get('user_type')}")
        
        # Validate required fields
        required_fields = ['username', 'email', 'password1', 'password2', 'first_name', 'last_name']
        for field in required_fields:
            if not data.get(field):
                messages.error(request, f'{field.replace("_", " ").title()} is required')
                return render(request, 'accounts/register.html')
        
        # Check if passwords match
        if data['password1'] != data['password2']:
            messages.error(request, 'Passwords do not match')
            return render(request, 'accounts/register.html')
        
        # Check if user already exists
        username_exists = User.objects.filter(username=data['username']).exists()
        email_exists = User.objects.filter(email=data['email']).exists()
        
        print(f"Username exists: {username_exists}, Email exists: {email_exists}")
        
        if username_exists:
            messages.error(request, 'Username already exists')
            return render(request, 'accounts/register.html')
        
        if email_exists:
            messages.error(request, 'Email already exists')
            return render(request, 'accounts/register.html')
        
        # Create user
        try:
            print(f"Creating user with type: {data.get('user_type', 'regular')}")
            user = User.objects.create_user(
                username=data['username'],
                email=data['email'],
                password=data['password1'],
                first_name=data['first_name'],
                last_name=data['last_name'],
                user_type=data.get('user_type', 'regular')
            )
            
            print(f"User created: {user.username}, type: {user.user_type}")
            
            # Create profile and settings
            UserProfile.objects.create(user=user)
            UserSettings.objects.create(user=user)
            
            print("Profile and settings created")
            
            messages.success(request, 'Account created successfully! Please log in.')
            return redirect('accounts:login')
            
        except Exception as e:
            print(f"Error creating user: {e}")
            messages.error(request, f'Error creating account: {str(e)}')
            return render(request, 'accounts/register.html')
    
    return render(request, 'accounts/register.html')


def user_login(request):
    """User login page"""
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            
            # Redirect based on user type and next parameter
            # Check for next URL
            next_url = request.GET.get('next')
            if next_url:
                return redirect(next_url)
            
            # Role-based redirect - all authenticated users go to feed
            if user.is_superuser:
                return redirect('admin:index')
            else:
                # All regular and business users go to the main feed
                return redirect('accounts:feed')
        else:
            messages.error(request, 'Invalid username or password')
    
    return render(request, 'accounts/login.html')


def user_logout(request):
    """User logout"""
    logout(request)
    messages.success(request, 'You have been logged out successfully')
    return redirect('home')


@login_required
def feed(request):
    """Main content feed - Facebook-style public feed for authenticated users"""
    # Get ALL public posts and reels (not just from followed users)
    posts = Post.objects.filter(
        privacy='public',  # Only public posts
        is_active=True,
        moderation_status='approved'
    ).select_related('author', 'business').prefetch_related('hashtags', 'media_files').order_by('-created_at')
    
    # Get all public reels
    reels = Reel.objects.filter(
        is_active=True,
        processing_status='completed'
        # No privacy filter needed as reels are inherently public
    ).select_related('author', 'business').prefetch_related('hashtags').order_by('-created_at')
    
    # Combine posts and reels into feed items
    feed_items = []
    
    # Add posts to feed (reduced for faster initial load)
    for post in posts[:10]:
        post.type = 'post'
        feed_items.append(post)
    
    # Add reels to feed (reduced for faster initial load)
    for reel in reels[:8]:
        reel.type = 'reel'
        feed_items.append(reel)
    
    # Sort by creation date for chronological feed (like early Facebook)
    feed_items.sort(key=lambda x: x.created_at, reverse=True)

    # Paginate combined feed to reduce initial payload
    page = int(request.GET.get('page', 1))
    per_page = 12
    paginator = Paginator(feed_items, per_page)
    page_obj = paginator.get_page(page)
    
    # Get trending hashtags and businesses for sidebar
    trending_hashtags = HashTag.objects.order_by('-usage_count')[:10]
    suggested_businesses = Business.objects.filter(
        is_active=True,
        verification_status='verified'
    ).exclude(
        id__in=request.user.following_businesses.values_list('business_id', flat=True) if hasattr(request.user, 'following_businesses') else []
    ).order_by('-followers_count')[:5]
    
    # Get suggested users to follow (people with most followers)
    suggested_users = User.objects.exclude(
        id=request.user.id
    ).exclude(
        id__in=request.user.following.values_list('following_id', flat=True)
    ).order_by('-followers_count')[:5]
    
    context = {
    'feed_items': page_obj.object_list,
    'page_obj': page_obj,
    'paginator': paginator,
        'trending_hashtags': trending_hashtags,
        'suggested_businesses': suggested_businesses,
        'suggested_users': suggested_users,
        'is_public_feed': True,  # Flag to indicate this is public feed
        'feed_type': 'public',   # For analytics and UI customization
    }
    return render(request, 'accounts/feed.html', context)


@login_required
def liked_feed(request):
    """Feed showing content the current user has liked (posts and reels)."""
    # Get liked posts and reels
    liked_posts = Post.objects.filter(likes__user=request.user, is_active=True).select_related('author', 'business').prefetch_related('hashtags', 'media_files').distinct()
    liked_reels = Reel.objects.filter(likes__user=request.user, is_active=True, processing_status='completed').select_related('author', 'business').prefetch_related('hashtags').distinct()

    feed_items = []
    for post in liked_posts[:50]:
        post.type = 'post'
        feed_items.append(post)
    for reel in liked_reels[:50]:
        reel.type = 'reel'
        feed_items.append(reel)

    feed_items.sort(key=lambda x: x.created_at, reverse=True)

    page = int(request.GET.get('page', 1))
    per_page = 12
    paginator = Paginator(feed_items, per_page)
    page_obj = paginator.get_page(page)

    context = {
        'feed_items': page_obj.object_list,
        'page_obj': page_obj,
        'paginator': paginator,
        'trending_hashtags': [],
        'suggested_businesses': [],
        'suggested_users': [],
        'is_public_feed': False,
        'feed_type': 'liked',
    }
    return render(request, 'accounts/feed.html', context)


@login_required
def saved_feed(request):
    """Feed showing content the current user has saved."""
    # Saved posts
    saved_posts_ids = SavedContent.objects.filter(user=request.user, content_type='post').values_list('content_id', flat=True)
    saved_reels_ids = SavedContent.objects.filter(user=request.user, content_type='reel').values_list('content_id', flat=True)

    posts = Post.objects.filter(id__in=saved_posts_ids, is_active=True).select_related('author', 'business').prefetch_related('hashtags', 'media_files')
    reels = Reel.objects.filter(id__in=saved_reels_ids, is_active=True, processing_status='completed').select_related('author', 'business').prefetch_related('hashtags')

    feed_items = []
    for post in posts:
        post.type = 'post'
        feed_items.append(post)
    for reel in reels:
        reel.type = 'reel'
        feed_items.append(reel)

    feed_items.sort(key=lambda x: x.created_at, reverse=True)

    page = int(request.GET.get('page', 1))
    per_page = 12
    paginator = Paginator(feed_items, per_page)
    page_obj = paginator.get_page(page)

    context = {
        'feed_items': page_obj.object_list,
        'page_obj': page_obj,
        'paginator': paginator,
        'trending_hashtags': [],
        'suggested_businesses': [],
        'suggested_users': [],
        'is_public_feed': False,
        'feed_type': 'saved',
    }
    return render(request, 'accounts/feed.html', context)


@login_required
def following_feed(request):
    """Personal feed showing only content from followed users and businesses"""
    # Get posts from followed users and businesses
    following_users = Follow.objects.filter(follower=request.user).values_list('following', flat=True)
    
    posts = Post.objects.filter(
        Q(author__in=following_users) | Q(author=request.user),
        privacy__in=['public', 'followers'],  # Include followers-only content
        is_active=True,
        moderation_status='approved'
    ).select_related('author', 'business').prefetch_related('hashtags', 'media_files').order_by('-created_at')
    
    # Get reels from followed users
    reels = Reel.objects.filter(
        Q(author__in=following_users) | Q(author=request.user),
        is_active=True,
        processing_status='completed'
    ).select_related('author', 'business').prefetch_related('hashtags').order_by('-created_at')
    
    # Combine posts and reels into feed items
    feed_items = []
    
    # Add posts to feed
    for post in posts[:15]:
        post.type = 'post'
        feed_items.append(post)
    
    # Add reels to feed
    for reel in reels[:15]:
        reel.type = 'reel'
        feed_items.append(reel)
    
    # Sort by creation date
    feed_items.sort(key=lambda x: x.created_at, reverse=True)
    
    # Get trending hashtags and businesses for sidebar
    trending_hashtags = HashTag.objects.order_by('-usage_count')[:10]
    suggested_businesses = Business.objects.filter(
        is_active=True,
        verification_status='verified'
    ).exclude(
        id__in=request.user.following_businesses.values_list('business_id', flat=True) if hasattr(request.user, 'following_businesses') else []
    ).order_by('-followers_count')[:5]
    
    # Get suggested users to follow
    suggested_users = User.objects.exclude(
        id=request.user.id
    ).exclude(
        id__in=request.user.following.values_list('following_id', flat=True)
    ).order_by('-followers_count')[:5]
    
    context = {
        'feed_items': feed_items,
        'trending_hashtags': trending_hashtags,
        'suggested_businesses': suggested_businesses,
        'suggested_users': suggested_users,
        'is_public_feed': False,
        'feed_type': 'following',
    }
    return render(request, 'accounts/following_feed.html', context)


@login_required
def discover(request):
    """Discover page with trending content"""
    trending_posts = Post.objects.filter(is_trending=True, is_active=True).order_by('-views_count')
    trending_reels = Reel.objects.filter(is_trending=True, is_active=True).order_by('-views_count')
    trending_businesses = Business.objects.filter(
        is_active=True,
        verification_status='verified'
    ).order_by('-followers_count')
    
    context = {
        'trending_posts': trending_posts[:12],
        'trending_reels': trending_reels[:12],
        'trending_businesses': trending_businesses[:12],
    }
    return render(request, 'content/discover.html', context)


def businesses(request):
    """Business directory page"""
    businesses_list = Business.objects.filter(is_active=True).select_related('owner', 'category')
    
    # Filters
    category_id = request.GET.get('category')
    search_query = request.GET.get('search')
    location = request.GET.get('location')
    
    if category_id:
        businesses_list = businesses_list.filter(category_id=category_id)
    
    if search_query:
        businesses_list = businesses_list.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(tagline__icontains=search_query)
        )
    
    if location:
        businesses_list = businesses_list.filter(
            Q(city__icontains=location) |
            Q(state__icontains=location) |
            Q(country__icontains=location)
        )
    
    # Order by verification and followers
    businesses_list = businesses_list.order_by('-verification_status', '-followers_count')
    
    # Pagination
    paginator = Paginator(businesses_list, 12)
    page_number = request.GET.get('page')
    businesses_page = paginator.get_page(page_number)
    
    # Get categories for filter
    categories = BusinessCategory.objects.filter(is_active=True).order_by('name')
    
    context = {
        'businesses': businesses_page,
        'categories': categories,
        'current_category': category_id,
        'search_query': search_query,
        'location': location,
    }
    return render(request, 'business/directory.html', context)


@login_required
def profile(request, username):
    """User profile page"""
    try:
        profile_user = User.objects.get(username=username)
    except User.DoesNotExist:
        messages.error(request, 'User not found')
        return redirect('home')
    
    # Check if current user follows this user
    is_following = False
    if request.user.is_authenticated and request.user != profile_user:
        is_following = Follow.objects.filter(
            follower=request.user, 
            following=profile_user
        ).exists()
    
    # Get user's posts
    posts = Post.objects.filter(author=profile_user, is_active=True).order_by('-created_at')[:12]
    
    # Get user's businesses if business user
    businesses = []
    if profile_user.is_business_user:
        businesses = Business.objects.filter(owner=profile_user, is_active=True)
    
    # Get stats
    followers_count = Follow.objects.filter(following=profile_user).count()
    following_count = Follow.objects.filter(follower=profile_user).count()
    posts_count = Post.objects.filter(author=profile_user, is_active=True).count()
    
    context = {
        'profile_user': profile_user,
        'is_following': is_following,
        'posts': posts,
        'businesses': businesses,
        'followers_count': followers_count,
        'following_count': following_count,
        'posts_count': posts_count,
    }
    return render(request, 'accounts/profile.html', context)


@login_required
def edit_profile(request):
    """Edit profile (user core fields + extended profile)."""
    user = request.user
    profile = getattr(user, 'profile', None)
    if profile is None:
        profile = UserProfile.objects.create(user=user)

    if request.method == 'POST':
        u_form = UserEditForm(request.POST, request.FILES, instance=user)
        p_form = UserProfileEditForm(request.POST, request.FILES, instance=profile)
        if u_form.is_valid() and p_form.is_valid():
            u_form.save()
            p_form.save()
            messages.success(request, 'Profile updated successfully')
            return redirect('accounts:profile', username=user.username)
    else:
        u_form = UserEditForm(instance=user)
        p_form = UserProfileEditForm(instance=profile)

    return render(request, 'accounts/edit_profile.html', {
        'u_form': u_form,
        'p_form': p_form,
    })


@login_required
def followers_list(request, username):
    """Public list of followers for a user."""
    target = User.objects.filter(username=username).first()
    if not target:
        messages.error(request, 'User not found')
        return redirect('home')
    followers_qs = Follow.objects.filter(following=target).select_related('follower').order_by('-created_at')
    paginator = Paginator(followers_qs, 25)
    page = request.GET.get('page')
    page_obj = paginator.get_page(page)
    followers = [f.follower for f in page_obj]
    return render(request, 'accounts/followers_list.html', {
        'profile_user': target,
        'followers': followers,
        'count': followers_qs.count(),
        'page_obj': page_obj,
    })


@login_required
def following_list(request, username):
    """Public list of accounts a user is following."""
    target = User.objects.filter(username=username).first()
    if not target:
        messages.error(request, 'User not found')
        return redirect('home')
    following_qs = Follow.objects.filter(follower=target).select_related('following').order_by('-created_at')
    paginator = Paginator(following_qs, 25)
    page = request.GET.get('page')
    page_obj = paginator.get_page(page)
    following = [f.following for f in page_obj]
    return render(request, 'accounts/following_list.html', {
        'profile_user': target,
        'following': following,
        'count': following_qs.count(),
        'page_obj': page_obj,
    })


@login_required
def notifications(request):
    """User notifications page - temporarily disabled"""
    # TODO: Implement notification system
    # notifications_list = Notification.objects.filter(
    #     recipient=request.user
    # ).select_related('sender').order_by('-created_at')
    
    # # Mark as seen
    # notifications_list.filter(is_seen=False).update(is_seen=True)
    
    # # Pagination
    # paginator = Paginator(notifications_list, 20)
    # page_number = request.GET.get('page')
    # notifications_page = paginator.get_page(page_number)
    
    context = {
        'notifications': [],  # Empty for now
    }
    return render(request, 'interactions/notifications.html', context)


@login_required
def messages_view(request):
    """Messages page"""
    # This would show conversations list
    # For now, return a simple page
    return render(request, 'interactions/messages.html')


# API Views for AJAX requests
@login_required
@login_required
def api_like_content(request):
    """API endpoint to like/unlike content"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid method'}, status=405)
    
    try:
        if rate_limited(request.user.id, 'like'):
            return JsonResponse({'error': 'Rate limit exceeded'}, status=429)
        data = json.loads(request.body)
        content_type = data.get('content_type')
        content_id = data.get('content_id')
        
        if content_type == 'post':
            content = Post.objects.get(id=content_id)
            like, created = Like.objects.get_or_create(user=request.user, post=content)
            if created:
                Post.objects.filter(id=content.id).update(likes_count=models.F('likes_count')+1)
        elif content_type == 'reel':
            content = Reel.objects.get(id=content_id)
            like, created = Like.objects.get_or_create(user=request.user, reel=content)
            if created:
                Reel.objects.filter(id=content.id).update(likes_count=models.F('likes_count')+1)
        else:
            return JsonResponse({'error': 'Invalid content type'}, status=400)
        
        if not created:
            like.delete()
            if content_type == 'post':
                Post.objects.filter(id=content.id, likes_count__gt=0).update(likes_count=models.F('likes_count')-1)
            else:
                Reel.objects.filter(id=content.id, likes_count__gt=0).update(likes_count=models.F('likes_count')-1)
            liked = False
        else:
            liked = True
            # Create notification
            target_author = content.author
            if target_author != request.user:
                Notification.objects.create(
                    recipient=target_author,
                    sender=request.user,
                    notification_type='like',
                    title='New Like',
                    message=f'{request.user.username} liked your {content_type}'
                )
        
        # Get updated count
        if content_type == 'post':
            count = Like.objects.filter(post=content).count()
        else:
            count = Like.objects.filter(reel=content).count()
        
        return JsonResponse({
            'liked': liked,
            'count': count
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def api_comment_content(request):
    """Create or delete a comment on a post or reel."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid method'}, status=405)
    try:
        if rate_limited(request.user.id, 'comment'):
            return JsonResponse({'error': 'Rate limit exceeded'}, status=429)
        data = json.loads(request.body)
        content_type = data.get('content_type')  # post|reel
        content_id = data.get('content_id')
        text = data.get('text','').strip()
        if not text:
            return JsonResponse({'error':'Empty comment'}, status=400)
        if content_type == 'post':
            post = Post.objects.get(id=content_id)
            comment = post.comments.create(author=request.user, content=text)
            Post.objects.filter(id=post.id).update(comments_count=models.F('comments_count')+1)
            count = Post.objects.get(id=post.id).comments_count
        elif content_type == 'reel':
            reel = Reel.objects.get(id=content_id)
            comment = reel.comments.create(author=request.user, content=text)
            Reel.objects.filter(id=reel.id).update(comments_count=models.F('comments_count')+1)
            count = Reel.objects.get(id=reel.id).comments_count
        else:
            return JsonResponse({'error':'Invalid content type'}, status=400)
        # Notify author
        owner = post.author if content_type == 'post' else reel.author
        if owner != request.user:
            Notification.objects.create(
                recipient=owner,
                sender=request.user,
                notification_type='comment',
                title='New Comment',
                message=f'{request.user.username} commented on your {content_type}'
            )
        return JsonResponse({'id': str(comment.id), 'content': comment.content, 'author': request.user.username, 'count': count})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def api_share_content(request):
    """Record a share action (internal) with optional caption."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid method'}, status=405)
    try:
        if rate_limited(request.user.id, 'share'):
            return JsonResponse({'error': 'Rate limit exceeded'}, status=429)
        from interactions.models import Share
        data = json.loads(request.body)
        content_type = data.get('content_type')
        content_id = data.get('content_id')
        caption = data.get('caption','')[:500]
        if content_type == 'post':
            target = Post.objects.get(id=content_id)
        elif content_type == 'reel':
            target = Reel.objects.get(id=content_id)
        else:
            return JsonResponse({'error':'Invalid content type'}, status=400)
        # Generic relation requires content_type/object_id (handled by Share model create)
        from django.contrib.contenttypes.models import ContentType
        ct = ContentType.objects.get_for_model(target.__class__)
        share = Share.objects.create(user=request.user, content_type=ct, object_id=target.id, caption=caption, share_type='internal')
        if content_type == 'post':
            Post.objects.filter(id=target.id).update(shares_count=models.F('shares_count')+1)
            shares_count = Post.objects.get(id=target.id).shares_count
        else:
            Reel.objects.filter(id=target.id).update(shares_count=models.F('shares_count')+1)
            shares_count = Reel.objects.get(id=target.id).shares_count
        # Notify content owner
        owner = target.author
        if owner != request.user:
            Notification.objects.create(
                recipient=owner,
                sender=request.user,
                notification_type='share',
                title='Content Shared',
                message=f'{request.user.username} shared your {content_type}'
            )
        return JsonResponse({'shared': True, 'id': str(share.id), 'count': shares_count})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def api_follow_user(request):
    """API endpoint to follow/unfollow user"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid method'}, status=405)
    
    try:
        if rate_limited(request.user.id, 'follow'):
            return JsonResponse({'error': 'Rate limit exceeded'}, status=429)
        data = json.loads(request.body)
        user_id = data.get('user_id')
        
        target_user = User.objects.get(id=user_id)
        
        if target_user == request.user:
            return JsonResponse({'error': 'Cannot follow yourself'}, status=400)
        
        follow, created = Follow.objects.get_or_create(
            follower=request.user,
            following=target_user
        )
        
        if not created:
            follow.delete()
            following = False
            User.objects.filter(id=request.user.id, following_count__gt=0).update(following_count=models.F('following_count')-1)
            User.objects.filter(id=target_user.id, followers_count__gt=0).update(followers_count=models.F('followers_count')-1)
        else:
            following = True
            User.objects.filter(id=request.user.id).update(following_count=models.F('following_count')+1)
            User.objects.filter(id=target_user.id).update(followers_count=models.F('followers_count')+1)
            # Notification
            Notification.objects.create(
                recipient=target_user,
                sender=request.user,
                notification_type='follow',
                title='New Follower',
                message=f'{request.user.username} started following you'
            )
        
        return JsonResponse({
            'following': following,
            'count': Follow.objects.filter(following=target_user).count()
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def api_unread_notifications(request):
    """Return unread notification count and latest unread notifications."""
    unread = Notification.objects.filter(recipient=request.user, is_read=False).order_by('-created_at')[:10]
    return JsonResponse({
        'count': Notification.objects.filter(recipient=request.user, is_read=False).count(),
        'notifications': [
            {
                'id': str(n.id),
                'type': n.notification_type,
                'title': n.title,
                'message': n.message,
                'created_at': n.created_at.isoformat(),
                'is_read': n.is_read,
            } for n in unread
        ]
    })


@login_required
def api_mark_notifications_read(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid method'}, status=405)
    ids = []
    try:
        data = json.loads(request.body or '{}')
        ids = data.get('ids', [])
    except Exception:
        pass
    qs = Notification.objects.filter(recipient=request.user, is_read=False)
    if ids:
        qs = qs.filter(id__in=ids)
    updated = qs.update(is_read=True, is_seen=True)
    return JsonResponse({'updated': updated})


def search(request):
    """Search functionality"""
    query = request.GET.get('q', '')
    
    if not query:
        return render(request, 'search/results.html', {'query': query})
    
    # Search users
    users = User.objects.filter(
        Q(username__icontains=query) |
        Q(first_name__icontains=query) |
        Q(last_name__icontains=query)
    )[:10]
    
    # Search businesses
    businesses = Business.objects.filter(
        Q(name__icontains=query) |
        Q(description__icontains=query) |
        Q(tagline__icontains=query),
        is_active=True
    )[:10]
    
    # Search posts
    posts = Post.objects.filter(
        Q(content__icontains=query) |
        Q(hashtags__name__icontains=query),
        is_active=True
    ).distinct()[:10]
    
    context = {
        'query': query,
        'users': users,
        'businesses': businesses,
        'posts': posts,
    }
    return render(request, 'search/results.html', context)
