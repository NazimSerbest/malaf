"""
Rate limiting and API authentication decorators
"""
import time
import hashlib
from functools import wraps
from django.core.cache import cache
from django.http import JsonResponse
from django.conf import settings
from rest_framework.exceptions import Throttled
from rest_framework.response import Response
from rest_framework import status


def rate_limit(requests_per_hour=100, key_func=None):
    """
    Rate limiting decorator for Django views
    
    Args:
        requests_per_hour: Maximum requests allowed per hour
        key_func: Function to generate cache key (defaults to IP + view name)
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapped_view(request, *args, **kwargs):
            # Generate cache key
            if key_func:
                cache_key = key_func(request)
            else:
                # Default: IP + view name
                client_ip = get_client_ip(request)
                view_name = view_func.__name__
                cache_key = f"rate_limit:{client_ip}:{view_name}"
            
            # Check current requests
            current_requests = cache.get(cache_key, 0)
            
            if current_requests >= requests_per_hour:
                # Rate limit exceeded
                if hasattr(request, 'accepted_renderer') and request.accepted_renderer:
                    # DRF request
                    raise Throttled(detail=f"Rate limit exceeded. Maximum {requests_per_hour} requests per hour.")
                else:
                    # Django request
                    return JsonResponse({
                        'error': 'Rate limit exceeded',
                        'limit': requests_per_hour,
                        'window': '1 hour'
                    }, status=429)
            
            # Increment counter
            cache.set(cache_key, current_requests + 1, 3600)  # 1 hour TTL
            
            # Add rate limit headers
            response = view_func(request, *args, **kwargs)
            
            if hasattr(response, 'data'):
                # DRF response
                response.data['rate_limit'] = {
                    'limit': requests_per_hour,
                    'remaining': requests_per_hour - (current_requests + 1),
                    'reset_time': int(time.time()) + 3600
                }
            else:
                # Django response
                response['X-RateLimit-Limit'] = str(requests_per_hour)
                response['X-RateLimit-Remaining'] = str(requests_per_hour - (current_requests + 1))
                response['X-RateLimit-Reset'] = str(int(time.time()) + 3600)
            
            return response
        
        return wrapped_view
    return decorator


def user_rate_limit(requests_per_hour=50):
    """
    Rate limiting decorator based on user ID
    """
    def key_func(request):
        user_id = request.user.id if request.user.is_authenticated else 'anonymous'
        view_name = request.resolver_match.view_name if hasattr(request, 'resolver_match') else 'unknown'
        return f"user_rate_limit:{user_id}:{view_name}"
    
    return rate_limit(requests_per_hour=requests_per_hour, key_func=key_func)


def api_key_rate_limit(requests_per_hour=1000):
    """
    Rate limiting decorator for API key users (higher limits)
    """
    def key_func(request):
        api_key = request.headers.get('X-API-Key', 'no-key')
        view_name = request.resolver_match.view_name if hasattr(request, 'resolver_match') else 'unknown'
        return f"api_rate_limit:{api_key}:{view_name}"
    
    return rate_limit(requests_per_hour=requests_per_hour, key_func=key_func)


def api_key_required(view_func):
    """
    Decorator to require API key authentication
    """
    @wraps(view_func)
    def wrapped_view(request, *args, **kwargs):
        api_key = request.headers.get('X-API-Key')
        
        if not api_key:
            if hasattr(request, 'accepted_renderer') and request.accepted_renderer:
                # DRF request
                from rest_framework.exceptions import AuthenticationFailed
                raise AuthenticationFailed('API key required')
            else:
                # Django request
                return JsonResponse({
                    'error': 'API key required',
                    'detail': 'Include X-API-Key header'
                }, status=401)
        
        # Validate API key (you can implement your own validation logic)
        if not is_valid_api_key(api_key):
            if hasattr(request, 'accepted_renderer') and request.accepted_renderer:
                # DRF request
                from rest_framework.exceptions import AuthenticationFailed
                raise AuthenticationFailed('Invalid API key')
            else:
                # Django request
                return JsonResponse({
                    'error': 'Invalid API key',
                    'detail': 'The provided API key is not valid'
                }, status=401)
        
        return view_func(request, *args, **kwargs)
    
    return wrapped_view


def get_client_ip(request):
    """
    Get client IP address from request
    """
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


def is_valid_api_key(api_key):
    """
    Validate API key (implement your own validation logic)
    """
    # For now, accept any non-empty key
    # In production, you should validate against a database or configuration
    return bool(api_key and len(api_key) >= 8)


def cache_response(timeout=300, key_func=None):
    """
    Cache response decorator
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapped_view(request, *args, **kwargs):
            # Generate cache key
            if key_func:
                cache_key = key_func(request, *args, **kwargs)
            else:
                # Default: URL + query parameters
                cache_key = f"response_cache:{request.path}:{request.GET.urlencode()}"
            
            # Try to get from cache
            cached_response = cache.get(cache_key)
            if cached_response:
                return cached_response
            
            # Generate response
            response = view_func(request, *args, **kwargs)
            
            # Cache the response
            cache.set(cache_key, response, timeout)
            
            return response
        
        return wrapped_view
    return decorator


def monitor_performance(threshold_seconds=1.0):
    """
    Monitor view performance and log slow requests
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapped_view(request, *args, **kwargs):
            start_time = time.time()
            
            response = view_func(request, *args, **kwargs)
            
            execution_time = time.time() - start_time
            
            if execution_time > threshold_seconds:
                import logging
                logger = logging.getLogger('django.performance')
                logger.warning(
                    f"Slow view detected: {view_func.__name__} took {execution_time:.3f}s "
                    f"(threshold: {threshold_seconds}s) - {request.path}"
                )
            
            return response
        
        return wrapped_view
    return decorator
