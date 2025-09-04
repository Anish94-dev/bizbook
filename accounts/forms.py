from django import forms
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError
import logging
from .models import User, UserProfile

logger = logging.getLogger(__name__)

class UserEditForm(forms.ModelForm):
    # Override URL fields to handle empty values properly
    website = forms.CharField(required=False)
    facebook = forms.CharField(required=False)
    twitter = forms.CharField(required=False)
    instagram = forms.CharField(required=False)
    linkedin = forms.CharField(required=False)
    
    class Meta:
        model = User
        fields = [
            'first_name','last_name','username','email','bio','website','location',
            'profile_picture','cover_photo','date_of_birth','facebook','twitter','instagram','linkedin',
            'is_profile_public'
        ]
    
    def _clean_url_field(self, field_name):
        """Helper method to clean URL fields"""
        value = self.cleaned_data.get(field_name)
        
        logger.info(f"Cleaning {field_name}: '{value}' (type: {type(value)})")
        
        # Handle various empty/null representations
        if not value or not value.strip() or value.strip().lower() in ['none', 'null', '']:
            logger.info(f"{field_name} is empty, returning None")
            return None
        
        value = value.strip()
        logger.info(f"{field_name} after strip: '{value}'")
        
        # Basic URL validation - must start with http:// or https://
        if not (value.startswith('http://') or value.startswith('https://')):
            # Auto-add https:// if missing
            value = 'https://' + value
            logger.info(f"{field_name} auto-prefixed: '{value}'")
        
        # Validate the URL
        validator = URLValidator()
        try:
            validator(value)
            logger.info(f"{field_name} validation passed: '{value}'")
            return value
        except ValidationError as e:
            logger.error(f"{field_name} validation failed: '{value}' - {e}")
            raise forms.ValidationError(f'Please enter a valid URL (e.g., https://example.com)')
    
    def clean_website(self):
        return self._clean_url_field('website')
    
    def clean_facebook(self):
        return self._clean_url_field('facebook')
    
    def clean_twitter(self):
        return self._clean_url_field('twitter')
    
    def clean_instagram(self):
        return self._clean_url_field('instagram')
    
    def clean_linkedin(self):
        return self._clean_url_field('linkedin')

class UserProfileEditForm(forms.ModelForm):
    interests = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows':2}))
    skills = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows':2}))

    class Meta:
        model = UserProfile
        fields = [
            'cover_photo','interests','skills','experience_level',
            'show_email','show_phone','show_birth_date',
            'email_notifications','push_notifications','marketing_emails'
        ]
