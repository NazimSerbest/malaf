"""
Static file caching middleware for development performance optimization.
"""
from django.conf import settings
from django.utils.http import http_date
from django.utils.deprecation import MiddlewareMixin
import time


class StaticCacheMiddleware(MiddlewareMixin):
    """
    Add cache headers to static files in development to improve load times.
    """

    def process_response(self, request, response):
        if not settings.DEBUG:
            return response

        # Only add cache headers to static files
        if hasattr(request, 'path') and request.path.startswith(settings.STATIC_URL):
            # Add cache headers for static files
            response['Cache-Control'] = f'public, max-age={getattr(settings, "STATIC_CACHE_TIMEOUT", 86400)}'
            response['Expires'] = http_date(time.time() + getattr(settings, 'STATIC_CACHE_TIMEOUT', 86400))

        return response
