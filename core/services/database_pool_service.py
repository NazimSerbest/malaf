"""
Database Connection Pool Service

This service manages database connections using connection pooling
to improve performance and reduce connection overhead.
Note: For SQLite, we use Django's built-in connection management.
"""

import threading
import time
from contextlib import contextmanager
from django.conf import settings
from django.db import connection, connections
from django.db.utils import OperationalError
import logging

logger = logging.getLogger(__name__)


class DatabaseConnectionPool:
    """
    A simple connection pool for managing database connections.
    Note: For SQLite, this is a lightweight wrapper around Django's connection management.
    """
    
    def __init__(self, max_connections=20, min_connections=5, 
                 connection_timeout=30, pool_timeout=30, 
                 pool_recycle=3600, pool_pre_ping=True):
        self.max_connections = max_connections
        self.min_connections = min_connections
        self.connection_timeout = connection_timeout
        self.pool_timeout = pool_timeout
        self.pool_recycle = pool_recycle
        self.pool_pre_ping = pool_pre_ping
        
        # For SQLite, we don't maintain a connection pool
        # Django handles SQLite connections automatically
        self._is_sqlite = settings.DATABASES['default']['ENGINE'] == 'django.db.backends.sqlite3'
        
        if not self._is_sqlite:
            self._connections = []
            self._lock = threading.Lock()
            self._last_connection_time = {}
            # Initialize minimum connections
            self._initialize_pool()
    
    def _initialize_pool(self):
        """Initialize the connection pool with minimum connections."""
        if self._is_sqlite:
            return
            
        try:
            for _ in range(self.min_connections):
                conn = self._create_connection()
                if conn:
                    self._connections.append(conn)
                    self._last_connection_time[id(conn)] = time.time()
            logger.info(f"Initialized connection pool with {len(self._connections)} connections")
        except Exception as e:
            logger.error(f"Failed to initialize connection pool: {e}")
    
    def _create_connection(self):
        """Create a new database connection."""
        if self._is_sqlite:
            return None
            
        try:
            # Use Django's connection management
            conn = connections['default']
            # Test the connection
            if self.pool_pre_ping:
                conn.ensure_connection()
            return conn
        except Exception as e:
            logger.error(f"Failed to create database connection: {e}")
            return None
    
    def _is_connection_valid(self, conn):
        """Check if a connection is still valid."""
        if self._is_sqlite:
            return True
            
        try:
            if self.pool_pre_ping:
                conn.ensure_connection()
            return True
        except (OperationalError, Exception):
            return False
    
    def _should_recycle_connection(self, conn):
        """Check if a connection should be recycled based on age."""
        if self._is_sqlite:
            return False
            
        conn_id = id(conn)
        if conn_id in self._last_connection_time:
            age = time.time() - self._last_connection_time[conn_id]
            return age > self.pool_recycle
        return False
    
    def get_connection(self):
        """Get a connection from the pool."""
        if self._is_sqlite:
            # For SQLite, return Django's default connection
            return connections['default']
        
        start_time = time.time()
        
        with self._lock:
            # Try to find an available connection
            for conn in self._connections:
                if self._is_connection_valid(conn) and not self._should_recycle_connection(conn):
                    self._connections.remove(conn)
                    self._connections.append(conn)  # Move to end (LRU)
                    return conn
            
            # Create new connection if pool is not full
            if len(self._connections) < self.max_connections:
                conn = self._create_connection()
                if conn:
                    self._connections.append(conn)
                    self._last_connection_time[id(conn)] = time.time()
                    return conn
            
            # Wait for a connection to become available
            while time.time() - start_time < self.pool_timeout:
                # Check if any connection is available
                for conn in self._connections:
                    if self._is_connection_valid(conn) and not self._should_recycle_connection(conn):
                        self._connections.remove(conn)
                        self._connections.append(conn)
                        return conn
                
                # Wait a bit before trying again
                time.sleep(0.1)
            
            raise TimeoutError("Timeout waiting for database connection")
    
    def return_connection(self, conn):
        """Return a connection to the pool."""
        if self._is_sqlite:
            # For SQLite, Django handles connection management
            return
            
        with self._lock:
            if conn and len(self._connections) < self.max_connections:
                if self._is_connection_valid(conn):
                    self._connections.append(conn)
                else:
                    # Replace invalid connection
                    new_conn = self._create_connection()
                    if new_conn:
                        self._connections.append(new_conn)
                        self._last_connection_time[id(new_conn)] = time.time()
    
    def close_all_connections(self):
        """Close all connections in the pool."""
        if self._is_sqlite:
            # For SQLite, Django handles connection cleanup
            return
            
        with self._lock:
            for conn in self._connections:
                try:
                    conn.close()
                except Exception as e:
                    logger.error(f"Error closing connection: {e}")
            self._connections.clear()
            self._last_connection_time.clear()
    
    def get_pool_status(self):
        """Get the current status of the connection pool."""
        if self._is_sqlite:
            # For SQLite, return simplified status
            return {
                'total_connections': 1,
                'max_connections': 1,
                'min_connections': 1,
                'available_connections': 1,
                'pool_utilization': 1.0,
                'database_type': 'sqlite'
            }
        
        with self._lock:
            return {
                'total_connections': len(self._connections),
                'max_connections': self.max_connections,
                'min_connections': self.min_connections,
                'available_connections': len([c for c in self._connections if self._is_connection_valid(c)]),
                'pool_utilization': len(self._connections) / self.max_connections if self.max_connections > 0 else 0,
                'database_type': 'pooled'
            }


# Global connection pool instance
_connection_pool = None


def get_connection_pool():
    """Get the global connection pool instance."""
    global _connection_pool
    if _connection_pool is None:
        pool_config = getattr(settings, 'DB_CONNECTION_POOL', {})
        _connection_pool = DatabaseConnectionPool(**pool_config)
    return _connection_pool


@contextmanager
def get_db_connection():
    """
    Context manager for getting a database connection from the pool.
    
    Usage:
        with get_db_connection() as conn:
            # Use the connection
            pass
    """
    pool = get_connection_pool()
    conn = None
    try:
        conn = pool.get_connection()
        yield conn
    except Exception as e:
        logger.error(f"Database connection error: {e}")
        raise
    finally:
        if conn:
            pool.return_connection(conn)


def execute_with_connection_pool(func):
    """
    Decorator to automatically manage database connections for functions.
    
    Usage:
        @execute_with_connection_pool
        def my_database_function():
            # Function code here
            pass
    """
    def wrapper(*args, **kwargs):
        with get_db_connection() as conn:
            # Set the connection as the default for this thread
            connections['default'] = conn
            try:
                return func(*args, **kwargs)
            finally:
                # Restore the original connection
                connections['default'] = connection
    return wrapper


class DatabaseHealthCheck:
    """Service for checking database health and connection status."""
    
    @staticmethod
    def check_connection_health():
        """Check the health of database connections."""
        try:
            # For SQLite, use Django's connection directly
            from django.db import connection
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            return True
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return False
    
    @staticmethod
    def get_connection_stats():
        """Get database connection statistics."""
        pool = get_connection_pool()
        return pool.get_pool_status()
    
    @staticmethod
    def reset_connection_pool():
        """Reset the connection pool."""
        global _connection_pool
        if _connection_pool:
            _connection_pool.close_all_connections()
        _connection_pool = None
        logger.info("Connection pool reset")


# Database performance monitoring
class DatabasePerformanceMonitor:
    """Monitor database performance and connection usage."""
    
    def __init__(self):
        self.query_times = []
        self.connection_usage = []
        self._lock = threading.Lock()
    
    def record_query_time(self, query_time):
        """Record the time taken for a database query."""
        with self._lock:
            self.query_times.append(query_time)
            # Keep only the last 1000 queries
            if len(self.query_times) > 1000:
                self.query_times.pop(0)
    
    def record_connection_usage(self, usage_data):
        """Record connection pool usage data."""
        with self._lock:
            self.connection_usage.append(usage_data)
            # Keep only the last 100 records
            if len(self.connection_usage) > 100:
                self.connection_usage.pop(0)
    
    def get_performance_stats(self):
        """Get database performance statistics."""
        with self._lock:
            if not self.query_times:
                return {
                    'avg_query_time': 0,
                    'max_query_time': 0,
                    'min_query_time': 0,
                    'total_queries': 0
                }
            
            return {
                'avg_query_time': sum(self.query_times) / len(self.query_times),
                'max_query_time': max(self.query_times),
                'min_query_time': min(self.query_times),
                'total_queries': len(self.query_times)
            }
    
    def get_connection_usage_stats(self):
        """Get connection usage statistics."""
        with self._lock:
            if not self.connection_usage:
                return {}
            
            return {
                'avg_utilization': sum(u.get('pool_utilization', 0) for u in self.connection_usage) / len(self.connection_usage),
                'max_utilization': max(u.get('pool_utilization', 0) for u in self.connection_usage),
                'min_utilization': min(u.get('pool_utilization', 0) for u in self.connection_usage),
                'total_records': len(self.connection_usage)
            }


# Global performance monitor instance
_performance_monitor = DatabasePerformanceMonitor()


def get_performance_monitor():
    """Get the global performance monitor instance."""
    return _performance_monitor
