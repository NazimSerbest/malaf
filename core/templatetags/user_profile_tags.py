from django import template
from core.models import UserProfile

register = template.Library()


@register.filter
def can_access_disambiguator(user):
    """Template filter to check if user can access Disambiguator"""
    # Handle anonymous users
    if not user or not user.is_authenticated:
        return False
    
    # Check UserProfile for disambiguator access
    try:
        profile = UserProfile.objects.get(user=user)
        return profile.can_access_disambiguator
    except UserProfile.DoesNotExist:
        return False
