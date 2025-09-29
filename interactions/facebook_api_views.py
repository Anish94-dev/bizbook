"""
Facebook-Style API Views for Social Interactions
Professional implementation matching Facebook's interaction patterns
"""

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import F, Q
from django.core.paginator import Paginator
import json
import logging

from .models import Like, Comment, Share, SavedContent
from content.models import Post, Reel
from accounts.models import User

logger = logging.getLogger(__name__)


@login_required
@require_http_methods(["POST"])
def facebook_like_content(request):
    """
    Facebook-style like/unlike functionality
    Returns detailed response with engagement data
    """
    try:
        data = json.loads(request.body)
        content_type = data.get('content_type')
        content_id = data.get('content_id')
        
        if not content_type or not content_id:
            return JsonResponse({
                'success': False, 
                'error': 'Missing required parameters'
            }, status=400)
        
        # Validate content type and get content object
        if content_type == 'post':
            content_object = get_object_or_404(Post, id=content_id)
        elif content_type == 'reel':
            content_object = get_object_or_404(Reel, id=content_id)
        else:
            return JsonResponse({
                'success': False, 
                'error': 'Invalid content type'
            }, status=400)
        
        # Check if user already liked this content
        existing_like = Like.objects.filter(
            user=request.user,
            content_type=content_type,
            content_id=content_id
        ).first()
        
        if existing_like:
            # Unlike - remove the like
            existing_like.delete()
            is_liked = False
            
            # Decrease like count atomically
            if content_type == 'post':
                Post.objects.filter(id=content_id).update(
                    likes_count=F('likes_count') - 1
                )
            else:
                Reel.objects.filter(id=content_id).update(
                    likes_count=F('likes_count') - 1
                )
                
            logger.info(f"User {request.user.id} unliked {content_type} {content_id}")
            
        else:
            # Like - create new like
            Like.objects.create(
                user=request.user,
                content_type=content_type,
                content_id=content_id,
                created_at=timezone.now()
            )
            is_liked = True
            
            # Increase like count atomically
            if content_type == 'post':
                Post.objects.filter(id=content_id).update(
                    likes_count=F('likes_count') + 1
                )
            else:
                Reel.objects.filter(id=content_id).update(
                    likes_count=F('likes_count') + 1
                )
                
            logger.info(f"User {request.user.id} liked {content_type} {content_id}")
        
        # Get updated content object with fresh data
        content_object.refresh_from_db()
        
        # Get recent likers for display (Facebook-style)
        recent_likes = Like.objects.filter(
            content_type=content_type,
            content_id=content_id
        ).select_related('user').order_by('-created_at')[:3]
        
        recent_likers = [
            {
                'id': like.user.id,
                'name': like.user.get_full_name(),
                'avatar': like.user.profile_picture.url if like.user.profile_picture else None
            }
            for like in recent_likes
        ]
        
        return JsonResponse({
            'success': True,
            'is_liked': is_liked,
            'likes_count': content_object.likes_count,
            'recent_likers': recent_likers,
            'action': 'liked' if is_liked else 'unliked'
        })
        
    except Exception as e:
        logger.error(f"Like content error: {str(e)}", exc_info=True)
        return JsonResponse({
            'success': False, 
            'error': 'Internal server error'
        }, status=500)


@login_required
@require_http_methods(["POST"])
def facebook_add_comment(request):
    """
    Facebook-style comment creation with rich response
    """
    try:
        data = json.loads(request.body)
        content_type = data.get('content_type')
        content_id = data.get('content_id')
        comment_text = data.get('comment', '').strip()
        parent_id = data.get('parent_id')  # For nested replies
        
        if not all([content_type, content_id, comment_text]):
            return JsonResponse({
                'success': False, 
                'error': 'Missing required parameters'
            }, status=400)
        
        if len(comment_text) > 2000:
            return JsonResponse({
                'success': False, 
                'error': 'Comment too long (max 2000 characters)'
            }, status=400)
        
        # Validate content exists
        if content_type == 'post':
            content_object = get_object_or_404(Post, id=content_id)
        elif content_type == 'reel':
            content_object = get_object_or_404(Reel, id=content_id)
        else:
            return JsonResponse({
                'success': False, 
                'error': 'Invalid content type'
            }, status=400)
        
        # Validate parent comment if replying
        parent_comment = None
        if parent_id:
            parent_comment = get_object_or_404(
                Comment, 
                id=parent_id, 
                content_type=content_type, 
                content_id=content_id
            )
        
        # Create the comment
        comment = Comment.objects.create(
            user=request.user,
            content_type=content_type,
            content_id=content_id,
            content=comment_text,
            parent=parent_comment,
            created_at=timezone.now()
        )
        
        # Update content comment count atomically
        if content_type == 'post':
            Post.objects.filter(id=content_id).update(
                comments_count=F('comments_count') + 1
            )
        else:
            Reel.objects.filter(id=content_id).update(
                comments_count=F('comments_count') + 1
            )
        
        # Get updated count
        content_object.refresh_from_db()
        
        # Format response with rich comment data
        comment_data = {
            'id': comment.id,
            'content': comment.content,
            'created_at': comment.created_at.isoformat(),
            'formatted_time': format_time_ago(comment.created_at),
            'author': {
                'id': comment.user.id,
                'name': comment.user.get_full_name(),
                'avatar': comment.user.profile_picture.url if comment.user.profile_picture else None,
                'is_verified': getattr(comment.user, 'is_verified', False)
            },
            'likes_count': 0,
            'replies_count': 0,
            'is_liked_by_user': False,
            'can_edit': comment.user == request.user,
            'can_delete': comment.user == request.user,
            'parent_id': parent_id
        }
        
        logger.info(f"User {request.user.id} commented on {content_type} {content_id}")
        
        return JsonResponse({
            'success': True,
            'comment': comment_data,
            'total_comments': content_object.comments_count,
            'message': 'Comment posted successfully'
        })
        
    except Exception as e:
        logger.error(f"Add comment error: {str(e)}", exc_info=True)
        return JsonResponse({
            'success': False, 
            'error': 'Failed to post comment'
        }, status=500)


@login_required
@require_http_methods(["GET"])
def facebook_get_comments(request):
    """
    Facebook-style comment loading with pagination and threading
    """
    try:
        content_type = request.GET.get('type')
        content_id = request.GET.get('id')
        page = int(request.GET.get('page', 1))
        limit = int(request.GET.get('limit', 10))
        
        if not content_type or not content_id:
            return JsonResponse({
                'success': False, 
                'error': 'Missing parameters'
            }, status=400)
        
        # Get top-level comments (no parent)
        comments_query = Comment.objects.filter(
            content_type=content_type,
            content_id=content_id,
            parent__isnull=True
        ).select_related('user').order_by('-created_at')
        
        # Paginate comments
        paginator = Paginator(comments_query, limit)
        comments_page = paginator.get_page(page)
        
        comments_data = []
        for comment in comments_page:
            # Get replies for each comment
            replies = Comment.objects.filter(
                parent=comment
            ).select_related('user').order_by('created_at')[:3]  # Show first 3 replies
            
            replies_data = [
                {
                    'id': reply.id,
                    'content': reply.content,
                    'created_at': reply.created_at.isoformat(),
                    'formatted_time': format_time_ago(reply.created_at),
                    'author': {
                        'id': reply.user.id,
                        'name': reply.user.get_full_name(),
                        'avatar': reply.user.profile_picture.url if reply.user.profile_picture else None
                    },
                    'likes_count': getattr(reply, 'likes_count', 0),
                    'is_liked_by_user': False  # TODO: Check if user liked this reply
                }
                for reply in replies
            ]
            
            total_replies = Comment.objects.filter(parent=comment).count()
            
            comment_data = {
                'id': comment.id,
                'content': comment.content,
                'created_at': comment.created_at.isoformat(),
                'formatted_time': format_time_ago(comment.created_at),
                'author': {
                    'id': comment.user.id,
                    'name': comment.user.get_full_name(),
                    'avatar': comment.user.profile_picture.url if comment.user.profile_picture else None,
                    'is_verified': getattr(comment.user, 'is_verified', False)
                },
                'likes_count': getattr(comment, 'likes_count', 0),
                'replies_count': total_replies,
                'replies': replies_data,
                'is_liked_by_user': False,  # TODO: Check if user liked this comment
                'can_edit': comment.user == request.user,
                'can_delete': comment.user == request.user,
                'show_more_replies': total_replies > 3
            }
            
            comments_data.append(comment_data)
        
        return JsonResponse({
            'success': True,
            'comments': comments_data,
            'pagination': {
                'current_page': page,
                'total_pages': paginator.num_pages,
                'has_next': comments_page.has_next(),
                'has_previous': comments_page.has_previous(),
                'total_comments': paginator.count
            }
        })
        
    except Exception as e:
        logger.error(f"Get comments error: {str(e)}", exc_info=True)
        return JsonResponse({
            'success': False, 
            'error': 'Failed to load comments'
        }, status=500)


@login_required
@require_http_methods(["POST"])
def facebook_share_content(request):
    """
    Facebook-style content sharing with tracking
    """
    try:
        data = json.loads(request.body)
        content_type = data.get('content_type')
        content_id = data.get('content_id')
        platform = data.get('platform', 'timeline')
        message = data.get('message', '')  # Optional share message
        
        if not content_type or not content_id:
            return JsonResponse({
                'success': False, 
                'error': 'Missing parameters'
            }, status=400)
        
        # Validate content exists
        if content_type == 'post':
            content_object = get_object_or_404(Post, id=content_id)
        elif content_type == 'reel':
            content_object = get_object_or_404(Reel, id=content_id)
        else:
            return JsonResponse({
                'success': False, 
                'error': 'Invalid content type'
            }, status=400)
        
        # Create share record
        share = Share.objects.create(
            user=request.user,
            content_type=content_type,
            content_id=content_id,
            platform=platform,
            message=message,
            created_at=timezone.now()
        )
        
        # Update content share count
        if content_type == 'post':
            Post.objects.filter(id=content_id).update(
                shares_count=F('shares_count') + 1
            )
        else:
            Reel.objects.filter(id=content_id).update(
                shares_count=F('shares_count') + 1
            )
        
        # Get updated count
        content_object.refresh_from_db()
        
        logger.info(f"User {request.user.id} shared {content_type} {content_id} on {platform}")
        
        return JsonResponse({
            'success': True,
            'shares_count': content_object.shares_count,
            'share_id': share.id,
            'message': 'Content shared successfully'
        })
        
    except Exception as e:
        logger.error(f"Share content error: {str(e)}", exc_info=True)
        return JsonResponse({
            'success': False, 
            'error': 'Failed to share content'
        }, status=500)


@login_required
@require_http_methods(["POST"])
def facebook_save_content(request):
    """
    Facebook-style content saving/bookmarking
    """
    try:
        data = json.loads(request.body)
        content_type = data.get('content_type')
        content_id = data.get('content_id')
        action = data.get('action', 'toggle')  # 'save', 'unsave', or 'toggle'
        collection_id = data.get('collection_id')  # Optional collection
        
        if not content_type or not content_id:
            return JsonResponse({
                'success': False, 
                'error': 'Missing parameters'
            }, status=400)
        
        # Validate content exists
        if content_type == 'post':
            content_object = get_object_or_404(Post, id=content_id)
        elif content_type == 'reel':
            content_object = get_object_or_404(Reel, id=content_id)
        else:
            return JsonResponse({
                'success': False, 
                'error': 'Invalid content type'
            }, status=400)
        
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
                    content_id=content_id,
                    collection_id=collection_id,
                    created_at=timezone.now()
                )
                is_saved = True
                message = 'Content saved successfully'
        elif action == 'save':
            if not existing_save:
                SavedContent.objects.create(
                    user=request.user,
                    content_type=content_type,
                    content_id=content_id,
                    collection_id=collection_id,
                    created_at=timezone.now()
                )
            is_saved = True
            message = 'Content saved successfully'
        elif action == 'unsave':
            if existing_save:
                existing_save.delete()
            is_saved = False
            message = 'Content removed from saved items'
        else:
            return JsonResponse({
                'success': False, 
                'error': 'Invalid action'
            }, status=400)
        
        logger.info(f"User {request.user.id} {'saved' if is_saved else 'unsaved'} {content_type} {content_id}")
        
        return JsonResponse({
            'success': True,
            'is_saved': is_saved,
            'message': message
        })
        
    except Exception as e:
        logger.error(f"Save content error: {str(e)}", exc_info=True)
        return JsonResponse({
            'success': False, 
            'error': 'Failed to save content'
        }, status=500)


def format_time_ago(datetime_obj):
    """
    Format datetime to Facebook-style relative time
    """
    now = timezone.now()
    diff = now - datetime_obj
    
    seconds = diff.total_seconds()
    
    if seconds < 60:
        return "Just now"
    elif seconds < 3600:
        minutes = int(seconds / 60)
        return f"{minutes}m"
    elif seconds < 86400:
        hours = int(seconds / 3600)
        return f"{hours}h"
    elif seconds < 604800:
        days = int(seconds / 86400)
        return f"{days}d"
    elif seconds < 2592000:
        weeks = int(seconds / 604800)
        return f"{weeks}w"
    else:
        return datetime_obj.strftime("%b %d, %Y")


@login_required
@require_http_methods(["GET"])
def facebook_get_engagement_stats(request, content_type, content_id):
    """
    Get detailed engagement statistics for content
    """
    try:
        # Validate content exists
        if content_type == 'post':
            content_object = get_object_or_404(Post, id=content_id)
        elif content_type == 'reel':
            content_object = get_object_or_404(Reel, id=content_id)
        else:
            return JsonResponse({
                'success': False, 
                'error': 'Invalid content type'
            }, status=400)
        
        # Get engagement statistics
        likes_count = Like.objects.filter(
            content_type=content_type, 
            content_id=content_id
        ).count()
        
        comments_count = Comment.objects.filter(
            content_type=content_type, 
            content_id=content_id
        ).count()
        
        shares_count = Share.objects.filter(
            content_type=content_type, 
            content_id=content_id
        ).count()
        
        saves_count = SavedContent.objects.filter(
            content_type=content_type, 
            content_id=content_id
        ).count()
        
        # Check user's interaction status
        user_liked = Like.objects.filter(
            user=request.user,
            content_type=content_type,
            content_id=content_id
        ).exists()
        
        user_saved = SavedContent.objects.filter(
            user=request.user,
            content_type=content_type,
            content_id=content_id
        ).exists()
        
        return JsonResponse({
            'success': True,
            'stats': {
                'likes_count': likes_count,
                'comments_count': comments_count,
                'shares_count': shares_count,
                'saves_count': saves_count,
                'user_liked': user_liked,
                'user_saved': user_saved
            }
        })
        
    except Exception as e:
        logger.error(f"Get engagement stats error: {str(e)}", exc_info=True)
        return JsonResponse({
            'success': False, 
            'error': 'Failed to get engagement stats'
        }, status=500)