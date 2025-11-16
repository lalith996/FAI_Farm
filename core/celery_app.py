"""Celery application for distributed task queue.

Features:
- Async simulation execution
- Background job processing
- Scheduled tasks
- Task monitoring and retries
- Result backend (Redis)
"""

from celery import Celery
from celery.schedules import crontab
from kombu import Exchange, Queue
import logging

from config import get_config

logger = logging.getLogger(__name__)
config = get_config()

# Initialize Celery app
celery_app = Celery(
    'fai_farm',
    broker=f'redis://:{config.redis.password}@{config.redis.host}:{config.redis.port}/0',
    backend=f'redis://:{config.redis.password}@{config.redis.host}:{config.redis.port}/1'
)

# Celery configuration
celery_app.conf.update(
    # Task settings
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,

    # Task execution
    task_track_started=True,
    task_time_limit=3600,  # 1 hour max
    task_soft_time_limit=3300,  # 55 minutes soft limit
    task_acks_late=True,  # Acknowledge after completion
    worker_prefetch_multiplier=4,  # Prefetch 4 tasks per worker

    # Retry settings
    task_default_retry_delay=60,  # 1 minute
    task_max_retries=3,

    # Result backend
    result_expires=3600,  # Results expire after 1 hour
    result_backend_transport_options={
        'master_name': 'mymaster',
    },

    # Performance
    worker_disable_rate_limits=True,
    worker_max_tasks_per_child=1000,  # Restart worker after 1000 tasks

    # Monitoring
    worker_send_task_events=True,
    task_send_sent_event=True,
)

# Task routing
celery_app.conf.task_routes = {
    'core.tasks.run_simulation_async': {'queue': 'simulations'},
    'core.tasks.process_metrics': {'queue': 'metrics'},
    'core.tasks.cleanup_old_data': {'queue': 'maintenance'},
    'core.tasks.generate_report': {'queue': 'reports'},
}

# Queue configuration
celery_app.conf.task_queues = (
    Queue('simulations', Exchange('simulations'), routing_key='simulation.*'),
    Queue('metrics', Exchange('metrics'), routing_key='metric.*'),
    Queue('maintenance', Exchange('maintenance'), routing_key='maintenance.*'),
    Queue('reports', Exchange('reports'), routing_key='report.*'),
    Queue('default', Exchange('default'), routing_key='default'),
)

# Scheduled tasks (Celery Beat)
celery_app.conf.beat_schedule = {
    'cleanup-old-data-daily': {
        'task': 'core.tasks.cleanup_old_data',
        'schedule': crontab(hour=2, minute=0),  # Run at 2 AM daily
        'options': {'queue': 'maintenance'}
    },
    'aggregate-metrics-hourly': {
        'task': 'core.tasks.aggregate_metrics',
        'schedule': crontab(minute=0),  # Every hour
        'options': {'queue': 'metrics'}
    },
    'health-check-every-5min': {
        'task': 'core.tasks.system_health_check',
        'schedule': 300.0,  # 5 minutes
        'options': {'queue': 'maintenance'}
    },
}


class TaskError(Exception):
    """Base exception for task errors."""
    pass


class SimulationTaskError(TaskError):
    """Simulation task specific error."""
    pass


def get_celery_app():
    """Get Celery application instance.

    Returns:
        Celery: Configured Celery app
    """
    return celery_app


def get_task_status(task_id: str) -> dict:
    """Get status of a Celery task.

    Args:
        task_id: Task ID

    Returns:
        dict: Task status information
    """
    from celery.result import AsyncResult

    result = AsyncResult(task_id, app=celery_app)

    return {
        'task_id': task_id,
        'status': result.state,
        'ready': result.ready(),
        'successful': result.successful() if result.ready() else None,
        'result': result.result if result.ready() else None,
        'error': str(result.info) if result.failed() else None,
        'traceback': result.traceback if result.failed() else None,
    }


def revoke_task(task_id: str, terminate: bool = False) -> bool:
    """Revoke (cancel) a task.

    Args:
        task_id: Task ID to revoke
        terminate: If True, terminate the task immediately

    Returns:
        bool: True if task was revoked
    """
    try:
        celery_app.control.revoke(task_id, terminate=terminate, signal='SIGTERM')
        logger.info(f"Task {task_id} revoked (terminate={terminate})")
        return True
    except Exception as e:
        logger.error(f"Failed to revoke task {task_id}: {e}")
        return False


def get_active_tasks() -> list:
    """Get list of currently active tasks.

    Returns:
        list: Active task information
    """
    inspect = celery_app.control.inspect()
    active = inspect.active()

    if not active:
        return []

    tasks = []
    for worker, task_list in active.items():
        for task in task_list:
            tasks.append({
                'worker': worker,
                'task_id': task['id'],
                'name': task['name'],
                'args': task['args'],
                'kwargs': task['kwargs'],
            })

    return tasks


def get_worker_stats() -> dict:
    """Get statistics about Celery workers.

    Returns:
        dict: Worker statistics
    """
    inspect = celery_app.control.inspect()

    return {
        'active': inspect.active(),
        'scheduled': inspect.scheduled(),
        'reserved': inspect.reserved(),
        'stats': inspect.stats(),
        'registered': inspect.registered(),
    }
