from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db.models import F
import json
import logging

from .models import Like, Comment, Share, SavedContent
from content.models import Post, Reel
from accounts.models import User

logger = logging.getLogger(__name__)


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
            like_filter = {'user': request.user, 'post': content_object}
            like_create = {'user': request.user, 'post': content_object}
        elif content_type == 'reel':
            content_object = get_object_or_404(Reel, id=content_id)
            like_filter = {'user': request.user, 'reel': content_object}
            like_create = {'user': request.user, 'reel': content_object}
        else:
            return JsonResponse({'success': False, 'error': 'Invalid content type'})
        
        # Check if already liked
        existing_like = Like.objects.filter(**like_filter).first()
        
        if existing_like:
            # Unlike - remove the like
            existing_like.delete()
            is_liked = False
            
            # Decrease like count atomically
            if content_type == 'post':
                Post.objects.filter(id=content_id).update(likes_count=F('likes_count') - 1)
            else:
                Reel.objects.filter(id=content_id).update(likes_count=F('likes_count') - 1)
                
            logger.info(f"User {request.user.id} unliked {content_type} {content_id}")
            
        else:
            # Like - create new like
            Like.objects.create(**like_create)
            is_liked = True
            
            # Increase like count atomically
            if content_type == 'post':
                Post.objects.filter(id=content_id).update(likes_count=F('likes_count') + 1)
            else:
                Reel.objects.filter(id=content_id).update(likes_count=F('likes_count') + 1)
                
            logger.info(f"User {request.user.id} liked {content_type} {content_id}")
        
        # Get updated content object with fresh data
        content_object.refresh_from_db()
        
        return JsonResponse({
            'success': True,
            'is_liked': is_liked,
            'likes_count': content_object.likes_count,
            'action': 'liked' if is_liked else 'unliked'
        })
        
    except Exception as e:
        logger.error(f"Like content error: {str(e)}", exc_info=True)
        return JsonResponse({'success': False, 'error': 'Internal server error'}, status=500)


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
        
        if len(comment_text) > 2000:
            return JsonResponse({'success': False, 'error': 'Comment too long'})
        
        # Get the content object
        if content_type == 'post':
            content_object = get_object_or_404(Post, id=content_id)
        elif content_type == 'reel':
            content_object = get_object_or_404(Reel, id=content_id)
        else:
            return JsonResponse({'success': False, 'error': 'Invalid content type'})
        
        # Create comment using generic foreign key
        from django.contrib.contenttypes.models import ContentType
        ct = ContentType.objects.get_for_model(content_object)
        
        comment = Comment.objects.create(
            user=request.user,
            content_type=ct,
            object_id=content_object.id,
            content=comment_text
        )
        
        # Update content comment count
        if content_type == 'post':
            Post.objects.filter(id=content_id).update(comments_count=F('comments_count') + 1)
        else:
            Reel.objects.filter(id=content_id).update(comments_count=F('comments_count') + 1)
        
        # Get updated count
        content_object.refresh_from_db()
        
        # Format time ago
        def format_time_ago(dt):
            now = timezone.now()
            diff = now - dt
            seconds = diff.total_seconds()
            
            if seconds < 60:
                return "Just now"
            elif seconds < 3600:
                return f"{int(seconds / 60)}m"
            elif seconds < 86400:
                return f"{int(seconds / 3600)}h"
            else:
                return f"{int(seconds / 86400)}d"
        
        return JsonResponse({
            'success': True,
            'comment': {
                'id': str(comment.id),
                'content': comment.content,
                'created_at': comment.created_at.isoformat(),
                'formatted_time': format_time_ago(comment.created_at),
                'author': {
                    'id': comment.user.id,
                    'name': comment.user.get_full_name(),
                    'avatar': comment.user.profile_picture.url if comment.user.profile_picture else None
                }
            },
            'total_comments': content_object.comments_count
        })
        
    except Exception as e:
        logger.error(f"Add comment error: {str(e)}", exc_info=True)
        return JsonResponse({'success': False, 'error': 'Failed to post comment'}, status=500)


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
        
        # Create share record using generic foreign key
        from django.contrib.contenttypes.models import ContentType
        ct = ContentType.objects.get_for_model(content_object)
        
        Share.objects.create(
            user=request.user,
            content_type=ct,
            object_id=content_object.id,
            share_type='external'
        )
        
        # Update content share count
        if content_type == 'post':
            Post.objects.filter(id=content_id).update(shares_count=F('shares_count') + 1)
        else:
            Reel.objects.filter(id=content_id).update(shares_count=F('shares_count') + 1)
        
        # Get updated count
        content_object.refresh_from_db()
        
        logger.info(f"User {request.user.id} shared {content_type} {content_id} on {platform}")
        
        return JsonResponse({
            'success': True,
            'shares_count': content_object.shares_count
        })
        
    except Exception as e:
        logger.error(f"Share content error: {str(e)}", exc_info=True)
        return JsonResponse({'success': False, 'error': 'Failed to share content'}, status=500)


@login_required
@require_http_methods(["POST"])
def save_content(request):
    """Save/unsave content"""
    try:
        data = json.loads(request.body)
        content_type = data.get('content_type')
        content_id = data.get('content_id')
        action = data.get('action', 'toggle')
        
        if not content_type or not content_id:
            return JsonResponse({'success': False, 'error': 'Missing parameters'})
        
        # Validate content exists
        if content_type == 'post':
            content_object = get_object_or_404(Post, id=content_id)
        elif content_type == 'reel':
            content_object = get_object_or_404(Reel, id=content_id)
        else:
            return JsonResponse({'success': False, 'error': 'Invalid content type'})
        
        # Check if already saved
        existing_save = SavedContent.objects.filter(
            user=request.user,
            content_type=content_type,
            content_id=content_id
        ).first()
        
        if action == 'toggle':
            if existing_save:
                existing_save.delete()
                is_saved = False
                message = 'Content removed from saved items'
            else:
                SavedContent.objects.create(
                    user=request.user,
                    content_type=content_type,
                    content_id=content_id
                )
                is_saved = True
                message = 'Content saved successfully'
        else:
            return JsonResponse({'success': False, 'error': 'Invalid action'})
        
        logger.info(f"User {request.user.id} {'saved' if is_saved else 'unsaved'} {content_type} {content_id}")
        
        return JsonResponse({
            'success': True,
            'is_saved': is_saved,
            'message': message
        })
        
    except Exception as e:
        logger.error(f"Save content error: {str(e)}", exc_info=True)
        return JsonResponse({'success': False, 'error': 'Failed to save content'}, status=500)
