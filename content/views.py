from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from django.db import transaction
import json

from .models import Post, PostMedia, HashTag, Reel
from business.models import Business
from interactions.models import Like, Comment, Share
from accounts.models import UserActivity


@login_required
@require_POST
def create_post(request):
    """Create a new post with comprehensive tracking and validation"""
    try:
        with transaction.atomic():
            content = request.POST.get('content', '').strip()
            privacy = request.POST.get('privacy', 'public')
            
            # Content validation
            media_files = request.FILES.getlist('media')
            if not content and not media_files:
                return JsonResponse({
                    'success': False, 
                    'error': 'Post content or media is required'
                })
            
            # Content length validation
            if len(content) > 5000:
                return JsonResponse({
                    'success': False, 
                    'error': 'Post content is too long (maximum 5000 characters)'
                })
            
            # Get user's business if they are a business user
            business = None
            if request.user.user_type == 'business':
                try:
                    business = Business.objects.get(owner=request.user)
                except Business.DoesNotExist:
                    pass
            
            # Determine post type
            post_type = 'text'
            if media_files:
                if any(f.content_type.startswith('image/') for f in media_files):
                    post_type = 'image'
                elif any(f.content_type.startswith('video/') for f in media_files):
                    post_type = 'video'
                else:
                    post_type = 'mixed'
            
            # Create the post
            post = Post.objects.create(
                author=request.user,
                business=business,
                content=content,
                privacy=privacy,
                post_type=post_type
            )
            
            # Handle media files with validation
            media_count = 0
            for media_file in media_files:
                if media_count >= 10:  # Limit to 10 media files per post
                    break
                
                # File size validation (10MB limit)
                if media_file.size > 10 * 1024 * 1024:
                    continue
                
                # File type validation
                allowed_types = [
                    'image/jpeg', 'image/png', 'image/gif', 'image/webp',
                    'video/mp4', 'video/webm', 'video/quicktime'
                ]
                if media_file.content_type not in allowed_types:
                    continue
                
                media_type = 'image' if media_file.content_type.startswith('image/') else 'video'
                PostMedia.objects.create(
                    post=post,
                    media_type=media_type,
                    file=media_file,
                    order=media_count
                )
                media_count += 1
            
            # Extract and create hashtags
            hashtags = []
            words = content.split()
            hashtag_count = 0
            for word in words:
                if word.startswith('#') and len(word) > 1 and hashtag_count < 30:
                    hashtag_name = word[1:].lower().replace('#', '')[:50]  # Clean and limit length
                    if hashtag_name.isalnum() or '_' in hashtag_name:  # Allow alphanumeric and underscore
                        hashtag, created = HashTag.objects.get_or_create(
                            name=hashtag_name,
                            defaults={'usage_count': 0}
                        )
                        if hashtag not in post.hashtags.all():
                            hashtags.append(hashtag)
                            hashtag.usage_count += 1
                            hashtag.save(update_fields=['usage_count'])
                            hashtag_count += 1
            
            post.hashtags.set(hashtags)
            
            # Update user post count
            request.user.posts_count += 1
            request.user.save(update_fields=['posts_count'])
            
            # Track activity
            if hasattr(request, 'user_session'):
                UserActivity.objects.create(
                    user=request.user,
                    session=request.user_session,
                    activity_type='post_create',
                    description='Created a new post',
                    related_object_type='post',
                    related_object_id=str(post.id),
                    metadata={
                        'post_type': post_type,
                        'media_count': media_count,
                        'hashtag_count': len(hashtags),
                        'content_length': len(content),
                        'privacy': privacy,
                    },
                    ip_address=get_client_ip(request)
                )
            
            return JsonResponse({
                'success': True,
                'message': 'Post created successfully',
                'post_id': str(post.id),
                'media_count': media_count,
                'hashtag_count': len(hashtags)
            })
            
    except Exception as e:
        return JsonResponse({
            'success': False, 
            'error': f'An error occurred: {str(e)}'
        })


def post_detail(request, post_id):
    """View a single post with analytics tracking"""
    try:
        post = Post.objects.select_related('author', 'business').prefetch_related(
            'hashtags', 'media_files', 'comments__author', 'likes__user'
        ).get(id=post_id, is_active=True)
        
        # Check privacy permissions (allow public access to public posts)
        can_view = False
        if post.privacy == 'public':
            can_view = True
        elif request.user.is_authenticated:
            if post.privacy == 'private':
                can_view = (post.author == request.user)
            elif post.privacy == 'followers':
                if post.author == request.user:
                    can_view = True
                else:
                    # Check if user follows the author
                    from interactions.models import Follow
                    can_view = Follow.objects.filter(
                        follower=request.user, following=post.author
                    ).exists()
        else:
            can_view = False

        if not can_view:
            # If not authenticated, send to login with return
            if not request.user.is_authenticated:
                return redirect(f"{reverse('accounts:login')}?next={request.path}")
            # Authenticated but unauthorized
            return redirect('accounts:feed')
        
        # Track view activity
        if request.user.is_authenticated and hasattr(request, 'user_session') and post.author != request.user:
            UserActivity.objects.create(
                user=request.user,
                session=request.user_session,
                activity_type='post_view',
                description='Viewed a post',
                related_object_type='post',
                related_object_id=str(post.id),
                metadata={
                    'author_id': post.author.id,
                    'post_type': post.post_type,
                },
                ip_address=get_client_ip(request)
            )
            
            # Update post views
            post.views_count += 1
            post.save(update_fields=['views_count'])
        
        return render(request, 'content/post_detail.html', {'post': post})
        
    except Post.DoesNotExist:
        return redirect('accounts:feed')


@login_required
@require_POST
def like_content(request):
    """Enhanced like system for posts and reels with analytics"""
    try:
        content_type = request.POST.get('type')  # 'post' or 'reel'
        content_id = request.POST.get('id')
        
        if content_type not in ['post', 'reel']:
            return JsonResponse({'success': False, 'error': 'Invalid content type'})
        
        # Get the content object
        if content_type == 'post':
            try:
                content_obj = Post.objects.get(id=content_id, is_active=True)
                like_filter = {'post': content_obj}
            except Post.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'Post not found'})
        else:  # reel
            try:
                content_obj = Reel.objects.get(id=content_id, is_active=True)
                like_filter = {'reel': content_obj}
            except Reel.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'Reel not found'})
        
        # Check if user already liked this content
        existing_like = Like.objects.filter(
            user=request.user,
            **like_filter
        ).first()
        
        with transaction.atomic():
            if existing_like:
                # Unlike
                existing_like.delete()
                liked = False
                action = 'unliked'
            else:
                # Like
                like_data = {
                    'user': request.user,
                    'ip_address': get_client_ip(request),
                    'user_agent': request.META.get('HTTP_USER_AGENT', ''),
                }
                like_data.update(like_filter)
                
                if hasattr(request, 'user_session'):
                    like_data['session'] = request.user_session
                
                Like.objects.create(**like_data)
                liked = True
                action = 'liked'
            
            # Track activity
            if hasattr(request, 'user_session'):
                UserActivity.objects.create(
                    user=request.user,
                    session=request.user_session,
                    activity_type='post_like' if content_type == 'post' else 'reel_like',
                    description=f'{action.title()} a {content_type}',
                    related_object_type=content_type,
                    related_object_id=str(content_id),
                    metadata={
                        'action': action,
                        'author_id': content_obj.author.id,
                    },
                    ip_address=get_client_ip(request)
                )
        
        # Get updated like count
        updated_count = content_obj.likes.count()
        
        return JsonResponse({
            'success': True,
            'liked': liked,
            'likes_count': updated_count,
            'message': f'{content_type.title()} {action} successfully'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False, 
            'error': f'An error occurred: {str(e)}'
        })


@login_required
@require_POST
def comment_content(request):
    """Enhanced comment system with threading and analytics"""
    try:
        content_type = request.POST.get('type')  # 'post' or 'reel'
        content_id = request.POST.get('id')
        comment_text = request.POST.get('comment', '').strip()
        parent_id = request.POST.get('parent_id')  # For threaded comments
        
        if not comment_text:
            return JsonResponse({'success': False, 'error': 'Comment text is required'})
        
        if len(comment_text) > 2000:
            return JsonResponse({'success': False, 'error': 'Comment is too long (maximum 2000 characters)'})
        
        if content_type not in ['post', 'reel']:
            return JsonResponse({'success': False, 'error': 'Invalid content type'})
        
        # Get the content object
        if content_type == 'post':
            try:
                content_obj = Post.objects.get(id=content_id, is_active=True)
                comment_filter = {'post': content_obj}
            except Post.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'Post not found'})
        else:  # reel
            try:
                content_obj = Reel.objects.get(id=content_id, is_active=True)
                comment_filter = {'reel': content_obj}
            except Reel.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'Reel not found'})
        
        # Handle parent comment for threading
        parent_comment = None
        if parent_id:
            try:
                parent_comment = Comment.objects.get(id=parent_id)
                # Validate threading depth
                if parent_comment.get_thread_depth() >= 2:  # Max 3 levels (0, 1, 2)
                    return JsonResponse({'success': False, 'error': 'Maximum comment thread depth reached'})
            except Comment.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'Parent comment not found'})
        
        with transaction.atomic():
            # Create comment
            comment_data = {
                'user': request.user,
                'content': comment_text,
                'parent': parent_comment,
                'ip_address': get_client_ip(request),
                'user_agent': request.META.get('HTTP_USER_AGENT', ''),
            }
            comment_data.update(comment_filter)
            
            if hasattr(request, 'user_session'):
                comment_data['session'] = request.user_session
            
            comment = Comment.objects.create(**comment_data)
            
            # Track activity
            if hasattr(request, 'user_session'):
                UserActivity.objects.create(
                    user=request.user,
                    session=request.user_session,
                    activity_type='post_comment' if content_type == 'post' else 'reel_comment',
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
        
        # Get updated comment count
        updated_count = content_obj.comments.count()
        
        return JsonResponse({
            'success': True,
            'message': 'Comment added successfully',
            'comment_id': str(comment.id),
            'comments_count': updated_count,
            'comment': {
                'id': str(comment.id),
                'content': comment.content,
                'author': comment.user.get_full_name(),
                'created_at': comment.created_at.isoformat(),
                'is_reply': bool(parent_comment),
            }
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False, 
            'error': f'An error occurred: {str(e)}'
        })


@login_required
@require_POST
def share_content(request):
    """Enhanced content sharing with analytics"""
    try:
        content_type = request.POST.get('type')  # 'post' or 'reel'
        content_id = request.POST.get('id')
        share_type = request.POST.get('share_type', 'repost')  # repost, quote, story, direct, external
        caption = request.POST.get('caption', '').strip()
        platform = request.POST.get('platform', '')  # For external shares
        
        if content_type not in ['post', 'reel']:
            return JsonResponse({'success': False, 'error': 'Invalid content type'})
        
        # Get the content object
        if content_type == 'post':
            try:
                content_obj = Post.objects.get(id=content_id, is_active=True)
                share_filter = {'post': content_obj}
            except Post.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'Post not found'})
        else:  # reel
            try:
                content_obj = Reel.objects.get(id=content_id, is_active=True)
                share_filter = {'reel': content_obj}
            except Reel.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'Reel not found'})
        
        with transaction.atomic():
            # Create share record
            share_data = {
                'user': request.user,
                'share_type': share_type,
                'caption': caption[:500],  # Limit caption length
                'platform': platform[:50],  # Limit platform length
                'ip_address': get_client_ip(request),
                'user_agent': request.META.get('HTTP_USER_AGENT', ''),
            }
            share_data.update(share_filter)
            
            if hasattr(request, 'user_session'):
                share_data['session'] = request.user_session
            
            share = Share.objects.create(**share_data)
            
            # Track activity
            if hasattr(request, 'user_session'):
                UserActivity.objects.create(
                    user=request.user,
                    session=request.user_session,
                    activity_type='post_share' if content_type == 'post' else 'reel_share',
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
        
        # Get updated share count
        updated_count = content_obj.shares.count()
        
        return JsonResponse({
            'success': True,
            'message': f'{content_type.title()} shared successfully',
            'shares_count': updated_count,
            'share_type': share_type
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False, 
            'error': f'An error occurred: {str(e)}'
        })


def get_client_ip(request):
    """Get the real IP address of the client"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0].strip()
    else:
        ip = request.META.get('REMOTE_ADDR', '127.0.0.1')
    return ip


# CRUD API Endpoints for Posts and Reels

@login_required
def get_post(request, post_id):
    """Get post data for editing"""
    try:
        post = Post.objects.get(id=post_id, author=request.user)
        data = {
            'id': str(post.id),
            'content': post.content,
            'hashtags': [{'name': h.name} for h in post.hashtags.all()],
            'privacy': post.privacy,
        }
        return JsonResponse(data)
    except Post.DoesNotExist:
        return JsonResponse({'error': 'Post not found'}, status=404)


@login_required
def get_reel(request, reel_id):
    """Get reel data for editing"""
    try:
        reel = Reel.objects.get(id=reel_id, author=request.user)
        data = {
            'id': str(reel.id),
            'title': reel.title,
            'hashtags': [{'name': h.name} for h in reel.hashtags.all()],
        }
        return JsonResponse(data)
    except Reel.DoesNotExist:
        return JsonResponse({'error': 'Reel not found'}, status=404)


@login_required
def update_post(request, post_id):
    """Update an existing post"""
    if request.method != 'PUT':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    try:
        post = Post.objects.get(id=post_id, author=request.user)
        
        data = json.loads(request.body)
        content = data.get('content', '').strip()
        hashtags_text = data.get('hashtags_text', '').strip()
        
        if not content:
            return JsonResponse({'success': False, 'message': 'Content is required'})
        
        # Update post content
        post.content = content
        post.save()
        
        # Update hashtags
        if hashtags_text:
            # Parse hashtags
            import re
            hashtag_list = re.split(r'[,\s]+', hashtags_text.lower())
            hashtag_list = [tag.strip().lstrip('#') for tag in hashtag_list if tag.strip()]
            hashtag_list = hashtag_list[:10]  # Limit to 10 hashtags
            
            # Clear existing hashtags and add new ones
            post.hashtags.clear()
            for tag_name in hashtag_list:
                if tag_name:
                    hashtag, created = HashTag.objects.get_or_create(name=tag_name)
                    if created or not hashtag.is_trending:
                        hashtag.usage_count += 1
                        hashtag.save()
                    post.hashtags.add(hashtag)
        else:
            post.hashtags.clear()
        
        return JsonResponse({'success': True, 'message': 'Post updated successfully'})
        
    except Post.DoesNotExist:
        return JsonResponse({'error': 'Post not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@login_required
def update_reel(request, reel_id):
    """Update an existing reel"""
    if request.method != 'PUT':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    try:
        reel = Reel.objects.get(id=reel_id, author=request.user)
        
        data = json.loads(request.body)
        title = data.get('title', '').strip()
        hashtags_text = data.get('hashtags_text', '').strip()
        
        if not title:
            return JsonResponse({'success': False, 'message': 'Title is required'})
        
        # Update reel title
        reel.title = title
        reel.save()
        
        # Update hashtags
        if hashtags_text:
            # Parse hashtags
            import re
            hashtag_list = re.split(r'[,\s]+', hashtags_text.lower())
            hashtag_list = [tag.strip().lstrip('#') for tag in hashtag_list if tag.strip()]
            hashtag_list = hashtag_list[:10]  # Limit to 10 hashtags
            
            # Clear existing hashtags and add new ones
            reel.hashtags.clear()
            for tag_name in hashtag_list:
                if tag_name:
                    hashtag, created = HashTag.objects.get_or_create(name=tag_name)
                    if created or not hashtag.is_trending:
                        hashtag.usage_count += 1
                        hashtag.save()
                    reel.hashtags.add(hashtag)
        else:
            reel.hashtags.clear()
        
        return JsonResponse({'success': True, 'message': 'Reel updated successfully'})
        
    except Reel.DoesNotExist:
        return JsonResponse({'error': 'Reel not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@login_required
def delete_post(request, post_id):
    """Delete a post"""
    if request.method != 'DELETE':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    try:
        post = Post.objects.get(id=post_id, author=request.user)
        post.delete()
        return JsonResponse({'success': True, 'message': 'Post deleted successfully'})
        
    except Post.DoesNotExist:
        return JsonResponse({'error': 'Post not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@login_required
def delete_reel(request, reel_id):
    """Delete a reel"""
    if request.method != 'DELETE':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    try:
        reel = Reel.objects.get(id=reel_id, author=request.user)
        reel.delete()
        return JsonResponse({'success': True, 'message': 'Reel deleted successfully'})
        
    except Reel.DoesNotExist:
        return JsonResponse({'error': 'Reel not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)
