from django.urls import path
from rest_framework.routers import DefaultRouter

app_name = 'advertisements'

router = DefaultRouter()

# Basic frontend patterns (to be expanded)
frontend_patterns = [
    # Add advertisement-specific URLs here
]

urlpatterns = router.urls + frontend_patterns
