from django.core.management.base import BaseCommand
from content.models import Reel
from content.video_utils import VideoProcessor
import os


class Command(BaseCommand):
    help = 'Update video dimensions for existing reels'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be updated without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        reels = Reel.objects.filter(
            video_file__isnull=False
        ).exclude(
            video_file=''
        )
        
        self.stdout.write(f"Found {reels.count()} reels to process")
        
        updated = 0
        errors = 0
        
        for reel in reels:
            try:
                # Get the full path to the video file
                video_path = reel.video_file.path
                
                if not os.path.exists(video_path):
                    self.stdout.write(
                        self.style.WARNING(f"Video file not found: {video_path}")
                    )
                    continue
                
                # Get video dimensions
                processor = VideoProcessor(video_path)
                video_info = processor.get_video_info()
                
                old_width = reel.width
                old_height = reel.height
                new_width = video_info['width']
                new_height = video_info['height']
                
                if old_width != new_width or old_height != new_height:
                    if dry_run:
                        self.stdout.write(
                            f"Would update {reel.title}: {old_width}x{old_height} -> {new_width}x{new_height} ({reel.orientation} -> {self.get_orientation(new_width, new_height)})"
                        )
                    else:
                        reel.width = new_width
                        reel.height = new_height
                        reel.save(update_fields=['width', 'height'])
                        
                        self.stdout.write(
                            f"Updated {reel.title}: {old_width}x{old_height} -> {new_width}x{new_height} ({self.get_orientation(new_width, new_height)})"
                        )
                    updated += 1
                else:
                    self.stdout.write(f"No change needed for {reel.title}: {old_width}x{old_height}")
                    
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f"Error processing {reel.title}: {str(e)}")
                )
                errors += 1
        
        if dry_run:
            self.stdout.write(
                self.style.SUCCESS(f"Dry run complete: {updated} reels would be updated, {errors} errors")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(f"Update complete: {updated} reels updated, {errors} errors")
            )
    
    def get_orientation(self, width, height):
        """Get orientation from dimensions"""
        if not width or not height:
            return 'portrait'  # Default
        
        aspect_ratio = width / height
        
        if aspect_ratio > 1.2:
            return 'landscape'
        elif aspect_ratio < 0.8:
            return 'portrait'
        else:
            return 'square'
