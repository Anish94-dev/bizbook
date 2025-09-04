# BIZBOOK - Business Social Platform

A modern, feature-rich business social platform that combines professional networking, advertisement capabilities, and engaging content sharing with TikTok-style reels.

## 🚀 Features

### Core Features
- **User Authentication**: Business owners, regular users, and admin roles
- **Content Management**: Text posts, image posts, video posts, and TikTok-style reels
- **Business Profiles**: Comprehensive business information, verification, reviews
- **Advertisement System**: Targeted ads, campaign management, analytics
- **Social Interactions**: Follow, like, comment, share, save content
- **Direct Messaging**: Real-time messaging between users
- **Search & Discovery**: Advanced search, trending content, hashtags
- **Admin Panel**: Content moderation, user management, analytics

### Technical Stack
- **Backend**: Django 5.1.4 + Django REST Framework
- **Database**: SQLite (development) / PostgreSQL (production)
- **Authentication**: JWT-based authentication
- **Real-time**: Django Channels with Redis
- **Search**: Whoosh search engine
- **Media**: Django media handling with cloud storage support
- **Caching**: Redis for session management and caching

## 📦 Project Structure

```
bizbook_platform/
├── accounts/           # User management and authentication
├── business/          # Business profiles and management
├── content/           # Posts, reels, comments, media
├── advertisements/    # Ad campaigns and management
├── interactions/      # Likes, follows, messages, notifications
├── bizbook_platform/  # Main project settings
├── static/            # Static files (CSS, JS, images)
├── media/            # User uploaded media files
├── templates/        # HTML templates
└── logs/             # Application logs
```

## 🛠 Installation & Setup

### Prerequisites
- Python 3.10+
- pip
- Virtual environment

### Step-by-Step Setup

1. **Clone the repository and navigate to project directory**
   ```bash
   cd "/home/anish/Documents/bizbook project"
   ```

2. **Activate virtual environment**
   ```bash
   source my_env/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Environment Configuration**
   - Copy `.env.example` to `.env` (already created)
   - Update environment variables as needed

5. **Database Setup**
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

6. **Create Superuser**
   ```bash
   python manage.py createsuperuser
   ```
   Or use the pre-created admin account:
   - Username: `admin`
   - Email: `admin@bizbook.com` 
   - Password: `admin123`

7. **Collect Static Files (for production)**
   ```bash
   python manage.py collectstatic
   ```

8. **Run Development Server**
   ```bash
   python manage.py runserver
   ```

   The application will be available at:
   - Main API: `http://127.0.0.1:8000/api/`
   - Admin Panel: `http://127.0.0.1:8000/admin/`
   - Debug Toolbar: Available in development mode

## 🚀 Running the Application

### Development Mode
```bash
# Activate virtual environment
source my_env/bin/activate

# Run the development server
python manage.py runserver

# Run with custom host/port
python manage.py runserver 0.0.0.0:8000
```

### Production Mode
```bash
# Set environment variables
export DEBUG=False
export ALLOWED_HOSTS=yourdomain.com

# Use Gunicorn for production
gunicorn bizbook_platform.wsgi:application --bind 0.0.0.0:8000
```

## 📱 API Endpoints

### Main Endpoints
- `/api/` - API home with endpoint information
- `/api/v1/accounts/` - User management
- `/api/v1/content/` - Posts and reels
- `/api/v1/business/` - Business profiles
- `/api/v1/advertisements/` - Advertisement management  
- `/api/v1/interactions/` - Social interactions
- `/admin/` - Django admin interface

### Authentication
The API uses JWT token authentication. Include the token in headers:
```
Authorization: Bearer <your-jwt-token>
```

## 🎯 Key Models

### User Management
- **User**: Custom user model with business/regular user types
- **UserProfile**: Extended profile information
- **UserSettings**: User preferences and settings

### Business Features
- **Business**: Business profile information
- **BusinessCategory**: Business categorization
- **BusinessReview**: Customer reviews and ratings
- **Service**: Business services/products

### Content System
- **Post**: Text, image, and video posts
- **Reel**: TikTok-style short videos
- **Comment**: Nested commenting system
- **HashTag**: Content tagging and discovery

### Advertisement System
- **AdCampaign**: Advertisement campaigns
- **Advertisement**: Individual ads
- **AdInteraction**: User interaction tracking

### Social Interactions
- **Follow**: User following system
- **Like**: Content liking system
- **Message**: Direct messaging
- **Notification**: User notifications

## 🔧 Configuration

### Environment Variables (.env)
```
SECRET_KEY=your-secret-key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
DB_ENGINE=django.db.backends.sqlite3
DB_NAME=db.sqlite3
```

### Database Configuration
- **Development**: SQLite (default)
- **Production**: PostgreSQL (recommended)

### Redis Configuration (Optional)
- **Caching**: Redis for improved performance
- **Channels**: Real-time messaging support

## 🚨 Important Notes

### Security
- Change the default `SECRET_KEY` in production
- Set `DEBUG=False` in production
- Configure proper `ALLOWED_HOSTS`
- Use environment variables for sensitive data

### Performance
- Enable Redis caching for production
- Configure proper database indexing
- Use CDN for media files in production
- Implement proper logging and monitoring

### Media Files
- Development: Local file storage
- Production: Recommended to use cloud storage (AWS S3, etc.)

## 📊 Admin Features

### User Management
- User registration and verification
- Business profile management
- Content moderation tools

### Analytics
- User engagement metrics
- Content performance tracking
- Advertisement analytics
- Revenue tracking

## 🔮 Future Enhancements

- Mobile app development (React Native/Flutter)
- AI-powered content recommendations
- Advanced video editing tools
- Augmented Reality (AR) filters
- Voice/audio content support
- Multi-language support
- Advanced analytics dashboard

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is private and confidential. All rights reserved.

## 📞 Support

For support and questions:
- Create an issue in the repository
- Contact the development team
- Check the documentation

---

**BIZBOOK** - Connecting Businesses, Creating Opportunities 🚀
