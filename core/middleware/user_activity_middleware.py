"""
User Activity Logging Middleware

This middleware logs user login/logout events and viewing actions for monitoring purposes.
It captures IP addresses, countries (if available), and timestamps for staff users.
"""

import logging
from django.utils import timezone
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth import get_user_model
from django.conf import settings
from core.models import UserActivityLog

logger = logging.getLogger(__name__)
User = get_user_model()


def get_client_ip(request):
    """Get the client IP address from the request"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


def get_country_from_ip(ip_address):
    """Get country information from IP address using a free geolocation service"""
    if not ip_address:
        return None

    # Handle localhost/local development IPs
    if ip_address in ['127.0.0.1', 'localhost', '::1']:
        return "Local Development"

    try:
        import requests
        # Using ipapi.co for free geolocation (1000 requests/day limit)
        response = requests.get(f'http://ipapi.co/{ip_address}/country_name/', timeout=2)
        if response.status_code == 200:
            country = response.text.strip()
            return country if country and country != 'Undefined' else None
    except Exception as e:
        logger.debug(f"Failed to get country for IP {ip_address}: {e}")

    return None


@receiver(user_logged_in)
def log_user_login(sender, request, user, **kwargs):
    """Log user login events"""
    if user.is_staff and user.username != 'admin':  # Only log staff users, not admin
        try:
            ip_address = get_client_ip(request)
            country = get_country_from_ip(ip_address)

            UserActivityLog.objects.create(
                user=user,
                action='login',
                ip_address=ip_address,
                country=country,
                user_agent=request.META.get('HTTP_USER_AGENT'),
                url=request.path,
                details=f"User {user.username} logged in",
                session_key=request.session.session_key
            )
            logger.info(f"Logged login for user {user.username} from IP {ip_address}")
        except Exception as e:
            logger.error(f"Failed to log user login for {user.username}: {e}")


@receiver(user_logged_out)
def log_user_logout(sender, request, user, **kwargs):
    """Log user logout events"""
    if user and user.is_staff and user.username != 'admin':  # Only log staff users, not admin
        try:
            ip_address = get_client_ip(request)
            country = get_country_from_ip(ip_address)

            UserActivityLog.objects.create(
                user=user,
                action='logout',
                ip_address=ip_address,
                country=country,
                user_agent=request.META.get('HTTP_USER_AGENT'),
                url=request.path,
                details=f"User {user.username} logged out",
                session_key=request.session.session_key if hasattr(request, 'session') else None
            )
            logger.info(f"Logged logout for user {user.username} from IP {ip_address}")
        except Exception as e:
            logger.error(f"Failed to log user logout for {user.username}: {e}")


@receiver(user_login_failed)
def log_failed_login(sender, request, credentials, **kwargs):
    """Log failed login attempts"""
    try:
        # Get the attempted username from credentials or POST data
        username = credentials.get('username') or request.POST.get('username', 'unknown')

        ip_address = get_client_ip(request)
        country = get_country_from_ip(ip_address)

        UserActivityLog.objects.create(
            user=None,  # No authenticated user for failed attempts
            action='login_failed',
            ip_address=ip_address,
            country=country,
            user_agent=request.META.get('HTTP_USER_AGENT'),
            url=request.path,
            details=f"Failed login attempt for username: {username}",
            session_key=request.session.session_key if hasattr(request, 'session') else None
        )
        logger.warning(f"Logged failed login attempt for '{username}' from IP {ip_address}")
    except Exception as e:
        logger.error(f"Failed to log failed login attempt: {e}")


class UserActivityMiddleware:
    """
    Middleware to log user viewing actions and other activities.

    This middleware logs page views and actions for staff users to monitor their activity.
    It only logs for staff users (not admin) to avoid performance impact on regular admin usage.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Process the request first
        response = self.get_response(request)

        # Only log for authenticated staff users (not admin)
        if (hasattr(request, 'user') and
            request.user.is_authenticated and
            request.user.is_staff and
            request.user.username != 'admin'):

            try:
                # Determine action type based on request
                action = self._determine_action(request)

                if action:
                    ip_address = get_client_ip(request)
                    # Get country for all actions (temporarily enabled for testing)
                    country = get_country_from_ip(ip_address)

                    UserActivityLog.objects.create(
                        user=request.user,
                        action=action,
                        ip_address=ip_address,
                        country=country,
                        user_agent=request.META.get('HTTP_USER_AGENT'),
                        url=request.path,
                        details=self._get_action_details(request),
                        session_key=request.session.session_key
                    )

            except Exception as e:
                logger.error(f"Failed to log user activity for {request.user.username}: {e}")

        return response

    def _determine_action(self, request):
        """Determine the type of action based on the request"""
        path = request.path

        # Skip logging for certain paths to avoid noise
        skip_paths = [
            '/admin/jsi18n/',
            '/admin/admin/js/',
            '/admin/admin/css/',
            '/static/',
            '/media/',
            '/health/',
            '/favicon.ico',
        ]

        if any(skip_path in path for skip_path in skip_paths):
            return None

        # Determine action based on path and method
        if path.startswith('/admin/'):
            if request.method == 'GET':
                return 'view'
            elif request.method in ['POST', 'PUT', 'DELETE']:
                return 'view'  # Log as view for now, could be expanded to specific actions

        return None

    def _get_action_details(self, request):
        """Get additional details about the action"""
        details = []

        if request.method != 'GET':
            details.append(f"Method: {request.method}")

        # Add query parameters for search/filter actions
        if request.GET:
            query_params = dict(request.GET)
            # Remove sensitive parameters
            for key in ['csrfmiddlewaretoken']:
                query_params.pop(key, None)
            if query_params:
                details.append(f"Query: {query_params}")

        # Add POST data summary for certain actions (without sensitive data)
        if request.method == 'POST' and request.POST:
            post_keys = list(request.POST.keys())
            # Remove sensitive keys
            sensitive_keys = ['csrfmiddlewaretoken', 'password', 'password1', 'password2']
            post_keys = [k for k in post_keys if k not in sensitive_keys]
            if post_keys:
                details.append(f"Form fields: {post_keys}")

        return '; '.join(details) if details else None

