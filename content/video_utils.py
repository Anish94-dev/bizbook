"""
Video processing utilities for Reels
Handles video cropping, thumbnail generation, and optimization
"""
import os
import subprocess
import tempfile
from django.conf import settings
from django.core.files import File
from PIL import Image
import logging

logger = logging.getLogger(__name__)

class VideoProcessor:
    """Video processing class for Reels"""
    
    MAX_DURATION = 15  # seconds
    MAX_CROP_DURATION = 14  # seconds for user cropping
    
    # Flexible thumbnail sizes based on aspect ratio
    THUMBNAIL_SIZES = {
        'portrait': (300, 400),    # 3:4 for portrait videos
        'landscape': (400, 300),   # 4:3 for landscape videos  
        'square': (350, 350)       # 1:1 for square videos
    }
    
    def __init__(self, video_path):
        self.video_path = video_path
        self.ffmpeg_available = self._check_ffmpeg()
    
    def _check_ffmpeg(self):
        """Check if FFmpeg is available"""
        try:
            subprocess.run(['ffmpeg', '-version'], 
                         capture_output=True, check=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            logger.warning("FFmpeg not available. Video processing will be limited.")
            return False
    
    def get_video_info(self):
        """Get video duration and metadata"""
        if not self.ffmpeg_available:
            return {'duration': 0, 'width': 1080, 'height': 1920}
        
        try:
            cmd = [
                'ffprobe', '-v', 'quiet', '-print_format', 'json',
                '-show_format', '-show_streams', self.video_path
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            
            import json
            data = json.loads(result.stdout)
            
            # Get video stream info
            video_stream = next((s for s in data['streams'] if s['codec_type'] == 'video'), {})
            duration = float(data['format'].get('duration', 0))
            width = int(video_stream.get('width', 1080))
            height = int(video_stream.get('height', 1920))
            
            return {
                'duration': duration,
                'width': width,
                'height': height,
                'codec': video_stream.get('codec_name', 'unknown')
            }
        except Exception as e:
            logger.error(f"Error getting video info: {e}")
            return {'duration': 0, 'width': 1080, 'height': 1920}
    
    def crop_video(self, start_time, end_time, output_path, optimize=True):
        """
        Crop video to specified time range with optimization
        Args:
            start_time: Start time in seconds
            end_time: End time in seconds (max 14 seconds from start)
            output_path: Path to save cropped video
            optimize: Whether to apply optimization during cropping
        """
        if not self.ffmpeg_available:
            raise Exception("FFmpeg not available for video processing")
        
        # Ensure duration doesn't exceed limit
        duration = min(end_time - start_time, self.MAX_CROP_DURATION)
        
        # Get video info for optimization
        info = self.get_video_info()
        
        try:
            cmd = [
                'ffmpeg', '-i', self.video_path,
                '-ss', str(start_time),
                '-t', str(duration),
            ]
            
            if optimize:
                # Add optimization parameters
                cmd.extend([
                    '-c:v', 'libx264',
                    '-preset', 'medium',
                    '-crf', '23',
                    '-profile:v', 'high',
                    '-level', '4.1',
                    '-maxrate', '2M',
                    '-bufsize', '4M',
                    '-c:a', 'aac',
                    '-b:a', '128k',
                    '-ac', '2',
                    '-movflags', '+faststart',
                    '-pix_fmt', 'yuv420p',
                    '-vf', self._get_video_filters(info),
                    '-map_metadata', '-1',
                ])
            else:
                # Basic copy without re-encoding
                cmd.extend([
                    '-c:v', 'libx264',
                    '-c:a', 'aac',
                    '-preset', 'fast',
                ])
            
            cmd.extend(['-y', output_path])
            
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            
            # Calculate file size reduction if optimizing
            if optimize and os.path.exists(output_path):
                # Estimate original segment size
                original_size = os.path.getsize(self.video_path)
                original_duration = info.get('duration', duration)
                estimated_original_segment_size = (original_size * duration) / original_duration
                
                optimized_size = os.path.getsize(output_path)
                if estimated_original_segment_size > 0:
                    reduction_percent = ((estimated_original_segment_size - optimized_size) / estimated_original_segment_size) * 100
                    return True, f"Video cropped and optimized successfully to {duration}s. Size reduced by {reduction_percent:.1f}%"
            
            return True, f"Video cropped successfully to {duration}s"
            
        except subprocess.CalledProcessError as e:
            logger.error(f"FFmpeg error: {e.stderr}")
            return False, f"Error cropping video: {e.stderr}"
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            return False, f"Unexpected error: {str(e)}"
    
    def generate_thumbnail(self, time_position=2.0, output_path=None):
        """Generate thumbnail from video at specified time - adapts to video aspect ratio"""
        if not self.ffmpeg_available:
            return None
        
        if output_path is None:
            output_path = self.video_path.replace('.mp4', '_thumb.jpg')
        
        try:
            # Get video info to determine aspect ratio
            info = self.get_video_info()
            width, height = info.get('width', 1080), info.get('height', 1920)
            aspect_ratio = width / height if height > 0 else 1.0
            
            # Determine thumbnail type and size
            if aspect_ratio > 1.3:  # Landscape
                thumbnail_size = self.THUMBNAIL_SIZES['landscape']
                thumbnail_type = 'landscape'
            elif aspect_ratio < 0.8:  # Portrait
                thumbnail_size = self.THUMBNAIL_SIZES['portrait'] 
                thumbnail_type = 'portrait'
            else:  # Square-ish
                thumbnail_size = self.THUMBNAIL_SIZES['square']
                thumbnail_type = 'square'
            
            cmd = [
                'ffmpeg', '-i', self.video_path,
                '-ss', str(time_position),
                '-vframes', '1',
                '-q:v', '2',  # High quality
                '-y',
                output_path
            ]
            
            subprocess.run(cmd, capture_output=True, check=True)
            
            # Resize thumbnail while maintaining aspect ratio
            with Image.open(output_path) as img:
                # Calculate size to fit within bounds while maintaining aspect ratio
                img.thumbnail(thumbnail_size, Image.Resampling.LANCZOS)
                
                # Create a new image with the target size and center the thumbnail
                final_img = Image.new('RGB', thumbnail_size, (0, 0, 0))
                
                # Center the thumbnail
                x_offset = (thumbnail_size[0] - img.width) // 2
                y_offset = (thumbnail_size[1] - img.height) // 2
                final_img.paste(img, (x_offset, y_offset))
                
                final_img.save(output_path, 'JPEG', quality=90)
            
            logger.info(f"Generated {thumbnail_type} thumbnail: {thumbnail_size}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error generating thumbnail: {e}")
            return None
    
    def optimize_for_web(self, output_path, quality_preset='medium'):
        """
        Optimize video for web streaming with advanced compression
        Args:
            output_path: Output file path
            quality_preset: 'high', 'medium', or 'low' quality preset
        """
        if not self.ffmpeg_available:
            return False, "FFmpeg not available"
        
        # Get original video info
        info = self.get_video_info()
        
        # Quality presets
        presets = {
            'high': {'crf': '20', 'preset': 'slow', 'maxrate': '3M', 'bufsize': '6M'},
            'medium': {'crf': '23', 'preset': 'medium', 'maxrate': '2M', 'bufsize': '4M'},
            'low': {'crf': '26', 'preset': 'fast', 'maxrate': '1.5M', 'bufsize': '3M'}
        }
        
        settings = presets.get(quality_preset, presets['medium'])
        
        try:
            # Advanced optimization command
            cmd = [
                'ffmpeg', '-i', self.video_path,
                
                # Video codec and settings
                '-c:v', 'libx264',
                '-profile:v', 'high',
                '-level', '4.1',
                '-preset', settings['preset'],
                '-crf', settings['crf'],
                
                # Rate control for consistent quality
                '-maxrate', settings['maxrate'],
                '-bufsize', settings['bufsize'],
                
                # Audio optimization
                '-c:a', 'aac',
                '-b:a', '128k',
                '-ac', '2',  # Stereo
                
                # Video filters for optimization
                '-vf', self._get_video_filters(info),
                
                # Web optimization
                '-movflags', '+faststart',
                '-pix_fmt', 'yuv420p',  # Ensure compatibility
                
                # Metadata cleanup
                '-map_metadata', '-1',
                
                '-y', output_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            
            # Check file size reduction
            original_size = os.path.getsize(self.video_path)
            optimized_size = os.path.getsize(output_path)
            reduction_percent = ((original_size - optimized_size) / original_size) * 100
            
            return True, f"Video optimized successfully. Size reduced by {reduction_percent:.1f}%"
            
        except subprocess.CalledProcessError as e:
            return False, f"Optimization failed: {e.stderr}"
    
    def _get_video_filters(self, info):
        """Generate video filter string based on input video properties - flexible aspect ratio"""
        filters = []
        
        # Get original dimensions
        width, height = info.get('width', 1080), info.get('height', 1920)
        aspect_ratio = width / height if height > 0 else 16/9
        
        # Determine if video is landscape or portrait
        is_landscape = aspect_ratio > 1.0
        is_portrait = aspect_ratio < 1.0
        is_square = abs(aspect_ratio - 1.0) < 0.1
        
        # Smart resolution optimization based on content and size
        if width > 1920 or height > 1920:
            # Downscale very large videos while maintaining aspect ratio
            if is_landscape:
                # Landscape: limit width to 1920px
                filters.append('scale=1920:-2:force_original_aspect_ratio=decrease')
            elif is_portrait:
                # Portrait: limit height to 1920px  
                filters.append('scale=-2:1920:force_original_aspect_ratio=decrease')
            else:
                # Square: limit to 1080x1080
                filters.append('scale=1080:1080:force_original_aspect_ratio=decrease')
                
        elif width < 480 or height < 480:
            # Upscale very small videos
            if is_landscape:
                filters.append('scale=854:480:force_original_aspect_ratio=increase')
            elif is_portrait:
                filters.append('scale=480:854:force_original_aspect_ratio=increase')
            else:
                filters.append('scale=480:480:force_original_aspect_ratio=increase')
        
        # Apply light noise reduction for better compression (regardless of orientation)
        filters.append('hqdn3d=2:1:2:1')
        
        # Slight sharpening to compensate for compression
        filters.append('unsharp=5:5:0.8:3:3:0.4')
        
        return ','.join(filters) if filters else 'null'
    
    def auto_optimize(self, output_path):
        """
        Automatically choose best optimization settings based on video properties
        Supports all aspect ratios (landscape, portrait, square)
        """
        info = self.get_video_info()
        file_size = os.path.getsize(self.video_path)
        duration = info.get('duration', 0)
        width, height = info.get('width', 1080), info.get('height', 1920)
        aspect_ratio = width / height if height > 0 else 1.0
        
        # Calculate bitrate (bits per second)
        bitrate = (file_size * 8) / duration if duration > 0 else 0
        
        # Determine video orientation for logging
        if aspect_ratio > 1.3:
            orientation = 'landscape'
        elif aspect_ratio < 0.8:
            orientation = 'portrait'
        else:
            orientation = 'square'
        
        # Choose quality preset based on original video properties
        # More aggressive compression for larger files and higher bitrates
        if file_size > 100 * 1024 * 1024:  # > 100MB - very large
            quality_preset = 'low'
        elif file_size > 50 * 1024 * 1024:  # > 50MB - large
            quality_preset = 'medium'
        elif bitrate > 8000000:  # > 8 Mbps - high bitrate
            quality_preset = 'medium'
        elif bitrate > 4000000:  # > 4 Mbps - medium bitrate
            quality_preset = 'medium'
        elif bitrate > 2000000:  # > 2 Mbps - standard bitrate
            quality_preset = 'high'
        else:  # < 2 Mbps - already compressed
            quality_preset = 'high'  # Light compression to preserve quality
        
        logger.info(f"Auto-optimization: {orientation} video ({width}x{height}), "
                   f"Original bitrate: {bitrate/1000000:.1f} Mbps, "
                   f"File size: {file_size/1024/1024:.1f} MB, Using {quality_preset} preset")
        
        return self.optimize_for_web(output_path, quality_preset)
    
    def get_compression_stats(self, original_path, compressed_path):
        """Get detailed compression statistics"""
        try:
            original_size = os.path.getsize(original_path)
            compressed_size = os.path.getsize(compressed_path)
            
            reduction_bytes = original_size - compressed_size
            reduction_percent = (reduction_bytes / original_size) * 100
            compression_ratio = original_size / compressed_size
            
            return {
                'original_size_mb': original_size / (1024 * 1024),
                'compressed_size_mb': compressed_size / (1024 * 1024),
                'reduction_mb': reduction_bytes / (1024 * 1024),
                'reduction_percent': reduction_percent,
                'compression_ratio': compression_ratio
            }
        except Exception as e:
            logger.error(f"Error calculating compression stats: {e}")
            return None
    
    def create_adaptive_bitrate_versions(self, output_dir):
        """Create multiple quality versions for adaptive streaming - supports all aspect ratios"""
        if not self.ffmpeg_available:
            return False, "FFmpeg not available"
        
        # Get original video info to determine aspect ratio
        info = self.get_video_info()
        width, height = info.get('width', 1080), info.get('height', 1920)
        aspect_ratio = width / height if height > 0 else 16/9
        
        # Define quality versions based on aspect ratio
        if aspect_ratio > 1.5:  # Landscape
            versions = [
                {'name': '1080p', 'scale': '1920:1080', 'bitrate': '3000k'},
                {'name': '720p', 'scale': '1280:720', 'bitrate': '1500k'},
                {'name': '480p', 'scale': '854:480', 'bitrate': '800k'}
            ]
        elif aspect_ratio < 0.7:  # Portrait
            versions = [
                {'name': '1080p', 'scale': '1080:1920', 'bitrate': '3000k'},
                {'name': '720p', 'scale': '720:1280', 'bitrate': '1500k'},
                {'name': '480p', 'scale': '480:854', 'bitrate': '800k'}
            ]
        else:  # Square or close to square
            versions = [
                {'name': '1080p', 'scale': '1080:1080', 'bitrate': '2500k'},
                {'name': '720p', 'scale': '720:720', 'bitrate': '1200k'},
                {'name': '480p', 'scale': '480:480', 'bitrate': '600k'}
            ]
        
        created_versions = []
        
        for version in versions:
            output_path = os.path.join(output_dir, f"video_{version['name']}.mp4")
            
            try:
                cmd = [
                    'ffmpeg', '-i', self.video_path,
                    '-c:v', 'libx264',
                    '-preset', 'fast',
                    '-b:v', version['bitrate'],
                    '-maxrate', version['bitrate'],
                    '-bufsize', str(int(version['bitrate'][:-1]) * 2) + 'k',
                    '-vf', f"scale={version['scale']}:force_original_aspect_ratio=decrease",
                    '-c:a', 'aac',
                    '-b:a', '96k',
                    '-movflags', '+faststart',
                    '-y', output_path
                ]
                
                subprocess.run(cmd, capture_output=True, check=True)
                created_versions.append({
                    'quality': version['name'],
                    'path': output_path,
                    'bitrate': version['bitrate'],
                    'dimensions': version['scale']
                })
                
            except subprocess.CalledProcessError:
                continue
        
        return True, created_versions


def process_reel_video(video_file, start_time=None, end_time=None):
    """
    Main function to process uploaded reel video
    Args:
        video_file: Django uploaded file
        start_time: Crop start time (optional)
        end_time: Crop end time (optional)
    Returns:
        dict with processing results
    """
    
    # Save uploaded file temporarily
    with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as temp_file:
        for chunk in video_file.chunks():
            temp_file.write(chunk)
        temp_path = temp_file.name
    
    try:
        processor = VideoProcessor(temp_path)
        video_info = processor.get_video_info()
        
        # Check if video needs cropping
        needs_cropping = video_info['duration'] > VideoProcessor.MAX_DURATION
        
        if needs_cropping and start_time is not None and end_time is not None:
            # User provided crop times
            output_path = temp_path.replace('.mp4', '_cropped.mp4')
            success, message = processor.crop_video(start_time, end_time, output_path)
            
            if success:
                # Generate thumbnail
                thumbnail_path = processor.generate_thumbnail(start_time + 1)
                
                return {
                    'success': True,
                    'video_path': output_path,
                    'thumbnail_path': thumbnail_path,
                    'duration': min(end_time - start_time, VideoProcessor.MAX_CROP_DURATION),
                    'original_duration': video_info['duration'],
                    'width': video_info['width'],
                    'height': video_info['height'],
                    'needs_cropping': False,
                    'message': message
                }
            else:
                return {
                    'success': False,
                    'needs_cropping': True,
                    'original_duration': video_info['duration'],
                    'message': message
                }
        
        elif needs_cropping:
            # Video too long, needs user cropping
            return {
                'success': False,
                'needs_cropping': True,
                'original_duration': video_info['duration'],
                'width': video_info['width'],
                'height': video_info['height'],
                'max_duration': VideoProcessor.MAX_DURATION,
                'video_path': temp_path,
                'message': f'Video is {video_info["duration"]:.1f}s long. Please crop to {VideoProcessor.MAX_DURATION}s or less.'
            }
        
        else:
            # Video is within limits, automatically optimize for web
            output_path = temp_path.replace('.mp4', '_optimized.mp4')
            success, message = processor.auto_optimize(output_path)
            
            if success:
                thumbnail_path = processor.generate_thumbnail()
                
                # Get compression stats
                stats = processor.get_compression_stats(temp_path, output_path)
                
                result = {
                    'success': True,
                    'video_path': output_path,
                    'thumbnail_path': thumbnail_path,
                    'duration': video_info['duration'],
                    'width': video_info['width'],
                    'height': video_info['height'],
                    'needs_cropping': False,
                    'message': message
                }
                
                if stats:
                    result['compression_stats'] = stats
                
                return result
            else:
                # If optimization fails, use original video
                logger.warning(f"Optimization failed: {message}. Using original video.")
                thumbnail_path = processor.generate_thumbnail()
                
                return {
                    'success': True,
                    'video_path': temp_path,
                    'thumbnail_path': thumbnail_path,
                    'duration': video_info['duration'],
                    'width': video_info['width'],
                    'height': video_info['height'],
                    'needs_cropping': False,
                    'message': 'Video uploaded successfully (optimization skipped)'
                }
    
    finally:
        # Cleanup temp file
        if os.path.exists(temp_path):
            os.unlink(temp_path)


# Utility functions
def format_file_size(bytes_size):
    """Format file size in human readable format"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_size < 1024.0:
            return f"{bytes_size:.1f} {unit}"
        bytes_size /= 1024.0
    return f"{bytes_size:.1f} TB"

def seconds_to_mmss(seconds):
    """Convert seconds to MM:SS format"""
    minutes = int(seconds // 60)
    seconds = int(seconds % 60)
    return f"{minutes:02d}:{seconds:02d}"

def mmss_to_seconds(time_str):
    """Convert MM:SS format to seconds"""
    try:
        parts = time_str.split(':')
        return int(parts[0]) * 60 + int(parts[1])
    except:
        return 0
