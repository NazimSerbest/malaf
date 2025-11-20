"""
Data Integrity Monitor - Continuous monitoring of PS/PS2 data integrity
"""

import logging
from typing import Dict, Any, List
from django.core.cache import cache
from django.utils import timezone
from core.models import PS, PS2
from core.services.import_safety_service import ImportSafetyService

logger = logging.getLogger(__name__)


class DataIntegrityMonitor:
    """Monitor for continuous data integrity checking"""
    
    CACHE_KEY_PREFIX = 'data_integrity'
    CACHE_TIMEOUT = 300  # 5 minutes
    
    def __init__(self):
        self.safety_service = ImportSafetyService()
    
    def check_integrity_status(self, force_refresh: bool = False) -> Dict[str, Any]:
        """
        Check current integrity status with caching
        """
        cache_key = f"{self.CACHE_KEY_PREFIX}_status"
        
        if not force_refresh:
            cached_status = cache.get(cache_key)
            if cached_status:
                return cached_status
        
        # Perform fresh check
        status = self.safety_service.validate_ps_ps2_integrity()
        status['last_checked'] = timezone.now().isoformat()
        status['cache_timestamp'] = timezone.now().isoformat()
        
        # Cache the result
        cache.set(cache_key, status, self.CACHE_TIMEOUT)
        
        return status
    
    def get_integrity_metrics(self) -> Dict[str, Any]:
        """
        Get detailed integrity metrics
        """
        try:
            ps_count = PS.objects.count()
            ps2_count = PS2.objects.count()
            
            # Calculate sync percentage
            sync_percentage = (ps2_count / ps_count * 100) if ps_count > 0 else 0
            
            # Check for recent changes
            recent_ps = PS.objects.filter(
                created_at__gte=timezone.now() - timezone.timedelta(hours=1)
            ).count()
            
            recent_ps2 = PS2.objects.filter(
                created_at__gte=timezone.now() - timezone.timedelta(hours=1)
            ).count()
            
            return {
                'ps_count': ps_count,
                'ps2_count': ps2_count,
                'sync_percentage': round(sync_percentage, 2),
                'recent_ps_changes': recent_ps,
                'recent_ps2_changes': recent_ps2,
                'is_synchronized': ps_count == ps2_count,
                'timestamp': timezone.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting integrity metrics: {str(e)}")
            return {
                'error': str(e),
                'timestamp': timezone.now().isoformat()
            }
    
    def detect_anomalies(self) -> List[Dict[str, Any]]:
        """
        Detect potential data integrity anomalies
        """
        anomalies = []
        
        try:
            # Check for sudden count changes
            metrics = self.get_integrity_metrics()
            
            if not metrics.get('is_synchronized'):
                anomalies.append({
                    'type': 'count_mismatch',
                    'severity': 'high',
                    'message': f"PS count ({metrics['ps_count']}) != PS2 count ({metrics['ps2_count']})",
                    'timestamp': timezone.now().isoformat()
                })
            
            # Check for duplicate PS2 records
            from django.db.models import Count
            duplicates = PS2.objects.values('name').annotate(
                count=Count('name')
            ).filter(count__gt=1)
            
            if duplicates.count() > 0:
                anomalies.append({
                    'type': 'duplicates',
                    'severity': 'high',
                    'message': f"Found {duplicates.count()} duplicate PS2 records",
                    'count': duplicates.count(),
                    'timestamp': timezone.now().isoformat()
                })
            
            # Check for orphaned PS2 records
            orphaned_count = PS2.objects.exclude(
                name__in=PS.objects.values_list('name', flat=True)
            ).count()
            
            if orphaned_count > 0:
                anomalies.append({
                    'type': 'orphaned_ps2',
                    'severity': 'medium',
                    'message': f"Found {orphaned_count} orphaned PS2 records",
                    'count': orphaned_count,
                    'timestamp': timezone.now().isoformat()
                })
            
            # Check for PS records without PS2
            ps_without_ps2_count = PS.objects.exclude(
                name__in=PS2.objects.values_list('name', flat=True)
            ).count()
            
            if ps_without_ps2_count > 0:
                anomalies.append({
                    'type': 'missing_ps2',
                    'severity': 'medium',
                    'message': f"Found {ps_without_ps2_count} PS records without PS2",
                    'count': ps_without_ps2_count,
                    'timestamp': timezone.now().isoformat()
                })
            
        except Exception as e:
            logger.error(f"Error detecting anomalies: {str(e)}")
            anomalies.append({
                'type': 'monitoring_error',
                'severity': 'high',
                'message': f"Error in anomaly detection: {str(e)}",
                'timestamp': timezone.now().isoformat()
            })
        
        return anomalies
    
    def log_integrity_check(self, status: Dict[str, Any]):
        """
        Log integrity check results
        """
        if status.get('is_valid'):
            logger.info("Data integrity check passed")
        else:
            logger.warning(f"Data integrity issues detected: {status.get('errors', [])}")
    
    def get_health_score(self) -> Dict[str, Any]:
        """
        Calculate a health score for the data integrity
        """
        try:
            status = self.check_integrity_status()
            metrics = self.get_integrity_metrics()
            anomalies = self.detect_anomalies()
            
            # Calculate base score
            base_score = 100
            
            # Deduct points for issues
            if not status.get('is_valid'):
                base_score -= 30
            
            # Deduct points for anomalies
            for anomaly in anomalies:
                if anomaly['severity'] == 'high':
                    base_score -= 20
                elif anomaly['severity'] == 'medium':
                    base_score -= 10
                elif anomaly['severity'] == 'low':
                    base_score -= 5
            
            # Ensure score doesn't go below 0
            health_score = max(0, base_score)
            
            # Determine health status
            if health_score >= 90:
                health_status = 'excellent'
            elif health_score >= 70:
                health_status = 'good'
            elif health_score >= 50:
                health_status = 'fair'
            elif health_score >= 30:
                health_status = 'poor'
            else:
                health_status = 'critical'
            
            return {
                'score': health_score,
                'status': health_status,
                'metrics': metrics,
                'anomalies': anomalies,
                'timestamp': timezone.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error calculating health score: {str(e)}")
            return {
                'score': 0,
                'status': 'error',
                'error': str(e),
                'timestamp': timezone.now().isoformat()
            }

