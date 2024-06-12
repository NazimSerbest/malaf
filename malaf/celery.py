import os
from celery import Celery
from django.conf import settings

# Set the default Django settings module for the 'celery' program.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')

app = Celery('malaf')

# Using a string here means the worker doesn't have to serialize
# the configuration object to child processes.
app.config_from_object('django.conf:settings', namespace='CELERY')

# Load task modules from all registered Django apps.
app.autodiscover_tasks(lambda: settings.INSTALLED_APPS)

# Celery configuration
app.conf.update(
    # Broker settings
    broker_url=getattr(settings, 'CELERY_BROKER_URL', 'redis://localhost:6379/1'),
    result_backend=getattr(settings, 'CELERY_RESULT_BACKEND', 'redis://localhost:6379/2'),
    
    # Task settings
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    
    # Worker settings
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    worker_disable_rate_limits=True,
    
    # Task routing
    task_routes={
        'core.tasks.*': {'queue': 'default'},
        'core.tasks.import_export.*': {'queue': 'import_export'},
        'core.tasks.batch_processing.*': {'queue': 'batch_processing'},
    },
    
    # Task execution settings
    task_always_eager=getattr(settings, 'CELERY_TASK_ALWAYS_EAGER', False),
    task_eager_propagates=True,
    
    # Result settings
    result_expires=3600,  # 1 hour
    result_persistent=True,
    
    # Monitoring
    worker_send_task_events=True,
    task_send_sent_event=True,
    
    # Error handling
    task_reject_on_worker_lost=True,
    task_acks_late=True,
    
    # Performance
    worker_concurrency=getattr(settings, 'CELERY_WORKER_CONCURRENCY', 4),
    task_compression='gzip',
    result_compression='gzip',
)


@app.task(bind=True)
def debug_task(self):
    


# Health check task
@app.task(bind=True, name='health_check')
def health_check_task(self):
    """Simple health check task"""
    return {
        'status': 'healthy',
        'task_id': self.request.id,
        'worker': self.request.hostname
    }


# Error handling
@app.task(bind=True)
def error_handler(self, sender, task_id, exception, args, kwargs, einfo, **kw):
    """Handle task errors"""
    from django.core.mail import mail_admins
    
    subject = f'Celery task {task_id} failed'
    message = f"""
    Task: {sender}
    Task ID: {task_id}
    Exception: {exception}
    Args: {args}
    Kwargs: {kwargs}
    """
    
    # Send email notification for critical errors
    if getattr(settings, 'CELERY_SEND_ERROR_EMAILS', False):
        mail_admins(subject, message)
    
    # Log the error
    import logging
    logger = logging.getLogger('celery')
    logger.error(f"Task {task_id} failed: {exception}", exc_info=einfo)
