from django.urls import path
from rest_framework.routers import DefaultRouter

app_name = 'interactions'

router = DefaultRouter()

# Basic frontend patterns (to be expanded)
frontend_patterns = [
    # Add interaction-specific URLs here
]

urlpatterns = router.urls + frontend_patterns
