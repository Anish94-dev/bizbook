from django.conf import settings

def globals(request):
    return {
        'STATIC_VERSION': getattr(settings, 'STATIC_VERSION', 'dev')
    }
