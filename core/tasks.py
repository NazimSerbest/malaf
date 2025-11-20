import csv
import io
import tempfile
import os
from typing import Dict, Any, List
from celery import shared_task
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.contrib import messages
from core.models import PS, Tag, QU, ImportExportLog
from core.services.cache_service import cache_service
from core.services.import_export_service import ImportExportService
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='core.tasks.import_export.async_export_csv')
def async_export_csv(self, model_name: str, columns: List[str] = None, 
                    filters: Dict[str, Any] = None) -> Dict[str, Any]:
    """Async task for exporting large datasets to CSV"""
    try:
        self.update_state(state='PROGRESS', meta={'current': 0, 'total': 100})
        
        # Initialize service
        service = ImportExportService()
        
        # Apply filters if provided
        queryset = None
        if filters:
            model = service.supported_models.get(model_name)
            if model:
                queryset = model.objects.filter(**filters)
        
        # Update progress
        self.update_state(state='PROGRESS', meta={'current': 25, 'total': 100})
        
        # Perform export
        result = service.export_to_csv(model_name, queryset, columns)
        
        # Update progress
        self.update_state(state='PROGRESS', meta={'current': 75, 'total': 100})
        
        if result['success']:
            # Save CSV to temporary file
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.csv')
            temp_file.write(result['csv_content'].encode('utf-8'))
            temp_file.close()
            
            # Store file path in result
            result['file_path'] = temp_file.name
            result['task_id'] = self.request.id
            
            # Cache the result
            cache_service.set(
                f"export_result_{self.request.id}",
                result,
                timeout=3600,  # 1 hour
                prefix="export"
            )
            
            self.update_state(state='SUCCESS', meta={'current': 100, 'total': 100})
            logger.info(f"Async export completed for {model_name}: {result['record_count']} records")
            
        else:
            self.update_state(state='FAILURE', meta={'error': result['error']})
            logger.error(f"Async export failed for {model_name}: {result['error']}")
        
        return result
        
    except Exception as e:
        self.update_state(state='FAILURE', meta={'error': str(e)})
        logger.error(f"Async export task failed: {str(e)}")
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='core.tasks.import_export.async_import_csv')
def async_import_csv(self, model_name: str, file_path: str, 
                    columns: List[str] = None, skip_header: bool = True) -> Dict[str, Any]:
    """Async task for importing large CSV files"""
    try:
        self.update_state(state='PROGRESS', meta={'current': 0, 'total': 100})
        
        # Initialize service
        service = ImportExportService()
        
        # Read file
        with open(file_path, 'r', encoding='utf-8') as file:
            content = file.read()
        
        self.update_state(state='PROGRESS', meta={'current': 20, 'total': 100})
        
        # Create a mock UploadedFile object
        from django.core.files.uploadedfile import SimpleUploadedFile
        csv_file = SimpleUploadedFile(
            name=os.path.basename(file_path),
            content=content.encode('utf-8')
        )
        
        # Perform import
        result = service.import_from_csv(model_name, csv_file, columns, skip_header)
        
        self.update_state(state='PROGRESS', meta={'current': 80, 'total': 100})
        
        if result['success']:
            # Clean up temporary file
            try:
                os.unlink(file_path)
            except OSError:
                pass
            
            # Cache the result
            cache_service.set(
                f"import_result_{self.request.id}",
                result,
                timeout=3600,  # 1 hour
                prefix="import"
            )
            
            self.update_state(state='SUCCESS', meta={'current': 100, 'total': 100})
            logger.info(f"Async import completed for {model_name}: {result['records_created']} created, {result['records_updated']} updated")
            
        else:
            self.update_state(state='FAILURE', meta={'error': result['error']})
            logger.error(f"Async import failed for {model_name}: {result['error']}")
        
        return result
        
    except Exception as e:
        self.update_state(state='FAILURE', meta={'error': str(e)})
        logger.error(f"Async import task failed: {str(e)}")
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='core.tasks.batch_processing.batch_tag_processing')
def batch_tag_processing(self, ps_ids: List[int], tag_ids: List[int], 
                        operation: str = 'add') -> Dict[str, Any]:
    """Async task for batch tag processing"""
    try:
        total_count = len(ps_ids)
        processed_count = 0
        errors = []
        
        self.update_state(state='PROGRESS', meta={
            'current': 0, 
            'total': total_count,
            'processed': processed_count,
            'errors': len(errors)
        })
        
        with transaction.atomic():
            for ps_id in ps_ids:
                try:
                    ps = PS.objects.get(id=ps_id)
                    
                    if operation == 'add':
                        ps.tags.add(*tag_ids)
                    elif operation == 'remove':
                        ps.tags.remove(*tag_ids)
                    elif operation == 'set':
                        ps.tags.set(tag_ids)
                    
                    processed_count += 1
                    
                    # Update progress every 10 items
                    if processed_count % 10 == 0:
                        self.update_state(state='PROGRESS', meta={
                            'current': processed_count,
                            'total': total_count,
                            'processed': processed_count,
                            'errors': len(errors)
                        })
                        
                except PS.DoesNotExist:
                    errors.append(f"PS with id {ps_id} not found")
                except Exception as e:
                    errors.append(f"Error processing PS {ps_id}: {str(e)}")
        
        # Invalidate cache
        cache_service.invalidate_pattern("ps:*")
        
        result = {
            'success': True,
            'processed_count': processed_count,
            'total_count': total_count,
            'errors': errors,
            'operation': operation
        }
        
        self.update_state(state='SUCCESS', meta=result)
        logger.info(f"Batch tag processing completed: {processed_count}/{total_count} processed")
        
        return result
        
    except Exception as e:
        self.update_state(state='FAILURE', meta={'error': str(e)})
        logger.error(f"Batch tag processing failed: {str(e)}")
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='core.tasks.batch_processing.cleanup_duplicate_tags')
def cleanup_duplicate_tags(self) -> Dict[str, Any]:
    """Async task for cleaning up duplicate tags"""
    try:
        self.update_state(state='PROGRESS', meta={'current': 0, 'total': 100})
        
        from core.services.tag_service import TagService
        tag_service = TagService()
        
        # Find duplicates
        duplicates = tag_service.find_duplicate_tags()
        
        self.update_state(state='PROGRESS', meta={'current': 30, 'total': 100})
        
        # Merge duplicates
        merged_count = 0
        for duplicate_group in duplicates:
            if len(duplicate_group) > 1:
                primary_tag = duplicate_group[0]
                duplicate_tags = duplicate_group[1:]
                
                # Merge duplicates into primary tag
                for duplicate_tag in duplicate_tags:
                    # Move all PS references to primary tag
                    duplicate_tag.ps_set.update(tags=primary_tag)
                    # Delete duplicate tag
                    duplicate_tag.delete()
                    merged_count += 1
        
        self.update_state(state='PROGRESS', meta={'current': 80, 'total': 100})
        
        # Invalidate cache
        cache_service.invalidate_pattern("tag:*")
        cache_service.invalidate_pattern("ps:*")
        
        result = {
            'success': True,
            'duplicate_groups_found': len(duplicates),
            'tags_merged': merged_count
        }
        
        self.update_state(state='SUCCESS', meta=result)
        logger.info(f"Duplicate tag cleanup completed: {merged_count} tags merged")
        
        return result
        
    except Exception as e:
        self.update_state(state='FAILURE', meta={'error': str(e)})
        logger.error(f"Duplicate tag cleanup failed: {str(e)}")
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='core.tasks.monitoring.database_health_check')
def database_health_check(self) -> Dict[str, Any]:
    """Async task for database health check"""
    try:
        from django.db import connection
        from django.db.utils import OperationalError
        
        # Test database connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            result = cursor.fetchone()
        
        if result[0] != 1:
            return {'healthy': False, 'error': 'Database connection test failed'}
        
        # Check table sizes
        table_sizes = {}
        for model in [PS, Tag, QU]:
            table_sizes[model.__name__] = model.objects.count()
        
        # Check for slow queries (simplified)
        slow_queries = []
        # In a real implementation, you might query a slow query log
        
        result = {
            'healthy': True,
            'table_sizes': table_sizes,
            'slow_queries': slow_queries,
            'connection_healthy': True
        }
        
        logger.info("Database health check completed successfully")
        return result
        
    except OperationalError as e:
        logger.error(f"Database health check failed: {str(e)}")
        return {'healthy': False, 'error': f'Database operational error: {str(e)}'}
    except Exception as e:
        logger.error(f"Database health check failed: {str(e)}")
        return {'healthy': False, 'error': str(e)}


@shared_task(bind=True, name='core.tasks.monitoring.cache_health_check')
def cache_health_check(self) -> Dict[str, Any]:
    """Async task for cache health check"""
    try:
        # Use the cache service health check
        result = cache_service.health_check()
        
        # Add cache statistics
        stats = cache_service.get_stats()
        result['cache_stats'] = stats
        
        logger.info("Cache health check completed")
        return result
        
    except Exception as e:
        logger.error(f"Cache health check failed: {str(e)}")
        return {'healthy': False, 'error': str(e)}


@shared_task(bind=True, name='core.tasks.monitoring.system_health_check')
def system_health_check(self) -> Dict[str, Any]:
    """Comprehensive system health check"""
    try:
        # Run all health checks
        db_health = database_health_check.delay()
        cache_health = cache_health_check.delay()
        
        # Wait for results
        db_result = db_health.get(timeout=30)
        cache_result = cache_health.get(timeout=30)
        
        overall_healthy = (
            db_result.get('healthy', False) and 
            cache_result.get('healthy', False)
        )
        
        result = {
            'healthy': overall_healthy,
            'database': db_result,
            'cache': cache_result,
            'timestamp': self.request.utcnow().isoformat()
        }
        
        logger.info("System health check completed")
        return result
        
    except Exception as e:
        logger.error(f"System health check failed: {str(e)}")
        return {'healthy': False, 'error': str(e)}


@shared_task(bind=True, name='core.tasks.cache.rebuild_tag_ps_relationships_cache')
def rebuild_tag_ps_relationships_cache(self) -> Dict[str, Any]:
    """Background task to rebuild the tag_ps_relationships cache."""
    try:
        from core.admin.ps.optimized_filter import OptimizedTagFilter

        self.update_state(state='PROGRESS', meta={'current': 0, 'total': 100, 'message': 'Starting cache rebuild'})

        # Initialize the filter and rebuild cache
        filter_instance = OptimizedTagFilter()
        tag_ps_cache = filter_instance.build_tag_ps_cache()

        self.update_state(state='PROGRESS', meta={'current': 50, 'total': 100, 'message': 'Cache built, persisting'})

        # The build_tag_ps_cache method already persists the cache, so we're done
        result = {
            'success': True,
            'tags_cached': len(tag_ps_cache),
            'cache_size': len(str(tag_ps_cache))
        }

        self.update_state(state='SUCCESS', meta=result)
        logger.info(f"Tag-PS relationships cache rebuilt successfully: {len(tag_ps_cache)} tags cached")

        return result

    except Exception as e:
        self.update_state(state='FAILURE', meta={'error': str(e)})
        logger.error(f"Tag-PS relationships cache rebuild failed: {str(e)}")
        return {'success': False, 'error': str(e)}


# Task monitoring and metrics
@shared_task(bind=True, name='core.tasks.monitoring.collect_metrics')
def collect_metrics(self) -> Dict[str, Any]:
    """Collect system metrics for monitoring"""
    try:
        from django.db import connection
        import psutil
        import time
        
        # Database metrics
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM core_ps")
            ps_count = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM core_tag")
            tag_count = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM core_qu")
            qu_count = cursor.fetchone()[0]
        
        # System metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        # Cache metrics
        cache_stats = cache_service.get_stats()
        
        metrics = {
            'timestamp': time.time(),
            'database': {
                'ps_count': ps_count,
                'tag_count': tag_count,
                'qu_count': qu_count,
            },
            'system': {
                'cpu_percent': cpu_percent,
                'memory_percent': memory.percent,
                'disk_percent': disk.percent,
            },
            'cache': cache_stats,
        }
        
        # Store metrics in cache for monitoring
        cache_service.set('system_metrics', metrics, timeout=300, prefix="monitoring")
        
        logger.info("System metrics collected successfully")
        return metrics
        
    except Exception as e:
        logger.error(f"Metrics collection failed: {str(e)}")
        return {'error': str(e)}
