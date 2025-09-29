"""
Enhanced Content Engagement API Views
Production-ready implementation for likes, comments, shares, and saves
"""

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_protect
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db import models
from django.db.models import F
from django.core.paginator import Paginator
from django.utils import timezone
from django.core.cache import cache
from django.conf import settings
import logging
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
import json

# Import models from the appropriate apps
from content.models import Post, Reel, Comment
from interactions.models import Like, Share, SavedContent, Reaction

# Set up logging
logger = logging.getLogger(__name__)

# Import models from additional apps
from django.contrib.contenttypes.models import ContentType
from .models import Post, Reel
from accounts.models import User, UserActivity

# Allowed reaction types
ALLOWED_REACTIONS = {'like', 'love', 'care', 'haha', 'wow', 'sad', 'angry'}


def _rate_limit(request, action_key: str, limit: int = 120, window_seconds: int = 60):
    """Simple sliding window counter rate-limit per user (or IP if anonymous). Returns (allowed: bool)."""
    try:
        if getattr(settings, 'DEBUG', False):  # avoid interfering with local dev/test
            return True
        user_part = f"u{request.user.id}" if request.user.is_authenticated else f"ip{get_client_ip(request)}"
        key = f"eng_rl:{action_key}:{user_part}"
        current = cache.get(key)
        if current is None:
            cache.set(key, 1, timeout=window_seconds)
            return True
        if current >= limit:
            return False
        else:
            # increment
            cache.incr(key)
            return True
    except Exception:  # never block on cache errors
        return True


def _reaction_summary(content_type: str, content_obj):
    """Return counts per reaction type and total for a given content object."""
    if content_type == 'post':
        qs = Reaction.objects.filter(post=content_obj)
    else:
        qs = Reaction.objects.filter(reel=content_obj)

    counts = {key: 0 for key in ALLOWED_REACTIONS}
    for row in qs.values('reaction_type').order_by().annotate(c=models.Count('id')):
        counts[row['reaction_type']] = row['c']
    counts['total'] = sum(counts.values())
    return counts


def _broadcast_engagement_update(content_type: str, content_id, content_obj, reactions_summary=None):
    """Broadcast engagement updates to WebSocket group for this content.
    Sends likes_count, saves_count, and (optionally) reaction summary.
    """
    try:
        channel_layer = get_channel_layer()
        if not channel_layer:
            return
        payload = {
            'type': 'engagement.update',  # maps to EngagementConsumer.engagement_update
            'content_type': content_type,
            'content_id': str(content_id),
            'likes_count': getattr(content_obj, 'likes_count', 0),
            'saves_count': getattr(content_obj, 'saves_count', 0),
        }
        if reactions_summary is not None:
            payload['reactions'] = reactions_summary
        group = f"engagement_{content_type}_{content_id}"
        async_to_sync(channel_layer.group_send)(group, payload)
    except Exception as e:
        logger.warning(f"Failed to broadcast engagement update for {content_type} {content_id}: {e}")


def get_client_ip(request):
    """Get the real IP address of the client"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0].strip()
    else:
        ip = request.META.get('REMOTE_ADDR', '127.0.0.1')
    return ip


@login_required
@require_http_methods(["GET"])
def get_content_reactions(request, content_type, content_id):
    """
    Get detailed reaction information for a piece of content
    Returns users who reacted with their reaction types and timestamps
    """
    try:
        # Validate content type
        if content_type not in ['post', 'reel']:
            return JsonResponse({
                'success': False,
                'error': 'Invalid content type. Must be "post" or "reel".'
            }, status=400)

        # Get the content object
        if content_type == 'post':
            content_obj = get_object_or_404(Post, id=content_id)
            reactions_qs = Reaction.objects.filter(post=content_obj)
        else:  # reel
            content_obj = get_object_or_404(Reel, id=content_id)
            reactions_qs = Reaction.objects.filter(reel=content_obj)

        # Get reactions with user information
        reactions = reactions_qs.select_related('user').order_by('-created_at')
        
        # Paginate results for large reaction lists
        paginator = Paginator(reactions, 50)  # 50 reactions per page
        page_number = request.GET.get('page', 1)
        page_obj = paginator.get_page(page_number)
        
        # Format reaction data
        reaction_data = []
        for reaction in page_obj:
            user_data = {
                'id': reaction.user.id,
                'username': reaction.user.username,
                'full_name': reaction.user.get_full_name(),
                'profile_picture': reaction.user.profile_picture.url if reaction.user.profile_picture else None,
            }
            
            reaction_data.append({
                'id': reaction.id,
                'reaction_type': reaction.reaction_type,
                'user': user_data,
                'created_at': reaction.created_at.isoformat(),
            })
        
        # Get reaction summary
        summary = _reaction_summary(content_type, content_obj)
        
        resp = JsonResponse({
            'success': True,
            'reactions': reaction_data,
            'summary': summary,
            'pagination': {
                'has_next': page_obj.has_next(),
                'has_previous': page_obj.has_previous(),
                'current_page': page_obj.number,
                'total_pages': paginator.num_pages,
                'total_count': paginator.count,
            }
        })
        # User-specific list => prevent shared caching
        resp['Cache-Control'] = 'private, no-store'
        return resp

    except Exception as e:
        logger.error(f"Error getting reactions for {content_type} {content_id}: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': 'Failed to load reactions'
        }, status=500)


@login_required
@require_http_methods(["GET"])
def get_content_engagement_summary(request, content_type, content_id):
    """
    Get comprehensive engagement summary for content
    Includes likes, reactions, comments, shares, and saves counts
    """
    try:
        # Validate content type
        if content_type not in ['post', 'reel']:
            return JsonResponse({
                'success': False,
                'error': 'Invalid content type'
            }, status=400)

        # Get the content object
        if content_type == 'post':
            content_obj = get_object_or_404(Post, id=content_id)
        else:  # reel
            content_obj = get_object_or_404(Reel, id=content_id)

        # Get engagement data
        engagement_data = {
            'likes_count': content_obj.likes_count,
            'comments_count': content_obj.comments_count,
            'shares_count': getattr(content_obj, 'shares_count', 0),
            'saves_count': getattr(content_obj, 'saves_count', 0),
        }
        
        # Get reaction summary
        reactions_summary = _reaction_summary(content_type, content_obj)
        engagement_data['reactions'] = reactions_summary
        
        # Get user's current engagement state
        user_engagement = {
            'is_liked': False,
            'is_saved': False,
            'user_reaction': None,
        }
        
        # Check if user liked the content
        if content_type == 'post':
            user_engagement['is_liked'] = Like.objects.filter(
                user=request.user, post=content_obj
            ).exists()
            user_engagement['is_saved'] = SavedContent.objects.filter(
                user=request.user, content_type='post', content_id=content_obj.id
            ).exists()
            # Check user's reaction
            user_reaction = Reaction.objects.filter(
                user=request.user, post=content_obj
            ).first()
        else:  # reel
            user_engagement['is_liked'] = Like.objects.filter(
                user=request.user, reel=content_obj
            ).exists()
            user_engagement['is_saved'] = SavedContent.objects.filter(
                user=request.user, content_type='reel', content_id=content_obj.id
            ).exists()
            # Check user's reaction
            user_reaction = Reaction.objects.filter(
                user=request.user, reel=content_obj
            ).first()
            
        if user_reaction:
            user_engagement['user_reaction'] = user_reaction.reaction_type
        
        engagement_data['user_engagement'] = user_engagement
        # Backward compatibility: expose flattened keys expected by older JS code
        # This prevents UI regressions where reaction emoji disappears after refresh
        engagement_data['user_reaction'] = user_engagement.get('user_reaction')
        engagement_data['user_liked'] = user_engagement.get('is_liked')
        engagement_data['user_saved'] = user_engagement.get('is_saved')
        
        resp = JsonResponse({
            'success': True,
            'engagement': engagement_data
        })
        resp['Cache-Control'] = 'private, no-store'
        return resp

    except Exception as e:
        logger.error(f"Error getting engagement summary for {content_type} {content_id}: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': 'Failed to load engagement data'
        }, status=500)
    return counts


@login_required
@csrf_protect
@require_POST
def toggle_like(request):
    """Toggle like/unlike for posts and reels with comprehensive tracking"""
    try:
        if not _rate_limit(request, 'toggle_like', limit=300):
            return JsonResponse({'success': False, 'error': 'Rate limit exceeded'}, status=429)
        # Parse request data
        if request.content_type == 'application/json':
            data = json.loads(request.body)
        else:
            data = request.POST
        
        content_type = data.get('content_type')  # 'post' or 'reel'
        content_id = data.get('content_id')
        
        if not content_type or not content_id:
            return JsonResponse({
                'success': False, 
                'error': 'Missing content_type or content_id'
            }, status=400)
        
        if content_type not in ['post', 'reel']:
            return JsonResponse({
                'success': False, 
                'error': 'Invalid content type. Must be "post" or "reel"'
            }, status=400)
        
        # Get the content object
        try:
            if content_type == 'post':
                content_obj = Post.objects.get(id=content_id, is_active=True)
                like_kwargs = {'post': content_obj}
            else:  # reel
                content_obj = Reel.objects.get(id=content_id, is_active=True)
                like_kwargs = {'reel': content_obj}
        except (Post.DoesNotExist, Reel.DoesNotExist):
            return JsonResponse({
                'success': False, 
                'error': f'{content_type.title()} not found'
            }, status=404)
        
        with transaction.atomic():
            # Check if user already liked this content
            existing_like = Like.objects.filter(
                user=request.user,
                **like_kwargs
            ).first()
            
            if existing_like:
                # Unlike
                existing_like.delete()
                is_liked = False
                action = 'unliked'
                
                # Decrement like count (clamped) and remove any existing reaction for this user
                if content_type == 'post':
                    Post.objects.filter(id=content_id, likes_count__gt=0).update(
                        likes_count=F('likes_count') - 1
                    )
                    Reaction.objects.filter(user=request.user, post=content_obj).delete()
                else:
                    Reel.objects.filter(id=content_id, likes_count__gt=0).update(
                        likes_count=F('likes_count') - 1
                    )
                    Reaction.objects.filter(user=request.user, reel=content_obj).delete()
            else:
                # Like
                like_data = {
                    'user': request.user,
                    'session_key': request.session.session_key,
                    'ip_address': get_client_ip(request),
                    'user_agent': request.META.get('HTTP_USER_AGENT', '')[:500],
                    **like_kwargs
                }
                
                Like.objects.create(**like_data)
                is_liked = True
                action = 'liked'
                
                # Increment like count and ensure a default 'like' reaction exists for consistency
                if content_type == 'post':
                    Post.objects.filter(id=content_id).update(
                        likes_count=F('likes_count') + 1
                    )
                    Reaction.objects.get_or_create(user=request.user, post=content_obj, defaults={'reaction_type': 'like'})
                else:
                    Reel.objects.filter(id=content_id).update(
                        likes_count=F('likes_count') + 1
                    )
                    Reaction.objects.get_or_create(user=request.user, reel=content_obj, defaults={'reaction_type': 'like'})
            
            # Log user activity
            try:
                UserActivity.objects.create(
                    user=request.user,
                    activity_type=f'{content_type}_like',
                    description=f'{action.title()} a {content_type}',
                    related_object_type=content_type,
                    related_object_id=str(content_id),
                    metadata={
                        'action': action,
                        'author_id': content_obj.author.id,
                        'content_title': getattr(content_obj, 'title', '')[:100],
                    },
                    ip_address=get_client_ip(request)
                )
            except Exception as e:
                logger.warning(f"Failed to log activity: {e}")
        
        # Get updated like count and reaction summary
        content_obj.refresh_from_db()
        likes_count = content_obj.likes_count
        try:
            summary = _reaction_summary(content_type, content_obj)
        except Exception:
            summary = None
        # Broadcast update (include reaction summary to update pill immediately)
        _broadcast_engagement_update(content_type, content_id, content_obj, reactions_summary=summary)
        
        return JsonResponse({
            'success': True,
            'is_liked': is_liked,
            'likes_count': likes_count,
            'action': action,
            'message': f'{content_type.title()} {action} successfully'
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False, 
            'error': 'Invalid JSON data'
        }, status=400)
    except Exception as e:
        logger.error(f"Error in toggle_like: {e}")
        return JsonResponse({
            'success': False, 
            'error': 'An error occurred while processing your request'
        }, status=500)


@login_required
@csrf_protect
@require_POST
def set_reaction(request):
    """Set or update a reaction for a post or reel."""
    try:
        if not _rate_limit(request, 'set_reaction', limit=400):
            return JsonResponse({'success': False, 'error': 'Rate limit exceeded'}, status=429)
        data = json.loads(request.body) if request.content_type == 'application/json' else request.POST
        content_type = data.get('content_type')
        content_id = data.get('content_id')
        reaction_type = (data.get('reaction_type') or '').strip().lower()

        if content_type not in ['post', 'reel']:
            return JsonResponse({'success': False, 'error': 'Invalid content type'}, status=400)
        if not content_id or reaction_type not in ALLOWED_REACTIONS:
            return JsonResponse({'success': False, 'error': 'Invalid content_id or reaction_type'}, status=400)

        # Load content
        try:
            if content_type == 'post':
                content_obj = Post.objects.get(id=content_id, is_active=True)
                filter_kwargs = {'user': request.user, 'post': content_obj}
            else:
                content_obj = Reel.objects.get(id=content_id, is_active=True)
                filter_kwargs = {'user': request.user, 'reel': content_obj}
        except (Post.DoesNotExist, Reel.DoesNotExist):
            return JsonResponse({'success': False, 'error': f'{content_type.title()} not found'}, status=404)

        with transaction.atomic():
            existing = Reaction.objects.filter(**filter_kwargs).first()
            if existing:
                # Update reaction type without changing like
                existing.reaction_type = reaction_type
                existing.save(update_fields=['reaction_type'])
                action = 'updated'
            else:
                # Create reaction and ensure a Like exists (keep likes_count correct)
                Reaction.objects.create(reaction_type=reaction_type, **filter_kwargs)
                if content_type == 'post':
                    like, created_like = Like.objects.get_or_create(user=request.user, post=content_obj)
                    if created_like:
                        Post.objects.filter(id=content_id).update(likes_count=F('likes_count') + 1)
                else:
                    like, created_like = Like.objects.get_or_create(user=request.user, reel=content_obj)
                    if created_like:
                        Reel.objects.filter(id=content_id).update(likes_count=F('likes_count') + 1)
                action = 'created'

        # Build summary
        summary = _reaction_summary(content_type, content_obj)

        # Include refreshed likes_count for UI sync
        content_obj.refresh_from_db(fields=['likes_count'])
        # Broadcast update
        _broadcast_engagement_update(content_type, content_id, content_obj, reactions_summary=summary)

        return JsonResponse({
            'success': True,
            'message': f'Reaction {action} successfully',
            'user_reaction': reaction_type,
            'likes_count': content_obj.likes_count,
            'reactions': summary,
        })
    except Exception as e:
        logger.error(f"Error in set_reaction: {e}")
        return JsonResponse({'success': False, 'error': 'An error occurred'}, status=500)


@login_required
@csrf_protect
@require_POST
def remove_reaction(request):
    """Remove the current user's reaction from a post or reel."""
    try:
        if not _rate_limit(request, 'remove_reaction', limit=400):
            return JsonResponse({'success': False, 'error': 'Rate limit exceeded'}, status=429)
        data = json.loads(request.body) if request.content_type == 'application/json' else request.POST
        content_type = data.get('content_type')
        content_id = data.get('content_id')
        if content_type not in ['post', 'reel'] or not content_id:
            return JsonResponse({'success': False, 'error': 'Invalid request'}, status=400)

        # Load content
        try:
            if content_type == 'post':
                content_obj = Post.objects.get(id=content_id, is_active=True)
                filter_kwargs = {'user': request.user, 'post': content_obj}
            else:
                content_obj = Reel.objects.get(id=content_id, is_active=True)
                filter_kwargs = {'user': request.user, 'reel': content_obj}
        except (Post.DoesNotExist, Reel.DoesNotExist):
            return JsonResponse({'success': False, 'error': f'{content_type.title()} not found'}, status=404)

        deleted, _ = Reaction.objects.filter(**filter_kwargs).delete()
        summary = _reaction_summary(content_type, content_obj)
        content_obj.refresh_from_db(fields=['likes_count'])
        # Broadcast update
        _broadcast_engagement_update(content_type, content_id, content_obj, reactions_summary=summary)
        return JsonResponse({'success': True, 'deleted': bool(deleted), 'likes_count': content_obj.likes_count, 'reactions': summary, 'user_reaction': None})
    except Exception as e:
        logger.error(f"Error in remove_reaction: {e}")
        return JsonResponse({'success': False, 'error': 'An error occurred'}, status=500)


@login_required
@csrf_protect
@require_POST
def add_comment(request):
    """Add a comment to post or reel with threading support"""
    try:
        # Parse request data
        if request.content_type == 'application/json':
            data = json.loads(request.body)
        else:
            data = request.POST
        
        content_type = data.get('content_type')  # 'post' or 'reel'
        content_id = data.get('content_id')
        comment_text = data.get('comment', '').strip()
        parent_id = data.get('parent_id')  # For threading
        
        # Validation
        if not content_type or not content_id:
            return JsonResponse({
                'success': False, 
                'error': 'Missing content_type or content_id'
            }, status=400)
        
        if not comment_text:
            return JsonResponse({
                'success': False, 
                'error': 'Comment text is required'
            }, status=400)
        
        # Enforce 200-word limit (server-side)
        # Note: model allows up to 1000 chars, but product requirement is max 200 words
        def _word_count(s: str) -> int:
            return len([w for w in s.strip().split() if w])

        words = _word_count(comment_text)
        if words > 200:
            return JsonResponse({
                'success': False,
                'error': 'Comment is too long (maximum 200 words)'
            }, status=400)

        # Also cap extreme length defensively to prevent DB errors
        if len(comment_text) > 1000:
            comment_text = comment_text[:1000]
        
        if content_type not in ['post', 'reel']:
            return JsonResponse({
                'success': False, 
                'error': 'Invalid content type'
            }, status=400)
        
        # Get the content object
        try:
            if content_type == 'post':
                content_obj = Post.objects.get(id=content_id, is_active=True)
            else:  # reel
                content_obj = Reel.objects.get(id=content_id, is_active=True)
        except (Post.DoesNotExist, Reel.DoesNotExist):
            return JsonResponse({
                'success': False, 
                'error': f'{content_type.title()} not found'
            }, status=404)
        
        # Handle parent comment for threading
        parent_comment = None
        if parent_id:
            try:
                parent_comment = Comment.objects.get(id=parent_id, is_active=True)
                # Ensure parent belongs to same content
                if content_type == 'post':
                    if str(parent_comment.post_id) != str(content_id):
                        return JsonResponse({'success': False, 'error': 'Invalid parent comment'}, status=400)
                else:
                    if str(parent_comment.reel_id) != str(content_id):
                        return JsonResponse({'success': False, 'error': 'Invalid parent comment'}, status=400)
            except Comment.DoesNotExist:
                return JsonResponse({
                    'success': False, 
                    'error': 'Parent comment not found'
                }, status=404)
        
        with transaction.atomic():
            # Create comment using the actual model fields
            create_kwargs = {
                'author': request.user,
                'content': comment_text,
                'parent_comment': parent_comment,
            }
            if content_type == 'post':
                create_kwargs['post'] = content_obj
            else:
                create_kwargs['reel'] = content_obj

            comment = Comment.objects.create(**create_kwargs)
            
            # Update comment count
            if content_type == 'post':
                Post.objects.filter(id=content_id).update(
                    comments_count=F('comments_count') + 1
                )
            else:
                Reel.objects.filter(id=content_id).update(
                    comments_count=F('comments_count') + 1
                )

            # If it's a reply, increment parent's replies_count
            if parent_comment:
                Comment.objects.filter(id=parent_comment.id).update(
                    replies_count=F('replies_count') + 1
                )
            
            # Log user activity
            try:
                UserActivity.objects.create(
                    user=request.user,
                    activity_type=f'{content_type}_comment',
                    description=f'Commented on a {content_type}',
                    related_object_type=content_type,
                    related_object_id=str(content_id),
                    metadata={
                        'comment_id': str(comment.id),
                        'author_id': content_obj.author.id,
                        'is_reply': bool(parent_comment),
                        'comment_length': len(comment_text),
                    },
                    ip_address=get_client_ip(request)
                )
            except Exception as e:
                logger.warning(f"Failed to log activity: {e}")
        
        # Get updated comment count
        content_obj.refresh_from_db()
        comments_count = content_obj.comments_count
        
        return JsonResponse({
            'success': True,
            'message': 'Comment added successfully',
            'comment': {
                'id': str(comment.id),
                'content': comment.content,
                'author': {
                    'username': comment.author.username,
                    'full_name': comment.author.get_full_name(),
                    'profile_picture': comment.author.profile_picture.url if comment.author.profile_picture else None
                },
                'created_at': comment.created_at.isoformat(),
                'is_reply': bool(parent_comment),
                'parent_id': str(parent_comment.id) if parent_comment else None
            },
            'comments_count': comments_count
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False, 
            'error': 'Invalid JSON data'
        }, status=400)
    except Exception as e:
        logger.error(f"Error in add_comment: {e}")
        return JsonResponse({
            'success': False, 
            'error': 'An error occurred while processing your request'
        }, status=500)


@login_required
@csrf_protect
@require_POST
def share_content(request):
    """Share content with various sharing options"""
    try:
        # Parse request data
        if request.content_type == 'application/json':
            data = json.loads(request.body)
        else:
            data = request.POST
        
        content_type = data.get('content_type')  # 'post' or 'reel'
        content_id = data.get('content_id')
        share_type = data.get('share_type', 'internal')  # internal, external, story
        caption = data.get('caption', '').strip()[:500]
        platform = data.get('platform', '')[:50]
        
        # Validation
        if not content_type or not content_id:
            return JsonResponse({
                'success': False, 
                'error': 'Missing content_type or content_id'
            }, status=400)
        
        if content_type not in ['post', 'reel']:
            return JsonResponse({
                'success': False, 
                'error': 'Invalid content type'
            }, status=400)
        
        # Get the content object
        try:
            if content_type == 'post':
                content_obj = Post.objects.get(id=content_id, is_active=True)
                content_type_obj = ContentType.objects.get_for_model(Post)
            else:  # reel
                content_obj = Reel.objects.get(id=content_id, is_active=True)
                content_type_obj = ContentType.objects.get_for_model(Reel)
        except (Post.DoesNotExist, Reel.DoesNotExist):
            return JsonResponse({
                'success': False, 
                'error': f'{content_type.title()} not found'
            }, status=404)
        
        with transaction.atomic():
            # Create share record
            share = Share.objects.create(
                user=request.user,
                content_type=content_type_obj,
                object_id=content_id,
                share_type=share_type,
                caption=caption,
                session_key=request.session.session_key,
                ip_address=get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', '')[:500]
            )
            
            # Update share count
            if content_type == 'post':
                Post.objects.filter(id=content_id).update(
                    shares_count=F('shares_count') + 1
                )
            else:
                Reel.objects.filter(id=content_id).update(
                    shares_count=F('shares_count') + 1
                )
            
            # Log user activity
            try:
                UserActivity.objects.create(
                    user=request.user,
                    activity_type=f'{content_type}_share',
                    description=f'Shared a {content_type}',
                    related_object_type=content_type,
                    related_object_id=str(content_id),
                    metadata={
                        'share_id': str(share.id),
                        'share_type': share_type,
                        'platform': platform,
                        'author_id': content_obj.author.id,
                    },
                    ip_address=get_client_ip(request)
                )
            except Exception as e:
                logger.warning(f"Failed to log activity: {e}")
        
        # Get updated share count
        content_obj.refresh_from_db()
        shares_count = content_obj.shares_count
        
        return JsonResponse({
            'success': True,
            'message': f'{content_type.title()} shared successfully',
            'share': {
                'id': str(share.id),
                'share_type': share_type,
                'caption': caption,
                'created_at': share.created_at.isoformat()
            },
            'shares_count': shares_count
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False, 
            'error': 'Invalid JSON data'
        }, status=400)
    except Exception as e:
        logger.error(f"Error in share_content: {e}")
        return JsonResponse({
            'success': False, 
            'error': 'An error occurred while processing your request'
        }, status=500)


@login_required
@csrf_protect
@require_POST
def toggle_save(request):
    """Save/unsave content for later viewing"""
    try:
        # Parse request data
        if request.content_type == 'application/json':
            data = json.loads(request.body)
        else:
            data = request.POST
        
        content_type = data.get('content_type')  # 'post' or 'reel'
        content_id = data.get('content_id')
        
        # Validation
        if not content_type or not content_id:
            return JsonResponse({
                'success': False, 
                'error': 'Missing content_type or content_id'
            }, status=400)
        
        if content_type not in ['post', 'reel']:
            return JsonResponse({
                'success': False, 
                'error': 'Invalid content type'
            }, status=400)
        
        # Verify content exists
        try:
            if content_type == 'post':
                content_obj = Post.objects.get(id=content_id, is_active=True)
            else:  # reel
                content_obj = Reel.objects.get(id=content_id, is_active=True)
        except (Post.DoesNotExist, Reel.DoesNotExist):
            return JsonResponse({
                'success': False, 
                'error': f'{content_type.title()} not found'
            }, status=404)
        
        with transaction.atomic():
            # Check if already saved
            saved_content, created = SavedContent.objects.get_or_create(
                user=request.user,
                content_type=content_type,
                content_id=content_id
            )
            
            if created:
                # New save
                is_saved = True
                action = 'saved'
                
                # Update save count
                if content_type == 'post':
                    Post.objects.filter(id=content_id).update(
                        saves_count=F('saves_count') + 1
                    )
                else:
                    Reel.objects.filter(id=content_id).update(
                        saves_count=F('saves_count') + 1
                    )
            else:
                # Remove save
                saved_content.delete()
                is_saved = False
                action = 'unsaved'
                
                # Update save count
                if content_type == 'post':
                    Post.objects.filter(id=content_id, saves_count__gt=0).update(
                        saves_count=F('saves_count') - 1
                    )
                else:
                    Reel.objects.filter(id=content_id, saves_count__gt=0).update(
                        saves_count=F('saves_count') - 1
                    )
            
            # Log user activity
            try:
                UserActivity.objects.create(
                    user=request.user,
                    activity_type=f'{content_type}_save',
                    description=f'{action.title()} a {content_type}',
                    related_object_type=content_type,
                    related_object_id=str(content_id),
                    metadata={
                        'action': action,
                        'author_id': content_obj.author.id,
                    },
                    ip_address=get_client_ip(request)
                )
            except Exception as e:
                logger.warning(f"Failed to log activity: {e}")
        
        # Get updated save count
        content_obj.refresh_from_db()
        saves_count = content_obj.saves_count
        # Broadcast update (saves count only)
        _broadcast_engagement_update(content_type, content_id, content_obj)
        
        return JsonResponse({
            'success': True,
            'is_saved': is_saved,
            'saves_count': saves_count,
            'action': action,
            'message': f'{content_type.title()} {action} successfully'
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False, 
            'error': 'Invalid JSON data'
        }, status=400)
    except Exception as e:
        logger.error(f"Error in toggle_save: {e}")
        return JsonResponse({
            'success': False, 
            'error': 'An error occurred while processing your request'
        }, status=500)


@login_required
@require_http_methods(["GET"])
def get_content_engagement(request, content_type, content_id):
    """Get engagement data for specific content"""
    try:
        if content_type not in ['post', 'reel']:
            return JsonResponse({
                'success': False, 
                'error': 'Invalid content type'
            }, status=400)
        
        # Get the content object
        try:
            if content_type == 'post':
                content_obj = Post.objects.get(id=content_id, is_active=True)
            else:  # reel
                content_obj = Reel.objects.get(id=content_id, is_active=True)
        except (Post.DoesNotExist, Reel.DoesNotExist):
            return JsonResponse({
                'success': False, 
                'error': f'{content_type.title()} not found'
            }, status=404)
        
        # Check user's engagement status
        user_liked = False
        user_saved = False
        user_reaction = None
        
        if request.user.is_authenticated:
            try:
                # Check if user liked this content
                if content_type == 'post':
                    user_liked = Like.objects.filter(
                        user=request.user, post=content_obj
                    ).exists()
                else:  # reel
                    user_liked = Like.objects.filter(
                        user=request.user, reel=content_obj
                    ).exists()
                logger.info(f"User liked check passed for {content_type} {content_id}")
            except Exception as e:
                logger.error(f"Error checking user like status: {e}")
            
            try:
                # Check if user saved this content
                user_saved = SavedContent.objects.filter(
                    user=request.user,
                    content_type=content_type,
                    content_id=content_id
                ).exists()
                logger.info(f"User saved check passed for {content_type} {content_id}")
            except Exception as e:
                logger.error(f"Error checking user saved status: {e}")

            try:
                # Get user reaction
                if content_type == 'post':
                    rxn = Reaction.objects.filter(user=request.user, post=content_obj).first()
                else:
                    rxn = Reaction.objects.filter(user=request.user, reel=content_obj).first()
                user_reaction = rxn.reaction_type if rxn else None
            except Exception as e:
                logger.error(f"Error checking user reaction: {e}")
        # Reaction breakdown
        reactions = _reaction_summary(content_type, content_obj)
        
        return JsonResponse({
            'success': True,
            'engagement': {
                'likes_count': content_obj.likes_count,
                'comments_count': content_obj.comments_count,
                'shares_count': content_obj.shares_count,
                'saves_count': getattr(content_obj, 'saves_count', 0),
                'user_liked': user_liked,
                'user_saved': user_saved,
                'user_reaction': user_reaction,
                'reactions': reactions
            }
        })
        
    except Exception as e:
        logger.error(f"Error in get_content_engagement: {e}")
        return JsonResponse({
            'success': False, 
            'error': 'An error occurred while processing your request'
        }, status=500)


@login_required
@require_http_methods(["GET"])
def get_comments(request, content_type, content_id):
    """Get comments for specific content with pagination"""
    try:
        if content_type not in ['post', 'reel']:
            return JsonResponse({
                'success': False, 
                'error': 'Invalid content type'
            }, status=400)
        
        # Get the content object
        try:
            if content_type == 'post':
                content_obj = Post.objects.get(id=content_id, is_active=True)
            else:  # reel
                content_obj = Reel.objects.get(id=content_id, is_active=True)
        except (Post.DoesNotExist, Reel.DoesNotExist):
            return JsonResponse({
                'success': False, 
                'error': f'{content_type.title()} not found'
            }, status=404)
        
        # Get comments with pagination
        page = int(request.GET.get('page', 1))
        per_page = int(request.GET.get('per_page', 10))
        
        if content_type == 'post':
            comments_qs = Comment.objects.filter(post_id=content_id, is_active=True, parent_comment__isnull=True)
        else:
            comments_qs = Comment.objects.filter(reel_id=content_id, is_active=True, parent_comment__isnull=True)

        comments = comments_qs.select_related('author').order_by('-created_at')
        
        paginator = Paginator(comments, per_page)
        page_obj = paginator.get_page(page)
        
        comments_data = []
        for comment in page_obj:
            # Get replies
            replies = Comment.objects.filter(parent_comment=comment, is_active=True).select_related('author').order_by('created_at')[:5]
            
            replies_data = []
            for reply in replies:
                replies_data.append({
                    'id': str(reply.id),
                    'content': reply.content,
                    'author': {
                        'username': reply.author.username,
                        'full_name': reply.author.get_full_name(),
                        'profile_picture': reply.author.profile_picture.url if reply.author.profile_picture else None
                    },
                    'created_at': reply.created_at.isoformat()
                })
            
            comments_data.append({
                'id': str(comment.id),
                'content': comment.content,
                'author': {
                    'username': comment.author.username,
                    'full_name': comment.author.get_full_name(),
                    'profile_picture': comment.author.profile_picture.url if comment.author.profile_picture else None
                },
                'created_at': comment.created_at.isoformat(),
                'replies': replies_data,
                'replies_count': Comment.objects.filter(parent_comment=comment, is_active=True).count()
            })
        
        return JsonResponse({
            'success': True,
            'comments': comments_data,
            'pagination': {
                'current_page': page_obj.number,
                'total_pages': paginator.num_pages,
                'has_next': page_obj.has_next(),
                'has_previous': page_obj.has_previous(),
                'total_comments': paginator.count
            }
        })
        
    except Exception as e:
        logger.error(f"Error in get_comments: {e}")
        return JsonResponse({
            'success': False, 
            'error': 'An error occurred while processing your request'
        }, status=500)