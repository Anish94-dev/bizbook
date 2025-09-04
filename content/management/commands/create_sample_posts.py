from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from content.models import Post, HashTag
from business.models import Business
import random
from datetime import datetime, timedelta

User = get_user_model()

class Command(BaseCommand):
    help = 'Create sample posts for the feed'

    def add_arguments(self, parser):
        parser.add_argument(
            '--count',
            type=int,
            default=20,
            help='Number of posts to create'
        )

    def handle(self, *args, **options):
        count = options['count']
        
        # Sample post content
        sample_posts = [
            {
                'content': "Just launched our new product line! 🚀 So excited to share this with everyone. What do you think? #newproduct #business #startup",
                'hashtags': ['newproduct', 'business', 'startup']
            },
            {
                'content': "Had an amazing coffee this morning ☕ Perfect way to start the day! #coffee #morning #goodvibes",
                'hashtags': ['coffee', 'morning', 'goodvibes']
            },
            {
                'content': "Working on something big... Stay tuned! 💪 #comingsoon #innovation #tech",
                'hashtags': ['comingsoon', 'innovation', 'tech']
            },
            {
                'content': "Thank you to all our customers for the amazing support! 🙏 We couldn't do this without you. #grateful #customers #appreciation",
                'hashtags': ['grateful', 'customers', 'appreciation']
            },
            {
                'content': "Behind the scenes at our office today. The team is working hard on the next big update! #teamwork #office #behindthescenes",
                'hashtags': ['teamwork', 'office', 'behindthescenes']
            },
            {
                'content': "Sunday motivation: Success is not final, failure is not fatal. It's the courage to continue that counts! 💪 #motivation #sunday #success",
                'hashtags': ['motivation', 'sunday', 'success']
            },
            {
                'content': "New blog post is live! Check out our thoughts on the future of digital marketing. Link in bio! #blog #digitalmarketing #future",
                'hashtags': ['blog', 'digitalmarketing', 'future']
            },
            {
                'content': "Celebrating 5 years in business! 🎉 Time flies when you're doing what you love. Here's to many more years! #anniversary #milestone #celebration",
                'hashtags': ['anniversary', 'milestone', 'celebration']
            },
            {
                'content': "Learning something new every day. Today it's about sustainable business practices. 🌱 #learning #sustainability #business",
                'hashtags': ['learning', 'sustainability', 'business']
            },
            {
                'content': "Client meeting went amazing today! So grateful for the trust they place in us. 🤝 #clients #trust #business",
                'hashtags': ['clients', 'trust', 'business']
            },
            {
                'content': "Friday feeling! 🎊 What are your weekend plans? We're working on some exciting updates! #friday #weekend #updates",
                'hashtags': ['friday', 'weekend', 'updates']
            },
            {
                'content': "Sharing some insights from our recent market research. The trends are fascinating! 📊 #marketresearch #trends #insights",
                'hashtags': ['marketresearch', 'trends', 'insights']
            },
            {
                'content': "Networking event was incredible tonight! Met so many inspiring entrepreneurs. 🌟 #networking #entrepreneurs #inspiration",
                'hashtags': ['networking', 'entrepreneurs', 'inspiration']
            },
            {
                'content': "Quick tip: Always listen to your customers. Their feedback is gold! 💰 #tip #customers #feedback",
                'hashtags': ['tip', 'customers', 'feedback']
            },
            {
                'content': "Working late but loving every minute of it! Passion drives us forward. 🔥 #passion #hardwork #dedication",
                'hashtags': ['passion', 'hardwork', 'dedication']
            }
        ]
        
        # Get all users
        users = list(User.objects.all())
        if not users:
            self.stdout.write(self.style.ERROR('No users found. Please create some users first.'))
            return
        
        # Get all businesses
        businesses = list(Business.objects.all())
        
        created_count = 0
        
        for i in range(count):
            # Select random user and post content
            user = random.choice(users)
            post_data = random.choice(sample_posts)
            
            # Select random business for business users
            business = None
            if user.user_type == 'business' and businesses:
                business = random.choice([b for b in businesses if b.owner == user])
                if not business and businesses:
                    business = random.choice(businesses)
            
            # Create random date within last 30 days
            days_ago = random.randint(0, 30)
            hours_ago = random.randint(0, 23)
            created_at = datetime.now() - timedelta(days=days_ago, hours=hours_ago)
            
            try:
                # Create post
                post = Post.objects.create(
                    author=user,
                    business=business,
                    content=post_data['content'],
                    post_type='text',
                    privacy='public',
                    likes_count=random.randint(0, 50),
                    comments_count=random.randint(0, 15),
                    shares_count=random.randint(0, 10),
                    views_count=random.randint(50, 500),
                    created_at=created_at
                )
                
                # Add hashtags
                hashtags = []
                for hashtag_name in post_data['hashtags']:
                    hashtag, created = HashTag.objects.get_or_create(
                        name=hashtag_name,
                        defaults={'usage_count': 0}
                    )
                    hashtag.usage_count += 1
                    hashtag.save()
                    hashtags.append(hashtag)
                
                post.hashtags.set(hashtags)
                created_count += 1
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Error creating post {i+1}: {str(e)}')
                )
                continue
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully created {created_count} sample posts!')
        )
