import time
import psutil
import threading
from typing import Dict, Any, List, Optional
from django.conf import settings
from django.core.mail import mail_admins
from django.db import connection
from django.db.utils import OperationalError
from core.services.cache_service import cache_service
import logging

logger = logging.getLogger(__name__)


class MonitoringService:
    """Service for monitoring system performance and health"""
    
    def __init__(self):
        self.metrics_history = []
        self.alert_thresholds = {
            'cpu_percent': 80.0,
            'memory_percent': 85.0,
            'disk_percent': 90.0,
            'slow_query_threshold': 2.0,  # seconds
            'cache_hit_rate_min': 0.7,    # 70%
            'error_rate_threshold': 0.05,  # 5%
        }
        self.monitoring_enabled = getattr(settings, 'MONITORING_ENABLED', True)
        self._lock = threading.Lock()
    
    def collect_system_metrics(self) -> Dict[str, Any]:
        """Collect current system metrics"""
        try:
            # CPU metrics
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_count = psutil.cpu_count()
            
            # Memory metrics
            memory = psutil.virtual_memory()
            
            # Disk metrics
            disk = psutil.disk_usage('/')
            
            # Network metrics
            network = psutil.net_io_counters()
            
            # Process metrics
            process = psutil.Process()
            
            metrics = {
                'timestamp': time.time(),
                'cpu': {
                    'percent': cpu_percent,
                    'count': cpu_count,
                    'load_average': psutil.getloadavg() if hasattr(psutil, 'getloadavg') else None,
                },
                'memory': {
                    'total': memory.total,
                    'available': memory.available,
                    'percent': memory.percent,
                    'used': memory.used,
                },
                'disk': {
                    'total': disk.total,
                    'used': disk.used,
                    'free': disk.free,
                    'percent': disk.percent,
                },
                'network': {
                    'bytes_sent': network.bytes_sent,
                    'bytes_recv': network.bytes_recv,
                    'packets_sent': network.packets_sent,
                    'packets_recv': network.packets_recv,
                },
                'process': {
                    'memory_percent': process.memory_percent(),
                    'cpu_percent': process.cpu_percent(),
                    'num_threads': process.num_threads(),
                }
            }
            
            # Store in history (keep last 100 entries)
            with self._lock:
                self.metrics_history.append(metrics)
                if len(self.metrics_history) > 100:
                    self.metrics_history.pop(0)
            
            return metrics
            
        except Exception as e:
            logger.error(f"Failed to collect system metrics: {e}")
            return {'error': str(e)}
    
    def collect_database_metrics(self) -> Dict[str, Any]:
        """Collect database performance metrics"""
        try:
            with connection.cursor() as cursor:
                # Get table sizes
                cursor.execute("""
                    SELECT name, sql FROM sqlite_master 
                    WHERE type='table' AND name LIKE 'core_%'
                """)
                tables = cursor.fetchall()
                
                table_sizes = {}
                for table_name, _ in tables:
                    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                    count = cursor.fetchone()[0]
                    table_sizes[table_name] = count
                
                # Get database file size
                cursor.execute("PRAGMA page_count")
                page_count = cursor.fetchone()[0]
                cursor.execute("PRAGMA page_size")
                page_size = cursor.fetchone()[0]
                db_size = page_count * page_size
                
                # Check for slow queries (simplified)
                # In production, you might use Django Debug Toolbar or custom middleware
                slow_queries = []
                
                metrics = {
                    'timestamp': time.time(),
                    'table_sizes': table_sizes,
                    'database_size': db_size,
                    'slow_queries': slow_queries,
                    'connection_healthy': True,
                }
                
                return metrics
                
        except OperationalError as e:
            logger.error(f"Database metrics collection failed: {e}")
            return {
                'timestamp': time.time(),
                'error': f'Database operational error: {str(e)}',
                'connection_healthy': False,
            }
        except Exception as e:
            logger.error(f"Database metrics collection failed: {e}")
            return {'error': str(e)}
    
    def collect_cache_metrics(self) -> Dict[str, Any]:
        """Collect cache performance metrics"""
        try:
            cache_stats = cache_service.get_stats()
            
            # Calculate cache efficiency
            total_requests = cache_stats['stats']['hits'] + cache_stats['stats']['misses']
            hit_rate = cache_stats['hit_rate'] if total_requests > 0 else 0
            
            metrics = {
                'timestamp': time.time(),
                'stats': cache_stats['stats'],
                'hit_rate': hit_rate,
                'total_requests': total_requests,
                'efficiency': 'good' if hit_rate > 0.7 else 'poor' if hit_rate < 0.3 else 'fair',
            }
            
            return metrics
            
        except Exception as e:
            logger.error(f"Cache metrics collection failed: {e}")
            return {'error': str(e)}
    
    def collect_application_metrics(self) -> Dict[str, Any]:
        """Collect application-specific metrics"""
        try:
            from core.models import PS, Tag, QU, ImportExportLog
            
            # Model counts
            model_counts = {
                'ps_count': PS.objects.count(),
                'tag_count': Tag.objects.count(),
                'qu_count': QU.objects.count(),
            }
            
            # Recent activity
            recent_imports = ImportExportLog.objects.filter(
                action='import',
                created_at__gte=time.time() - 86400  # Last 24 hours
            ).count()
            
            recent_exports = ImportExportLog.objects.filter(
                action='export',
                created_at__gte=time.time() - 86400  # Last 24 hours
            ).count()
            
            metrics = {
                'timestamp': time.time(),
                'model_counts': model_counts,
                'recent_activity': {
                    'imports_24h': recent_imports,
                    'exports_24h': recent_exports,
                },
            }
            
            return metrics
            
        except Exception as e:
            logger.error(f"Application metrics collection failed: {e}")
            return {'error': str(e)}
    
    def collect_all_metrics(self) -> Dict[str, Any]:
        """Collect all system metrics"""
        try:
            system_metrics = self.collect_system_metrics()
            db_metrics = self.collect_database_metrics()
            cache_metrics = self.collect_cache_metrics()
            app_metrics = self.collect_application_metrics()
            
            all_metrics = {
                'timestamp': time.time(),
                'system': system_metrics,
                'database': db_metrics,
                'cache': cache_metrics,
                'application': app_metrics,
            }
            
            # Store in cache for monitoring
            cache_service.set('comprehensive_metrics', all_metrics, timeout=300, prefix="monitoring")
            
            # Check for alerts
            self.check_alerts(all_metrics)
            
            return all_metrics
            
        except Exception as e:
            logger.error(f"Comprehensive metrics collection failed: {e}")
            return {'error': str(e)}
    
    def check_alerts(self, metrics: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Check metrics against thresholds and generate alerts"""
        alerts = []
        
        try:
            # System alerts
            if 'system' in metrics and 'cpu' in metrics['system']:
                cpu_percent = metrics['system']['cpu']['percent']
                if cpu_percent > self.alert_thresholds['cpu_percent']:
                    alerts.append({
                        'type': 'high_cpu',
                        'severity': 'warning',
                        'message': f'CPU usage is high: {cpu_percent:.1f}%',
                        'value': cpu_percent,
                        'threshold': self.alert_thresholds['cpu_percent'],
                    })
            
            if 'system' in metrics and 'memory' in metrics['system']:
                memory_percent = metrics['system']['memory']['percent']
                if memory_percent > self.alert_thresholds['memory_percent']:
                    alerts.append({
                        'type': 'high_memory',
                        'severity': 'warning',
                        'message': f'Memory usage is high: {memory_percent:.1f}%',
                        'value': memory_percent,
                        'threshold': self.alert_thresholds['memory_percent'],
                    })
            
            if 'system' in metrics and 'disk' in metrics['system']:
                disk_percent = metrics['system']['disk']['percent']
                if disk_percent > self.alert_thresholds['disk_percent']:
                    alerts.append({
                        'type': 'high_disk',
                        'severity': 'critical',
                        'message': f'Disk usage is critical: {disk_percent:.1f}%',
                        'value': disk_percent,
                        'threshold': self.alert_thresholds['disk_percent'],
                    })
            
            # Cache alerts
            if 'cache' in metrics and 'hit_rate' in metrics['cache']:
                hit_rate = metrics['cache']['hit_rate']
                if hit_rate < self.alert_thresholds['cache_hit_rate_min']:
                    alerts.append({
                        'type': 'low_cache_hit_rate',
                        'severity': 'warning',
                        'message': f'Cache hit rate is low: {hit_rate:.2%}',
                        'value': hit_rate,
                        'threshold': self.alert_thresholds['cache_hit_rate_min'],
                    })
            
            # Database alerts
            if 'database' in metrics and not metrics['database'].get('connection_healthy', True):
                alerts.append({
                    'type': 'database_connection',
                    'severity': 'critical',
                    'message': 'Database connection is unhealthy',
                    'value': 'unhealthy',
                })
            
            # Send alerts if any
            if alerts and self.monitoring_enabled:
                self.send_alerts(alerts)
            
            return alerts
            
        except Exception as e:
            logger.error(f"Alert checking failed: {e}")
            return []
    
    def send_alerts(self, alerts: List[Dict[str, Any]]):
        """Send alerts via email or other channels"""
        try:
            if not alerts:
                return
            
            # Group alerts by severity
            critical_alerts = [a for a in alerts if a['severity'] == 'critical']
            warning_alerts = [a for a in alerts if a['severity'] == 'warning']
            
            # Send email for critical alerts
            if critical_alerts and getattr(settings, 'SEND_CRITICAL_ALERTS', True):
                subject = f"CRITICAL: {len(critical_alerts)} system alerts"
                message = self._format_alerts_email(critical_alerts)
                mail_admins(subject, message)
            
            # Log all alerts
            for alert in alerts:
                log_level = logging.ERROR if alert['severity'] == 'critical' else logging.WARNING
                logger.log(log_level, f"Alert: {alert['message']}")
            
            # Store alerts in cache
            cache_service.set('recent_alerts', alerts, timeout=3600, prefix="monitoring")
            
        except Exception as e:
            logger.error(f"Failed to send alerts: {e}")
    
    def _format_alerts_email(self, alerts: List[Dict[str, Any]]) -> str:
        """Format alerts for email"""
        message = "System Alerts:\n\n"
        for alert in alerts:
            message += f"Type: {alert['type']}\n"
            message += f"Severity: {alert['severity']}\n"
            message += f"Message: {alert['message']}\n"
            if 'value' in alert and 'threshold' in alert:
                message += f"Value: {alert['value']} (Threshold: {alert['threshold']})\n"
            message += "\n"
        
        return message
    
    def get_metrics_history(self, hours: int = 24) -> List[Dict[str, Any]]:
        """Get metrics history for the specified number of hours"""
        cutoff_time = time.time() - (hours * 3600)
        
        with self._lock:
            return [m for m in self.metrics_history if m.get('timestamp', 0) > cutoff_time]
    
    def get_system_health(self) -> Dict[str, Any]:
        """Get overall system health status"""
        try:
            # Collect current metrics
            metrics = self.collect_all_metrics()
            
            # Determine health status
            health_status = 'healthy'
            issues = []
            
            # Check system resources
            if 'system' in metrics:
                sys_metrics = metrics['system']
                
                if 'cpu' in sys_metrics and sys_metrics['cpu']['percent'] > 90:
                    health_status = 'degraded'
                    issues.append('High CPU usage')
                
                if 'memory' in sys_metrics and sys_metrics['memory']['percent'] > 90:
                    health_status = 'degraded'
                    issues.append('High memory usage')
                
                if 'disk' in sys_metrics and sys_metrics['disk']['percent'] > 95:
                    health_status = 'critical'
                    issues.append('Critical disk usage')
            
            # Check database
            if 'database' in metrics and not metrics['database'].get('connection_healthy', True):
                health_status = 'critical'
                issues.append('Database connection issues')
            
            # Check cache
            if 'cache' in metrics and metrics['cache'].get('hit_rate', 1) < 0.5:
                health_status = 'degraded'
                issues.append('Low cache hit rate')
            
            return {
                'status': health_status,
                'issues': issues,
                'timestamp': time.time(),
                'metrics': metrics,
            }
            
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                'status': 'unknown',
                'issues': [f'Health check error: {str(e)}'],
                'timestamp': time.time(),
            }
    
    def set_alert_thresholds(self, thresholds: Dict[str, float]):
        """Update alert thresholds"""
        self.alert_thresholds.update(thresholds)
        logger.info(f"Updated alert thresholds: {thresholds}")
    
    def enable_monitoring(self, enabled: bool = True):
        """Enable or disable monitoring"""
        self.monitoring_enabled = enabled
        logger.info(f"Monitoring {'enabled' if enabled else 'disabled'}")


# Global monitoring service instance
monitoring_service = MonitoringService()
