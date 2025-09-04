from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import datetime, timedelta
import random

from business.models import Business, BusinessCategory, BusinessFollower
from content.models import Post, Comment
from interactions.models import Like, Share

User = get_user_model()

class Command(BaseCommand):
    help = 'Create sample data for dashboard testing'

    def add_arguments(self, parser):
        parser.add_argument(
            '--users',
            type=int,
            default=10,
            help='Number of users to create',
        )
        parser.add_argument(
            '--businesses',
            type=int,
            default=5,
            help='Number of businesses to create',
        )
        parser.add_argument(
            '--posts',
            type=int,
            default=20,
            help='Number of posts to create',
        )

    def handle(self, *args, **options):
        self.stdout.write('Creating sample data...')
        
        # Create categories
        categories = [
            'Restaurant', 'Technology', 'Healthcare', 'Education', 
            'Retail', 'Automotive', 'Real Estate', 'Entertainment'
        ]
        
        for cat_name in categories:
            category, created = BusinessCategory.objects.get_or_create(
                name=cat_name,
                defaults={
                    'slug': cat_name.lower().replace(' ', '-'),
                    'description': f'{cat_name} businesses'
                }
            )
            if created:
                self.stdout.write(f'Created category: {cat_name}')

        # Create users
        users = []
        for i in range(options['users']):
            username = f'user{i+1}'
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'email': f'{username}@example.com',
                    'first_name': f'First{i+1}',
                    'last_name': f'Last{i+1}',
                }
            )
            if created:
                user.set_password('password123')
                user.save()
                self.stdout.write(f'Created user: {username}')
            users.append(user)

        # Create businesses
        businesses = []
        business_names = [
            'Tech Solutions Inc', 'Local Restaurant', 'Health Care Plus',
            'Education Center', 'Retail Store', 'Auto Repair Shop',
            'Real Estate Agency', 'Entertainment Hub'
        ]
        
        categories_list = list(BusinessCategory.objects.all())
        
        for i in range(min(options['businesses'], len(business_names))):
            business_name = business_names[i]
            owner = users[i % len(users)]
            category = categories_list[i % len(categories_list)]
            
            business, created = Business.objects.get_or_create(
                name=business_name,
                defaults={
                    'owner': owner,
                    'slug': business_name.lower().replace(' ', '-').replace('.', ''),
                    'category': category,
                    'email': f'contact@{business_name.lower().replace(" ", "").replace(".", "")}.com',
                    'phone': f'+1555{i:03d}{i:04d}',
                    'street_address': f'{100 + i*10} Main Street',
                    'city': 'Sample City',
                    'state': 'Sample State',
                    'postal_code': f'{10000 + i}',
                    'country': 'USA',
                    'description': f'A sample {business_name} for testing purposes.',
                    'verification_status': 'verified',
                    'followers_count': random.randint(10, 1000),
                    'posts_count': random.randint(5, 50),
                    'average_rating': round(random.uniform(3.5, 5.0), 1),
                    'total_reviews': random.randint(5, 100)
                }
            )
            if created:
                self.stdout.write(f'Created business: {business_name}')
            businesses.append(business)

        # Create business followers
        for business in businesses:
            follower_count = random.randint(5, min(15, len(users)))
            followers = random.sample(users, follower_count)
            for follower in followers:
                BusinessFollower.objects.get_or_create(
                    user=follower,
                    business=business
                )

        # Create posts
        post_contents = [
            "Excited to announce our new product launch!",
            "Thanks to all our amazing customers for their support.",
            "Check out our latest blog post about industry trends.",
            "We're hiring! Join our amazing team.",
            "Special offer this week only - don't miss out!",
            "Behind the scenes at our office today.",
            "Customer testimonial: 'Amazing service!'",
            "New location opening soon in downtown.",
            "Featured in local news today!",
            "Team building event was a great success."
        ]
        
        for i in range(options['posts']):
            business = random.choice(businesses)
            content = random.choice(post_contents)
            
            # Create posts with dates in the last 30 days
            created_date = timezone.now() - timedelta(days=random.randint(0, 30))
            
            post, created = Post.objects.get_or_create(
                content=content,
                author=business.owner,
                business=business,
                defaults={
                    'post_type': random.choice(['text', 'image', 'mixed']),
                    'likes_count': random.randint(0, 50),
                    'comments_count': random.randint(0, 20),
                    'shares_count': random.randint(0, 10),
                    'views_count': random.randint(10, 500),
                    'saves_count': random.randint(0, 15),
                    'created_at': created_date,
                }
            )
            
            if created:
                # Update the created_at field manually since it's auto_now_add
                Post.objects.filter(id=post.id).update(created_at=created_date)
                
                # Create some likes for the post
                like_count = random.randint(0, min(10, len(users)))
                likers = random.sample(users, like_count)
                for liker in likers:
                    Like.objects.get_or_create(
                        user=liker,
                        post=post
                    )
                
                # Create some comments
                comment_count = random.randint(0, 5)
                for j in range(comment_count):
                    commenter = random.choice(users)
                    Comment.objects.get_or_create(
                        author=commenter,
                        post=post,
                        content=f"Great post! This is comment {j+1}.",
                        defaults={
                            'likes_count': random.randint(0, 10)
                        }
                    )
                
                self.stdout.write(f'Created post for {business.name}')

    # Notifications disabled in this build

        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully created sample data:\n'
                f'- {len(users)} users\n'
                f'- {len(businesses)} businesses\n'
                f'- {Post.objects.count()} posts\n'
                f'- {Comment.objects.count()} comments\n'
                f'- {Like.objects.count()} likes\n'
                f'- notifications disabled'
            )
        )
