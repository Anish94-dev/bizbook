from django import forms
from django.core.exceptions import ValidationError
from .models import Reel, HashTag
from .video_utils import VideoProcessor, process_reel_video
import tempfile

class ReelUploadForm(forms.ModelForm):
    """Form for uploading new reels with video processing"""
    
    # Additional fields for video cropping
    crop_start_time = forms.FloatField(
        required=False,
        widget=forms.HiddenInput(),
        help_text="Start time for video crop in seconds"
    )
    crop_end_time = forms.FloatField(
        required=False,
        widget=forms.HiddenInput(),
        help_text="End time for video crop in seconds"
    )
    
    # Hashtags as comma-separated text
    hashtags_text = forms.CharField(
        max_length=500,
        required=False,
        widget=forms.TextInput(attrs={
            'placeholder': 'Add hashtags separated by commas (e.g., #business, #marketing)',
            'class': 'w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-500'
        }),
        help_text="Hashtags to make your reel discoverable"
    )
    
    class Meta:
        model = Reel
        fields = [
            'title', 'description', 'video_file', 'location',
            'crop_start_time', 'crop_end_time', 'hashtags_text'
        ]
        
        widgets = {
            'title': forms.TextInput(attrs={
                'placeholder': 'Give your reel a catchy title',
                'class': 'w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-500',
                'maxlength': '200'
            }),
            'description': forms.Textarea(attrs={
                'placeholder': 'Describe your reel... #hashtags #business',
                'rows': 4,
                'class': 'w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-500',
                'maxlength': '2000'
            }),
            'location': forms.TextInput(attrs={
                'placeholder': 'Add location (optional)',
                'class': 'w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-500'
            }),
            'video_file': forms.FileInput(attrs={
                'accept': 'video/mp4,video/mov,video/avi,video/webm',
                'class': 'block w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-semibold file:bg-indigo-50 file:text-indigo-700 hover:file:bg-indigo-100',
                'id': 'reel-video-input'
            }),
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        self.business = kwargs.pop('business', None)
        super().__init__(*args, **kwargs)
        
        # Make title required
        self.fields['title'].required = True
        self.fields['video_file'].required = True
    
    def clean_video_file(self):
        """Validate uploaded video file"""
        video_file = self.cleaned_data.get('video_file')
        
        if not video_file:
            raise ValidationError("Please select a video file")
        
        # Check file size (max 100MB)
        if video_file.size > 100 * 1024 * 1024:  # 100MB
            raise ValidationError("Video file too large. Maximum size is 100MB.")
        
        # Check file extension
        allowed_extensions = ['.mp4', '.mov', '.avi', '.webm']
        file_extension = video_file.name.lower().split('.')[-1]
        if f'.{file_extension}' not in allowed_extensions:
            raise ValidationError(f"Unsupported file type. Please use: {', '.join(allowed_extensions)}")
        
        return video_file
    
    def clean_hashtags_text(self):
        """Process hashtags text into individual hashtags"""
        hashtags_text = self.cleaned_data.get('hashtags_text', '')
        
        if not hashtags_text:
            return []
        
        # Extract hashtags (with or without # symbol)
        hashtags = []
        for tag in hashtags_text.split(','):
            tag = tag.strip()
            if tag:
                # Remove # if present and clean
                tag = tag.lstrip('#').lower()
                if tag and tag not in hashtags:  # Avoid duplicates
                    hashtags.append(tag)
        
        # Limit to 10 hashtags
        if len(hashtags) > 10:
            raise ValidationError("Maximum 10 hashtags allowed")
        
        return hashtags
    
    def clean(self):
        """Cross-field validation"""
        cleaned_data = super().clean()
        crop_start = cleaned_data.get('crop_start_time')
        crop_end = cleaned_data.get('crop_end_time')
        
        if crop_start is not None and crop_end is not None:
            if crop_end <= crop_start:
                raise ValidationError("Crop end time must be after start time")
            
            if (crop_end - crop_start) > 14:
                raise ValidationError("Cropped video cannot be longer than 14 seconds")
        
        return cleaned_data
    
    def save(self, commit=True):
        """Save reel with video processing"""
        reel = super().save(commit=False)
        
        # Set author
        if self.user:
            reel.author = self.user
        
        # Set business if user is business owner
        if self.business:
            reel.business = self.business
        
        # Store compression stats
        self.compression_stats = None
        
        # Process video if file was uploaded
        if self.cleaned_data.get('video_file'):
            video_result = self.process_video()
            
            if not video_result.get('success'):
                raise ValidationError(video_result.get('message', 'Video processing failed'))
            
            # Update reel with processed video data
            reel.duration = video_result.get('duration', 0)
            reel.original_duration = video_result.get('original_duration')
            reel.width = video_result.get('width', 1080)
            reel.height = video_result.get('height', 1920)
            reel.crop_start_time = self.cleaned_data.get('crop_start_time')
            reel.crop_end_time = self.cleaned_data.get('crop_end_time')
            reel.processing_status = 'completed'
            
            # Update video file with processed version if available
            if video_result.get('video_path'):
                from django.core.files import File
                import os
                processed_video_path = video_result['video_path']
                
                # Save the processed video file to the model
                try:
                    with open(processed_video_path, 'rb') as f:
                        video_name = f"reel_{reel.title.replace(' ', '_')}_{reel.duration}s.mp4"
                        reel.video_file.save(video_name, File(f), save=False)
                    
                    # Clean up temporary processed file
                    os.unlink(processed_video_path)
                except (OSError, IOError):
                    # If processed file handling fails, keep the original
                    pass
            
            # Store compression stats for later use
            self.compression_stats = video_result.get('compression_stats')
        
        if commit:
            reel.save()
            
            # Handle hashtags
            hashtags_list = self.cleaned_data.get('hashtags_text', [])
            for tag_name in hashtags_list:
                hashtag, created = HashTag.objects.get_or_create(name=tag_name)
                if created or not hashtag.is_trending:
                    hashtag.usage_count += 1
                    hashtag.save()
                reel.hashtags.add(hashtag)
            
            self.save_m2m()
        
        return reel
    
    def process_video(self):
        """Process the uploaded video"""
        video_file = self.cleaned_data['video_file']
        crop_start = self.cleaned_data.get('crop_start_time')
        crop_end = self.cleaned_data.get('crop_end_time')
        
        return process_reel_video(video_file, crop_start, crop_end)


class ReelCropForm(forms.Form):
    """Form for video cropping interface"""
    
    video_file = forms.FileField(
        widget=forms.HiddenInput()
    )
    
    crop_start_time = forms.FloatField(
        min_value=0,
        widget=forms.NumberInput(attrs={
            'step': '0.1',
            'class': 'w-20 px-2 py-1 border border-gray-300 rounded text-center',
            'id': 'crop-start-input'
        })
    )
    
    crop_end_time = forms.FloatField(
        min_value=0.1,
        widget=forms.NumberInput(attrs={
            'step': '0.1',
            'class': 'w-20 px-2 py-1 border border-gray-300 rounded text-center',
            'id': 'crop-end-input'
        })
    )
    
    title = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={
            'placeholder': 'Reel title',
            'class': 'w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-500'
        })
    )
    
    description = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'rows': 3,
            'placeholder': 'Add description and hashtags...',
            'class': 'w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-1 focus:ring-indigo-500'
        })
    )
    
    def clean(self):
        cleaned_data = super().clean()
        start_time = cleaned_data.get('crop_start_time')
        end_time = cleaned_data.get('crop_end_time')
        
        if start_time is not None and end_time is not None:
            if end_time <= start_time:
                raise ValidationError("End time must be after start time")
            
            duration = end_time - start_time
            if duration > 14:
                raise ValidationError("Cropped video cannot exceed 14 seconds")
        
        return cleaned_data
