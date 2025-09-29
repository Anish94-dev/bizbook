"""
API Views for Social Interactions
Handles like, comment, share, and save functionality
"""

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import ensure_csrf_cookie
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import F
import json

from .models import Like, Comment, Share, SavedContent
from content.models import Post, Reel
from accounts.models import User


@login_required
@require_http_methods(["POST"])
def like_content(request):
    """Handle like/unlike for posts and reels"""
    try:
        data = json.loads(request.body)
        content_type = data.get('content_type')
        content_id = data.get('content_id')
        
        if not content_type or not content_id:
            return JsonResponse({'success': False, 'error': 'Missing parameters'})
        
        # Get the content object
        if content_type == 'post':
            content_object = get_object_or_404(Post, id=content_id)
        elif content_type == 'reel':
            content_object = get_object_or_404(Reel, id=content_id)
        else:
            return JsonResponse({'success': False, 'error': 'Invalid content type'})
        
        # Check if already liked
        like, created = Like.objects.get_or_create(
            user=request.user,
            content_type=content_type,
            content_id=content_id,
            defaults={'created_at': timezone.now()}
        )
        
        if created:
            # New like
            is_liked = True
            # Update content like count
            if content_type == 'post':
                Post.objects.filter(id=content_id).update(likes_count=F('likes_count') + 1)
            else:
                Reel.objects.filter(id=content_id).update(likes_count=F('likes_count') + 1)
        else:
            # Remove like
            like.delete()
            is_liked = False
            # Update content like count
            if content_type == 'post':
                Post.objects.filter(id=content_id).update(likes_count=F('likes_count') - 1)
            else:
                Reel.objects.filter(id=content_id).update(likes_count=F('likes_count') - 1)
        
        # Get updated count
        content_object.refresh_from_db()
        likes_count = content_object.likes_count
        
        return JsonResponse({
            'success': True,
            'is_liked': is_liked,
            'likes_count': likes_count
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required
@require_http_methods(["POST"])
def add_comment(request):
    """Add a comment to post or reel"""
    try:
        data = json.loads(request.body)
        content_type = data.get('content_type')
        content_id = data.get('content_id')
        comment_text = data.get('comment', '').strip()
        
        if not all([content_type, content_id, comment_text]):
            return JsonResponse({'success': False, 'error': 'Missing parameters'})
        
        # Get the content object
        if content_type == 'post':
            content_object = get_object_or_404(Post, id=content_id)
        elif content_type == 'reel':
            content_object = get_object_or_404(Reel, id=content_id)
        else:
            return JsonResponse({'success': False, 'error': 'Invalid content type'})
        
        # Create comment
        comment = Comment.objects.create(
            user=request.user,
            content_type=content_type,
            content_id=content_id,
            content=comment_text,
            created_at=timezone.now()
        )
        
        # Update content comment count
        if content_type == 'post':
            Post.objects.filter(id=content_id).update(comments_count=F('comments_count') + 1)
        else:
            Reel.objects.filter(id=content_id).update(comments_count=F('comments_count') + 1)
        
        # Get updated count
        content_object.refresh_from_db()
        total_comments = content_object.comments_count
        
        return JsonResponse({
            'success': True,
            'comment': {
                'id': comment.id,
                'content': comment.content,
                'created_at': comment.created_at.strftime('%b %d, %Y at %I:%M %p'),
                'author': {
                    'name': comment.user.get_full_name(),
                    'avatar': comment.user.profile_picture.url if comment.user.profile_picture else None
                }
            },
            'total_comments': total_comments
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required
@require_http_methods(["GET"])
def get_comments(request):
    """Get comments for a post or reel"""
    try:
        content_type = request.GET.get('type')
        content_id = request.GET.get('id')
        
        if not content_type or not content_id:
            return JsonResponse({'success': False, 'error': 'Missing parameters'})
        
        comments = Comment.objects.filter(
            content_type=content_type,
            content_id=content_id
        ).select_related('user').order_by('-created_at')[:20]
        
        comments_data = []
        for comment in comments:
            comments_data.append({
                'id': comment.id,
                'content': comment.content,
                'created_at': comment.created_at.strftime('%b %d, %Y at %I:%M %p'),
                'author': {
                    'name': comment.user.get_full_name(),
                    'avatar': comment.user.profile_picture.url if comment.user.profile_picture else None
                }
            })
        
        return JsonResponse({
            'success': True,
            'comments': comments_data
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required
@require_http_methods(["POST"])
def share_content(request):
    """Track content sharing"""
    try:
        data = json.loads(request.body)
        content_type = data.get('content_type')
        content_id = data.get('content_id')
        platform = data.get('platform', 'unknown')
        
        if not content_type or not content_id:
            return JsonResponse({'success': False, 'error': 'Missing parameters'})
        
        # Get the content object
        if content_type == 'post':
            content_object = get_object_or_404(Post, id=content_id)
        elif content_type == 'reel':
            content_object = get_object_or_404(Reel, id=content_id)
        else:
            return JsonResponse({'success': False, 'error': 'Invalid content type'})
        
        # Create share record
        Share.objects.create(
            user=request.user,
            content_type=content_type,
            content_id=content_id,
            platform=platform,
            created_at=timezone.now()
        )
        
        # Update content share count
        if content_type == 'post':
            Post.objects.filter(id=content_id).update(shares_count=F('shares_count') + 1)
        else:
            Reel.objects.filter(id=content_id).update(shares_count=F('shares_count') + 1)
        
        # Get updated count
        content_object.refresh_from_db()
        shares_count = content_object.shares_count
        
        return JsonResponse({
            'success': True,
            'shares_count': shares_count
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required
@require_http_methods(["POST"])
def save_content(request):
    """Save/unsave content"""
    try:
        data = json.loads(request.body)
        content_type = data.get('content_type')
        content_id = data.get('content_id')
        action = data.get('action', 'add')  # 'add' or 'remove'
        
        if not content_type or not content_id:
            return JsonResponse({'success': False, 'error': 'Missing parameters'})
        
        # Get the content object
        if content_type == 'post':
            content_object = get_object_or_404(Post, id=content_id)
        elif content_type == 'reel':
            content_object = get_object_or_404(Reel, id=content_id)
        else:
            return JsonResponse({'success': False, 'error': 'Invalid content type'})
        
        if action == 'add':
            # Save content
            saved_content, created = SavedContent.objects.get_or_create(
                user=request.user,
                content_type=content_type,
                content_id=content_id,
                defaults={'created_at': timezone.now()}
            )
            is_saved = True
        else:
            # Remove saved content
            SavedContent.objects.filter(
                user=request.user,
                content_type=content_type,
                content_id=content_id
            ).delete()
            is_saved = False
        
        return JsonResponse({
            'success': True,
            'is_saved': is_saved
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required
@require_http_methods(["GET"])
def get_saved_content(request):
    """Get user's saved content"""
    try:
        saved_items = SavedContent.objects.filter(
            user=request.user
        ).order_by('-created_at')
        
        saved_data = []
        for item in saved_items:
            if item.content_type == 'post':
                try:
                    post = Post.objects.get(id=item.content_id)
                    saved_data.append({
                        'type': 'post',
                        'id': post.id,
                        'title': post.content[:100] + '...' if len(post.content) > 100 else post.content,
                        'author': post.author.get_full_name(),
                        'created_at': post.created_at.strftime('%b %d, %Y'),
                        'saved_at': item.created_at.strftime('%b %d, %Y')
                    })
                except Post.DoesNotExist:
                    # Clean up orphaned saved content
                    item.delete()
            elif item.content_type == 'reel':
                try:
                    reel = Reel.objects.get(id=item.content_id)
                    saved_data.append({
                        'type': 'reel',
                        'id': reel.id,
                        'title': reel.title,
                        'author': reel.author.get_full_name(),
                        'created_at': reel.created_at.strftime('%b %d, %Y'),
                        'saved_at': item.created_at.strftime('%b %d, %Y')
                    })
                except Reel.DoesNotExist:
                    # Clean up orphaned saved content
                    item.delete()
        
        return JsonResponse({
            'success': True,
            'saved_content': saved_data
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required
@require_http_methods(["GET"])
def get_user_interactions(request, user_id):
    """Get interaction stats for a user"""
    try:
        user = get_object_or_404(User, id=user_id)
        
        # Count user's interactions
        likes_given = Like.objects.filter(user=user).count()
        comments_made = Comment.objects.filter(user=user).count()
        shares_made = Share.objects.filter(user=user).count()
        content_saved = SavedContent.objects.filter(user=user).count()
        
        # Count interactions on user's content
        user_posts = Post.objects.filter(author=user)
        user_reels = Reel.objects.filter(author=user)
        
        likes_received = sum(post.likes_count for post in user_posts) + sum(reel.likes_count for reel in user_reels)
        comments_received = sum(post.comments_count for post in user_posts) + sum(reel.comments_count for reel in user_reels)
        shares_received = sum(post.shares_count for post in user_posts) + sum(reel.shares_count for reel in user_reels)
        
        return JsonResponse({
            'success': True,
            'interactions': {
                'given': {
                    'likes': likes_given,
                    'comments': comments_made,
                    'shares': shares_made,
                    'saved': content_saved
                },
                'received': {
                    'likes': likes_received,
                    'comments': comments_received,
                    'shares': shares_received
                }
            }
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})