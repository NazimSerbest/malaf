"""
Minimal Database Performance Monitoring Middleware

This middleware provides basic performance monitoring without any database operations.
"""

import time
from django.conf import settings


class DatabasePerformanceMiddleware:
    """
    Minimal middleware to monitor request performance.
    This middleware does NOT perform any database operations.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        # Get slow query threshold from settings (default: 1 second)
        self.slow_query_threshold = getattr(settings, 'SLOW_QUERY_THRESHOLD', 1.0)
    
    def __call__(self, request):
        # Record start time
        start_time = time.time()
        
        # Process the request
        response = self.get_response(request)
        
        # Calculate total time
        total_time = time.time() - start_time
        
        # Log slow requests (not queries, just requests)
        if total_time > self.slow_query_threshold:
            import logging
            logger = logging.getLogger('django.db.performance')
            logger.warning(
                f"Slow request detected: {request.path} took {total_time:.3f}s "
                f"(threshold: {self.slow_query_threshold}s)"
            )
        
        return response


# Simple middleware that only does performance monitoring
class DatabaseMiddleware:
    """
    Simple database middleware that provides basic performance monitoring.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        self.performance_middleware = DatabasePerformanceMiddleware(get_response)
    
    def __call__(self, request):
        # Apply performance monitoring only
        return self.performance_middleware(request)
