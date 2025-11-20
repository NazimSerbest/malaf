import json
import hashlib
import time
from typing import Any, Optional, Dict, List
from django.core.cache import cache
from django.conf import settings
from django.db.models import Model
from django.core.serializers.json import DjangoJSONEncoder
import logging

logger = logging.getLogger(__name__)


class CacheService:
    """Service for managing Redis-based caching with intelligent invalidation"""
    
    def __init__(self):
        self.default_timeout = getattr(settings, 'CACHE_DEFAULT_TIMEOUT', 300)  # 5 minutes
        self.cache_prefix = 'malaf'
        self.cache_stats = {
            'hits': 0,
            'misses': 0,
            'sets': 0,
            'deletes': 0
        }
    
    def _get_cache_key(self, key: str, prefix: str = None) -> str:
        """Generate a consistent cache key with prefix"""
        if prefix:
            return f"{self.cache_prefix}:{prefix}:{key}"
        return f"{self.cache_prefix}:{key}"
    
    def _serialize_value(self, value: Any) -> str:
        """Serialize value to JSON string"""
        try:
            return json.dumps(value, cls=DjangoJSONEncoder)
        except (TypeError, ValueError) as e:
            logger.warning(f"Failed to serialize value for caching: {e}")
            return str(value)
    
    def _deserialize_value(self, value: str) -> Any:
        """Deserialize value from JSON string"""
        try:
            return json.loads(value)
        except (TypeError, ValueError, json.JSONDecodeError) as e:
            logger.warning(f"Failed to deserialize cached value: {e}")
            return value
    
    def get(self, key: str, prefix: str = None, default: Any = None) -> Any:
        """Get value from cache"""
        cache_key = self._get_cache_key(key, prefix)
        try:
            value = cache.get(cache_key)
            if value is not None:
                self.cache_stats['hits'] += 1
                logger.debug(f"Cache HIT: {cache_key}")
                return self._deserialize_value(value)
            else:
                self.cache_stats['misses'] += 1
                logger.debug(f"Cache MISS: {cache_key}")
                return default
        except Exception as e:
            logger.error(f"Cache get error for key {cache_key}: {e}")
            return default
    
    def set(self, key: str, value: Any, timeout: int = None, prefix: str = None) -> bool:
        """Set value in cache"""
        cache_key = self._get_cache_key(key, prefix)
        try:
            serialized_value = self._serialize_value(value)
            timeout = timeout or self.default_timeout
            result = cache.set(cache_key, serialized_value, timeout)
            if result:
                self.cache_stats['sets'] += 1
                logger.debug(f"Cache SET: {cache_key} (timeout: {timeout}s)")
            return result
        except Exception as e:
            logger.error(f"Cache set error for key {cache_key}: {e}")
            return False
    
    def delete(self, key: str, prefix: str = None) -> bool:
        """Delete value from cache"""
        cache_key = self._get_cache_key(key, prefix)
        try:
            result = cache.delete(cache_key)
            if result:
                self.cache_stats['deletes'] += 1
                logger.debug(f"Cache DELETE: {cache_key}")
            return result
        except Exception as e:
            logger.error(f"Cache delete error for key {cache_key}: {e}")
            return False
    
    def get_or_set(self, key: str, default_func, timeout: int = None, prefix: str = None) -> Any:
        """Get value from cache or set it using default function"""
        value = self.get(key, prefix)
        if value is None:
            value = default_func()
            self.set(key, value, timeout, prefix)
        return value
    
    def invalidate_pattern(self, pattern: str) -> int:
        """Invalidate all keys matching a pattern"""
        try:
            # Note: This is a simplified implementation
            # In production, you might want to use Redis SCAN for better performance
            keys = cache.keys(f"{self.cache_prefix}:{pattern}")
            deleted_count = 0
            for key in keys:
                if cache.delete(key):
                    deleted_count += 1
                    self.cache_stats['deletes'] += 1
            logger.info(f"Invalidated {deleted_count} cache keys matching pattern: {pattern}")
            return deleted_count
        except Exception as e:
            logger.error(f"Cache pattern invalidation error: {e}")
            return 0
    
    def invalidate_model_cache(self, model_class: type, instance_id: int = None) -> int:
        """Invalidate cache for a specific model or instance"""
        model_name = model_class.__name__.lower()
        if instance_id:
            pattern = f"{model_name}:{instance_id}:*"
        else:
            pattern = f"{model_name}:*"
        return self.invalidate_pattern(pattern)
    
    def cache_model_queryset(self, model_class: type, queryset_key: str, 
                           queryset_func, timeout: int = None) -> Any:
        """Cache a model queryset with intelligent invalidation"""
        cache_key = f"{model_class.__name__.lower()}:queryset:{queryset_key}"
        return self.get_or_set(cache_key, queryset_func, timeout)
    
    def cache_expensive_operation(self, operation_name: str, operation_func, 
                                timeout: int = None, **kwargs) -> Any:
        """Cache expensive operations with parameter-based keys"""
        # Create a hash of the operation parameters for the cache key
        param_hash = hashlib.md5(
            json.dumps(kwargs, sort_keys=True).encode()
        ).hexdigest()
        cache_key = f"operation:{operation_name}:{param_hash}"
        return self.get_or_set(cache_key, operation_func, timeout)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        return {
            'stats': self.cache_stats.copy(),
            'hit_rate': (self.cache_stats['hits'] / 
                        (self.cache_stats['hits'] + self.cache_stats['misses'])) 
                        if (self.cache_stats['hits'] + self.cache_stats['misses']) > 0 else 0,
            'total_operations': sum(self.cache_stats.values())
        }
    
    def clear_stats(self):
        """Clear cache statistics"""
        self.cache_stats = {'hits': 0, 'misses': 0, 'sets': 0, 'deletes': 0}
    
    def health_check(self) -> Dict[str, Any]:
        """Check cache health"""
        try:
            # Test basic cache operations
            test_key = 'health_check_test'
            test_value = {'test': True, 'timestamp': time.time()}
            
            # Test set
            set_result = self.set(test_key, test_value, timeout=10)
            if not set_result:
                return {'healthy': False, 'error': 'Cache set failed'}
            
            # Test get
            retrieved_value = self.get(test_key)
            if retrieved_value != test_value:
                return {'healthy': False, 'error': 'Cache get returned wrong value'}
            
            # Test delete
            delete_result = self.delete(test_key)
            if not delete_result:
                return {'healthy': False, 'error': 'Cache delete failed'}
            
            return {'healthy': True, 'message': 'Cache is working correctly'}
            
        except Exception as e:
            return {'healthy': False, 'error': str(e)}


# Global cache service instance
cache_service = CacheService()
