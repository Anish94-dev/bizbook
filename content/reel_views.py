from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.core.paginator import Paginator
from django.db.models import Q
import json
import os
import tempfile

from .models import Reel, HashTag
from .forms import ReelUploadForm, ReelCropForm
from .video_utils import VideoProcessor, process_reel_video
from business.models import Business


@login_required
def crop_reel(request):
    """Video cropping interface for long videos"""
    
    temp_video_data = request.session.get('temp_video_data')
    if not temp_video_data:
        messages.error(request, 'No video to crop. Please upload a video first.')
        return redirect('accounts:feed')
    
    if request.method == 'POST':
        crop_form = ReelCropForm(request.POST, request.FILES)
        
        if crop_form.is_valid():
            # Process cropped video
            video_file = crop_form.cleaned_data['video_file']
            start_time = crop_form.cleaned_data['crop_start_time']
            end_time = crop_form.cleaned_data['crop_end_time']
            
            result = process_reel_video(video_file, start_time, end_time)
            
            if result.get('success'):
                # Create reel with processed video
                user_business = None
                if request.user.user_type == 'business':
                    user_business = Business.objects.filter(owner=request.user).first()

                # Save the processed video file
                from django.core.files import File
                import os
                
                processed_video_path = result['video_path']
                reel = Reel.objects.create(
                    author=request.user,
                    business=user_business,
                    title=crop_form.cleaned_data['title'],
                    description=crop_form.cleaned_data['description'],
                    duration=result['duration'],
                    original_duration=temp_video_data['original_duration'],
                    width=result.get('width', 1080),
                    height=result.get('height', 1920),
                    crop_start_time=start_time,
                    crop_end_time=end_time,
                    processing_status='completed'
                )
                
                # Save the processed video file to the model
                with open(processed_video_path, 'rb') as f:
                    video_name = f"reel_{reel.id}_{start_time}s_{end_time}s.mp4"
                    reel.video_file.save(video_name, File(f), save=True)
                
                # Clean up temporary processed file
                try:
                    os.unlink(processed_video_path)
                except OSError:
                    pass
                
                # Clean up session data
                del request.session['temp_video_data']
                
                messages.success(request, 'Reel created successfully!')
                return redirect('accounts:feed')
            else:
                messages.error(request, result.get('message', 'Error processing video'))
    else:
        crop_form = ReelCropForm()
    
    context = {
        'form': crop_form,
        'video_duration': temp_video_data['original_duration'],
        'max_crop_duration': 14,
    }
    return render(request, 'content/crop_reel.html', context)


def reels_feed(request):
    """Display reels in TikTok-style feed"""
    
    # Get active reels
    reels = Reel.objects.filter(
        is_active=True,
        processing_status='completed'
    ).select_related('author', 'business').prefetch_related('hashtags')
    
    # Filter by hashtag if specified
    hashtag = request.GET.get('hashtag')
    if hashtag:
        reels = reels.filter(hashtags__name=hashtag)
    
    # Order by trending algorithm (simplified)
    reels = reels.order_by('-is_trending', '-created_at')
    
    # Pagination for infinite scroll
    paginator = Paginator(reels, 10)  # 10 reels per page
    page_number = request.GET.get('page')
    reels_page = paginator.get_page(page_number)
    
    # Get trending hashtags
    trending_hashtags = HashTag.objects.filter(
        is_trending=True
    ).order_by('-usage_count')[:10]
    
    context = {
        'reels': reels_page,
        'trending_hashtags': trending_hashtags,
        'current_hashtag': hashtag,
    }
    
    # Return JSON for AJAX requests (infinite scroll)
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        reels_data = []
        for reel in reels_page:
            reels_data.append({
                'id': str(reel.id),
                'title': reel.title,
                'description': reel.description,
                'video_url': reel.video_file.url if reel.video_file else '',
                'thumbnail_url': reel.thumbnail.url if reel.thumbnail else '',
                'author': reel.author.get_full_name(),
                'author_avatar': reel.author.profile_picture.url if reel.author.profile_picture else '',
                'duration': reel.duration,
                'likes_count': reel.likes_count,
                'comments_count': reel.comments_count,
                'shares_count': reel.shares_count,
                'views_count': reel.views_count,
                'created_at': reel.created_at.isoformat(),
                'hashtags': [tag.name for tag in reel.hashtags.all()],
            })
        
        return JsonResponse({
            'reels': reels_data,
            'has_next': reels_page.has_next(),
            'next_page': reels_page.next_page_number() if reels_page.has_next() else None
        })
    
    return render(request, 'content/reels_feed.html', context)


def reel_detail(request, reel_id):
    """Individual reel detail page"""
    
    reel = get_object_or_404(
        Reel.objects.select_related('author', 'business').prefetch_related('hashtags'),
        id=reel_id,
        is_active=True
    )
    
    # Increment view count
    reel.views_count += 1
    reel.save(update_fields=['views_count'])
    
    # Get related reels
    related_reels = Reel.objects.filter(
        Q(hashtags__in=reel.hashtags.all()) | Q(author=reel.author),
        is_active=True
    ).exclude(id=reel.id).distinct()[:6]
    
    # Check if user has liked this reel
    user_liked = False
    if request.user.is_authenticated:
        from interactions.models import Like
        user_liked = Like.objects.filter(user=request.user, reel=reel).exists()
    
    context = {
        'reel': reel,
        'related_reels': related_reels,
        'user_liked': user_liked,
    }
    return render(request, 'content/reel_detail.html', context)


@login_required
@require_http_methods(["POST"])
def reel_like(request, reel_id):
    """Like/unlike a reel via AJAX"""
    
    reel = get_object_or_404(Reel, id=reel_id, is_active=True)
    
    from interactions.models import Like
    like, created = Like.objects.get_or_create(user=request.user, reel=reel)
    
    if not created:
        # Unlike
        like.delete()
        reel.likes_count = max(0, reel.likes_count - 1)
        liked = False
    else:
        # Like
        reel.likes_count += 1
        liked = True
    
    reel.save(update_fields=['likes_count'])
    
    return JsonResponse({
        'liked': liked,
        'likes_count': reel.likes_count
    })


@login_required
def my_reels(request):
    """User's own reels management page"""
    
    reels = Reel.objects.filter(
        author=request.user
    ).order_by('-created_at')
    
    paginator = Paginator(reels, 12)
    page_number = request.GET.get('page')
    reels_page = paginator.get_page(page_number)
    
    context = {
        'reels': reels_page,
    }
    return render(request, 'content/my_reels.html', context)


@login_required
def delete_reel(request, reel_id):
    """Delete user's own reel"""
    
    reel = get_object_or_404(Reel, id=reel_id, author=request.user)
    
    if request.method == 'POST':
        # Delete video files
        if reel.video_file and os.path.exists(reel.video_file.path):
            os.unlink(reel.video_file.path)
        
        if reel.thumbnail and os.path.exists(reel.thumbnail.path):
            os.unlink(reel.thumbnail.path)
        
        reel.delete()
        messages.success(request, 'Reel deleted successfully!')
        return redirect('content:my_reels')
    
    return render(request, 'content/delete_reel.html', {'reel': reel})


@require_http_methods(["POST"])
def video_info_api(request):
    """API endpoint to get video duration and metadata"""
    
    if 'video' not in request.FILES:
        return JsonResponse({'error': 'No video file provided'}, status=400)
    
    video_file = request.FILES['video']
    
    # Save temporarily and get info
    with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as temp_file:
        for chunk in video_file.chunks():
            temp_file.write(chunk)
        temp_path = temp_file.name
    
    try:
        processor = VideoProcessor(temp_path)
        video_info = processor.get_video_info()
        
        return JsonResponse({
            'duration': video_info['duration'],
            'width': video_info['width'],
            'height': video_info['height'],
            'needs_cropping': video_info['duration'] > 15,
            'max_duration': 15,
            'max_crop_duration': 14
        })
    
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
    
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)


@login_required
@require_http_methods(["POST"])
def save_camera_reel(request):
    """Save reel recorded from camera"""
    
    try:
        # Get form data
        title = request.POST.get('title', '').strip()
        hashtags_text = request.POST.get('hashtags_text', '').strip()
        
        if not title:
            return JsonResponse({
                'success': False,
                'message': 'Title is required'
            })
        
        # Get recorded video file
        if 'video_blob' not in request.FILES:
            return JsonResponse({
                'success': False,
                'message': 'No video recorded'
            })
        
        video_file = request.FILES['video_blob']
        
        # Validate file size (max 50MB for 15 second video)
        if video_file.size > 50 * 1024 * 1024:
            return JsonResponse({
                'success': False,
                'message': 'Video file too large. Please try recording again.'
            })
        
        # Process the recorded video
        result = process_reel_video(video_file)
        
        if not result.get('success'):
            return JsonResponse({
                'success': False,
                'message': result.get('message', 'Error processing recorded video')
            })
        
        # Validate duration (must be <= 15 seconds for camera recordings)
        if result.get('duration', 0) > 15:
            return JsonResponse({
                'success': False,
                'message': 'Recorded video is too long. Maximum 15 seconds allowed.'
            })
        
        # Get user's business if they are business owner
        user_business = None
        if request.user.user_type == 'business':
            user_business = Business.objects.filter(owner=request.user).first()
        
        # Create the reel
        reel = Reel.objects.create(
            author=request.user,
            business=user_business,
            title=title,
            description='',  # Empty description for reels
            duration=result['duration'],
            width=result.get('width', 1080),
            height=result.get('height', 1920),
            processing_status='completed',
            is_active=True
        )
        
        # Save the processed video file
        from django.core.files import File
        processed_video_path = result['video_path']
        
        with open(processed_video_path, 'rb') as f:
            video_name = f"camera_reel_{reel.id}_{reel.duration}s.mp4"
            reel.video_file.save(video_name, File(f), save=True)
        
        # Clean up temporary file
        try:
            os.unlink(processed_video_path)
        except OSError:
            pass
        
        # Handle hashtags
        if hashtags_text:
            # Parse hashtags from text
            import re
            # Split by common separators and clean
            hashtag_list = re.split(r'[,\s]+', hashtags_text.lower())
            hashtag_list = [tag.strip().lstrip('#') for tag in hashtag_list if tag.strip()]
            
            # Limit to 10 hashtags
            hashtag_list = hashtag_list[:10]
            
            for tag_name in hashtag_list:
                if tag_name:  # Only process non-empty tags
                    hashtag, created = HashTag.objects.get_or_create(name=tag_name)
                    if created or not hashtag.is_trending:
                        hashtag.usage_count += 1
                        hashtag.save()
                    reel.hashtags.add(hashtag)
        
        return JsonResponse({
            'success': True,
            'message': 'Reel recorded and saved successfully!',
            'reel_id': str(reel.id),
            'redirect_url': '/accounts/feed/'
        })
        
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error saving camera reel: {str(e)}", exc_info=True)
        
        return JsonResponse({
            'success': False,
            'message': f'Error saving recorded video: {str(e)}'
        })
