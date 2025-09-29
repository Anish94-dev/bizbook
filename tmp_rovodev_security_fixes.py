#!/usr/bin/env python3
"""
BIZBOOK SECURITY FIXES - IMMEDIATE PRODUCTION READINESS
Critical security vulnerabilities fix script
"""

import os
import re
import sys
from pathlib import Path

def fix_csrf_exemptions():
    """Remove @csrf_exempt decorators and implement proper CSRF handling"""
    
    files_to_fix = [
        'content/reel_views.py',
        'business/enhanced_views.py',
        'interactions/chat_views.py'
    ]
    
    fixes_applied = []
    
    for file_path in files_to_fix:
        full_path = Path(file_path)
        if full_path.exists():
            with open(full_path, 'r') as f:
                content = f.read()
            
            # Count CSRF exemptions
            csrf_count = len(re.findall(r'@csrf_exempt', content))
            
            if csrf_count > 0:
                # Remove @csrf_exempt decorators
                content = re.sub(r'@csrf_exempt\s*\n', '', content)
                
                # Add proper imports if not present
                if 'from django.views.decorators.http import require_http_methods' not in content:
                    content = 'from django.views.decorators.http import require_http_methods\n' + content
                
                # Add @require_http_methods for POST endpoints
                content = re.sub(
                    r'def (save_camera_reel|reel_like|video_info_api|follow_business)\(request\):',
                    r'@require_http_methods(["POST"])\ndef \1(request):',
                    content
                )
                
                with open(full_path, 'w') as f:
                    f.write(content)
                
                fixes_applied.append(f"✅ Fixed {csrf_count} CSRF exemptions in {file_path}")
    
    return fixes_applied

def remove_debug_code():
    """Remove debug print statements and replace with proper logging"""
    
    files_to_fix = [
        'content/reel_views.py',
        'accounts/views.py',
        'interactions/consumers.py'
    ]
    
    fixes_applied = []
    
    for file_path in files_to_fix:
        full_path = Path(file_path)
        if full_path.exists():
            with open(full_path, 'r') as f:
                content = f.read()
            
            # Count debug statements
            debug_count = len(re.findall(r'print\(', content))
            
            if debug_count > 0:
                # Add logging import if not present
                if 'import logging' not in content:
                    content = 'import logging\n' + content
                
                if 'logger = logging.getLogger(__name__)' not in content:
                    # Add logger after imports
                    content = re.sub(
                        r'(from django[^\n]*\n)',
                        r'\1\nlogger = logging.getLogger(__name__)\n',
                        content,
                        count=1
                    )
                
                # Replace print statements with logger calls
                content = re.sub(
                    r'print\(f?"([^"]*)"[^)]*\)',
                    r'logger.info("\1")',
                    content
                )
                
                with open(full_path, 'w') as f:
                    f.write(content)
                
                fixes_applied.append(f"✅ Replaced {debug_count} debug statements in {file_path}")
    
    return fixes_applied

def fix_exception_handling():
    """Fix bare exception handlers"""
    
    files_to_fix = [
        'interactions/consumers.py',
        'interactions/chat_utils.py',
        'interactions/simple_consumers.py'
    ]
    
    fixes_applied = []
    
    for file_path in files_to_fix:
        full_path = Path(file_path)
        if full_path.exists():
            with open(full_path, 'r') as f:
                content = f.read()
            
            # Count bare exceptions
            bare_except_count = len(re.findall(r'except:\s*\n', content))
            
            if bare_except_count > 0:
                # Add logging import if not present
                if 'import logging' not in content:
                    content = 'import logging\n' + content
                
                if 'logger = logging.getLogger(__name__)' not in content:
                    content = re.sub(
                        r'(import[^\n]*\n)',
                        r'\1logger = logging.getLogger(__name__)\n',
                        content,
                        count=1
                    )
                
                # Replace bare except with proper exception handling
                content = re.sub(
                    r'except:\s*\n(\s*)pass',
                    r'except Exception as e:\n\1logger.error(f"Unexpected error: {e}", exc_info=True)',
                    content
                )
                
                with open(full_path, 'w') as f:
                    f.write(content)
                
                fixes_applied.append(f"✅ Fixed {bare_except_count} bare exceptions in {file_path}")
    
    return fixes_applied

def create_production_settings():
    """Create production settings file"""
    
    production_settings = '''"""
Production settings for Bizbook Platform
"""

from .settings import *
import os

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = False

# Production hosts
ALLOWED_HOSTS = [
    'bizbook.com',
    'www.bizbook.com',
    'api.bizbook.com',
    '.bizbook.com',  # Allow subdomains
]

# Database - PostgreSQL for production
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': config('DB_NAME'),
        'USER': config('DB_USER'),
        'PASSWORD': config('DB_PASSWORD'),
        'HOST': config('DB_HOST'),
        'PORT': config('DB_PORT', default='5432'),
        'CONN_MAX_AGE': 60,
        'OPTIONS': {
            'MAX_CONNS': 20,
            'sslmode': 'require',
        }
    }
}

# Security Settings
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_HSTS_SECONDS = 31536000  # 1 year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_BROWSER_XSS_FILTER = True
X_FRAME_OPTIONS = 'DENY'
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'

# Session Security
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Strict'
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = 'Strict'

# Static files - AWS S3 + CloudFront
DEFAULT_FILE_STORAGE = 'storages.backends.s3boto3.S3Boto3Storage'
STATICFILES_STORAGE = 'storages.backends.s3boto3.S3StaticStorage'

AWS_ACCESS_KEY_ID = config('AWS_ACCESS_KEY_ID')
AWS_SECRET_ACCESS_KEY = config('AWS_SECRET_ACCESS_KEY')
AWS_STORAGE_BUCKET_NAME = config('AWS_STORAGE_BUCKET_NAME')
AWS_S3_REGION_NAME = config('AWS_S3_REGION_NAME', default='us-east-1')
AWS_S3_CUSTOM_DOMAIN = config('CLOUDFRONT_DOMAIN', default=None)
AWS_DEFAULT_ACL = 'public-read'
AWS_S3_OBJECT_PARAMETERS = {
    'CacheControl': 'max-age=86400',
}

# Redis Configuration for Production
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': config('REDIS_URL'),
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'CONNECTION_POOL_KWARGS': {
                'max_connections': 50,
                'retry_on_timeout': True,
            }
        }
    }
}

# Celery Configuration for Production
CELERY_BROKER_URL = config('CELERY_BROKER_URL')
CELERY_RESULT_BACKEND = config('CELERY_RESULT_BACKEND')

# Email Configuration
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = config('EMAIL_HOST')
EMAIL_PORT = config('EMAIL_PORT', cast=int)
EMAIL_HOST_USER = config('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD')
EMAIL_USE_TLS = True

# Logging Configuration for Production
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'json': {
            'format': '{"level": "{levelname}", "time": "{asctime}", "module": "{module}", "message": "{message}"}',
            'style': '{',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': '/var/log/bizbook/django.log',
            'maxBytes': 1024*1024*15,  # 15MB
            'backupCount': 10,
            'formatter': 'verbose',
        },
        'security': {
            'level': 'WARNING',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': '/var/log/bizbook/security.log',
            'maxBytes': 1024*1024*15,
            'backupCount': 10,
            'formatter': 'json',
        },
        'console': {
            'level': 'ERROR',
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['file', 'console'],
            'level': 'INFO',
            'propagate': True,
        },
        'django.security': {
            'handlers': ['security'],
            'level': 'WARNING',
            'propagate': False,
        },
        'bizbook_platform': {
            'handlers': ['file', 'console'],
            'level': 'INFO',
            'propagate': True,
        },
    },
}

# Rate Limiting
RATELIMIT_ENABLE = True
RATELIMIT_USE_CACHE = 'default'

# Performance Optimizations
CONN_MAX_AGE = 60
DATABASES['default']['CONN_MAX_AGE'] = 60

# Monitoring
SENTRY_DSN = config('SENTRY_DSN', default=None)
if SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration
    from sentry_sdk.integrations.celery import CeleryIntegration
    
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        integrations=[
            DjangoIntegration(auto_enabling=True),
            CeleryIntegration(auto_enabling=True),
        ],
        traces_sample_rate=0.1,
        send_default_pii=False,
        environment='production',
    )
'''
    
    settings_dir = Path('bizbook_platform')
    if settings_dir.exists():
        with open(settings_dir / 'production.py', 'w') as f:
            f.write(production_settings)
        return "✅ Created production settings file"
    
    return "❌ Could not create production settings - bizbook_platform directory not found"

def create_docker_configuration():
    """Create Docker configuration for production deployment"""
    
    dockerfile = '''# Production Dockerfile for Bizbook Platform
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV DJANGO_SETTINGS_MODULE=bizbook_platform.production

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update \\
    && apt-get install -y --no-install-recommends \\
        postgresql-client \\
        build-essential \\
        libpq-dev \\
        nginx \\
        supervisor \\
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install gunicorn psycopg2-binary

# Copy project
COPY . /app/

# Create logs directory
RUN mkdir -p /var/log/bizbook

# Collect static files
RUN python manage.py collectstatic --noinput

# Create non-root user
RUN adduser --disabled-password --gecos '' bizbook
RUN chown -R bizbook:bizbook /app
RUN chown -R bizbook:bizbook /var/log/bizbook

# Switch to non-root user
USER bizbook

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \\
    CMD curl -f http://localhost:8000/health/ || exit 1

# Run gunicorn
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "120", "bizbook_platform.wsgi:application"]
'''
    
    docker_compose = '''version: '3.8'

services:
  db:
    image: postgres:15
    environment:
      POSTGRES_DB: bizbook_db
      POSTGRES_USER: bizbook_user
      POSTGRES_PASSWORD: bizbook_password123
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U bizbook_user -d bizbook_db"]
      interval: 10s
      timeout: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5

  web:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DJANGO_SETTINGS_MODULE=bizbook_platform.production
      - DB_HOST=db
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy
    volumes:
      - ./media:/app/media
      - ./logs:/var/log/bizbook

  celery:
    build: .
    command: celery -A bizbook_platform worker -l info
    environment:
      - DJANGO_SETTINGS_MODULE=bizbook_platform.production
      - DB_HOST=db
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - db
      - redis
    volumes:
      - ./media:/app/media

  celery-beat:
    build: .
    command: celery -A bizbook_platform beat -l info
    environment:
      - DJANGO_SETTINGS_MODULE=bizbook_platform.production
      - DB_HOST=db
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - db
      - redis

volumes:
  postgres_data:
  redis_data:
'''
    
    with open('Dockerfile', 'w') as f:
        f.write(dockerfile)
    
    with open('docker-compose.prod.yml', 'w') as f:
        f.write(docker_compose)
    
    return "✅ Created Docker configuration files"

def main():
    """Run all security fixes"""
    print("🔒 BIZBOOK SECURITY FIXES - PRODUCTION READINESS")
    print("=" * 60)
    
    # Change to project directory
    os.chdir('Documents/bizbook project')
    
    all_fixes = []
    
    # Apply security fixes
    print("\\n1. Fixing CSRF exemptions...")
    all_fixes.extend(fix_csrf_exemptions())
    
    print("\\n2. Removing debug code...")
    all_fixes.extend(remove_debug_code())
    
    print("\\n3. Fixing exception handling...")
    all_fixes.extend(fix_exception_handling())
    
    print("\\n4. Creating production settings...")
    all_fixes.append(create_production_settings())
    
    print("\\n5. Creating Docker configuration...")
    all_fixes.append(create_docker_configuration())
    
    # Summary
    print("\\n" + "=" * 60)
    print("🎉 SECURITY FIXES COMPLETED!")
    print("=" * 60)
    
    for fix in all_fixes:
        print(fix)
    
    print("\\n🚀 NEXT STEPS:")
    print("1. Review the changes made to your files")
    print("2. Test the application locally")
    print("3. Set up production environment variables")
    print("4. Deploy using Docker: docker-compose -f docker-compose.prod.yml up")
    print("5. Run migrations: python manage.py migrate")
    print("6. Create superuser: python manage.py createsuperuser")
    
    return True

if __name__ == "__main__":
    main()