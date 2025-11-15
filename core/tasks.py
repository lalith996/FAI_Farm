"""Celery tasks for background processing.

Tasks:
- Async simulation execution
- Metrics processing and aggregation
- Data cleanup and maintenance
- Report generation
- Health checks
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional
import logging
import traceback
import json

from celery import Task, current_task
from celery.exceptions import SoftTimeLimitExceeded

from core.celery_app import celery_app, SimulationTaskError
from core.database import DatabaseManager, Simulation, SimulationMetric
from core.logging_config import get_logger, AuditLogger
from core.metrics import MetricsCollector

logger = get_logger(__name__)
audit_logger = AuditLogger()


class CallbackTask(Task):
    """Base task with callbacks for monitoring."""

    def on_success(self, retval, task_id, args, kwargs):
        """Success callback."""
        logger.info(f"Task {task_id} completed successfully")
        audit_logger.log_action(
            action="task_completed",
            user="system",
            resource=f"task:{task_id}",
            result="success",
            details={'result': str(retval)[:200]}
        )

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Failure callback."""
        logger.error(f"Task {task_id} failed: {exc}")
        audit_logger.log_action(
            action="task_failed",
            user="system",
            resource=f"task:{task_id}",
            result="failure",
            details={
                'error': str(exc),
                'traceback': str(einfo)[:500]
            }
        )

    def on_retry(self, exc, task_id, args, kwargs, einfo):
        """Retry callback."""
        logger.warning(f"Task {task_id} retrying: {exc}")


@celery_app.task(
    bind=True,
    base=CallbackTask,
    name='core.tasks.run_simulation_async',
    max_retries=3,
    default_retry_delay=60
)
def run_simulation_async(
    self,
    scenario: str = "small",
    num_steps: int = 100,
    enable_csp: bool = True,
    enable_pddl: bool = True,
    user_id: Optional[str] = None
) -> Dict[str, Any]:
    """Run simulation asynchronously.

    Args:
        scenario: Scenario size (small/medium/large)
        num_steps: Number of simulation steps
        enable_csp: Enable CSP scheduler
        enable_pddl: Enable PDDL planner
        user_id: User who initiated the simulation

    Returns:
        dict: Simulation results
    """
    logger.info(f"Starting async simulation: scenario={scenario}, steps={num_steps}")

    # Update task state
    self.update_state(
        state='RUNNING',
        meta={
            'scenario': scenario,
            'steps': num_steps,
            'current_step': 0,
            'progress': 0
        }
    )

    try:
        # Import here to avoid circular dependencies
        from simulation.farm_model import FarmModel
        from simulation.scenarios import SCENARIO_CONFIGS

        # Get scenario configuration
        scenario_config = SCENARIO_CONFIGS.get(scenario, SCENARIO_CONFIGS["small"])

        # Initialize database
        db_manager = DatabaseManager()
        session = db_manager.get_session()

        # Create simulation record
        sim_record = Simulation(
            scenario=scenario,
            num_steps=num_steps,
            enable_csp=enable_csp,
            enable_pddl=enable_pddl,
            status='running',
            started_at=datetime.utcnow(),
            created_by=user_id
        )
        session.add(sim_record)
        session.commit()
        simulation_id = sim_record.id

        # Initialize metrics collector
        metrics = MetricsCollector()
        metrics.increment_counter('simulations_total', {'scenario': scenario, 'status': 'started'})

        # Create and run simulation
        model = FarmModel(
            grid_width=scenario_config['grid_size'][0],
            grid_height=scenario_config['grid_size'][1],
            num_plough_agents=scenario_config['num_plough_agents'],
            num_sowing_agents=scenario_config['num_sowing_agents'],
            num_water_agents=scenario_config['num_water_agents'],
            num_obstacle_agents=scenario_config['num_obstacle_agents'],
            num_harvest_agents=scenario_config['num_harvest_agents'],
            num_drone_agents=scenario_config['num_drone_agents'],
            enable_csp=enable_csp,
            enable_pddl=enable_pddl
        )

        # Run simulation with progress updates
        start_time = datetime.utcnow()

        for step in range(num_steps):
            model.step()

            # Update progress every 10 steps
            if step % 10 == 0:
                progress = int((step / num_steps) * 100)
                self.update_state(
                    state='RUNNING',
                    meta={
                        'scenario': scenario,
                        'steps': num_steps,
                        'current_step': step,
                        'progress': progress,
                        'total_harvested': model.total_harvested
                    }
                )

                # Store intermediate metrics
                metric_record = SimulationMetric(
                    simulation_id=simulation_id,
                    step=step,
                    total_harvested=model.total_harvested,
                    cells_ploughed=sum(1 for cell in model.cells if cell.state.value == 'ploughed'),
                    cells_sown=sum(1 for cell in model.cells if cell.state.value == 'sown'),
                    cells_growing=sum(1 for cell in model.cells if cell.state.value == 'growing'),
                    cells_harvested=sum(1 for cell in model.cells if cell.state.value == 'harvested'),
                    active_agents=len(model.schedule.agents),
                    timestamp=datetime.utcnow()
                )
                session.add(metric_record)

        session.commit()

        # Calculate final results
        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()

        final_results = {
            'simulation_id': simulation_id,
            'scenario': scenario,
            'num_steps': num_steps,
            'total_harvested': model.total_harvested,
            'duration_seconds': duration,
            'cells_harvested': sum(1 for cell in model.cells if cell.state.value == 'harvested'),
            'efficiency': model.total_harvested / num_steps if num_steps > 0 else 0,
            'reasoning_trace_count': len(model.master_agent.reasoning_trace),
            'tasks_completed': sum(
                agent.tasks_completed
                for agent in model.schedule.agents
                if hasattr(agent, 'tasks_completed')
            )
        }

        # Update simulation record
        sim_record.status = 'completed'
        sim_record.completed_at = end_time
        sim_record.total_harvested = model.total_harvested
        sim_record.duration_seconds = duration
        sim_record.results = json.dumps(final_results)
        session.commit()

        # Update metrics
        metrics.increment_counter('simulations_total', {'scenario': scenario, 'status': 'completed'})
        metrics.observe_histogram('simulation_duration_seconds', duration, {'scenario': scenario})

        # Audit log
        audit_logger.log_action(
            action="simulation_completed",
            user=user_id or "system",
            resource=f"simulation:{simulation_id}",
            result="success",
            details=final_results
        )

        logger.info(f"Simulation {simulation_id} completed: {final_results}")

        return final_results

    except SoftTimeLimitExceeded:
        logger.error("Simulation exceeded time limit")
        if 'sim_record' in locals():
            sim_record.status = 'timeout'
            sim_record.completed_at = datetime.utcnow()
            session.commit()
        raise SimulationTaskError("Simulation timeout")

    except Exception as e:
        logger.error(f"Simulation failed: {e}\n{traceback.format_exc()}")
        if 'sim_record' in locals():
            sim_record.status = 'failed'
            sim_record.completed_at = datetime.utcnow()
            sim_record.error_message = str(e)
            session.commit()

        # Retry on transient errors
        if self.request.retries < self.max_retries:
            raise self.retry(exc=e, countdown=60 * (self.request.retries + 1))

        raise SimulationTaskError(f"Simulation failed: {e}")

    finally:
        if 'session' in locals():
            session.close()


@celery_app.task(name='core.tasks.process_metrics')
def process_metrics(simulation_id: int) -> Dict[str, Any]:
    """Process and aggregate metrics for a simulation.

    Args:
        simulation_id: Simulation ID

    Returns:
        dict: Aggregated metrics
    """
    logger.info(f"Processing metrics for simulation {simulation_id}")

    db_manager = DatabaseManager()
    session = db_manager.get_session()

    try:
        # Get all metrics for simulation
        metrics = session.query(SimulationMetric).filter_by(
            simulation_id=simulation_id
        ).order_by(SimulationMetric.step).all()

        if not metrics:
            return {'error': 'No metrics found'}

        # Aggregate metrics
        aggregated = {
            'simulation_id': simulation_id,
            'total_steps': len(metrics),
            'final_harvested': metrics[-1].total_harvested if metrics else 0,
            'avg_harvested_per_step': sum(m.total_harvested for m in metrics) / len(metrics),
            'peak_active_agents': max(m.active_agents for m in metrics),
            'avg_active_agents': sum(m.active_agents for m in metrics) / len(metrics),
        }

        logger.info(f"Metrics processed: {aggregated}")
        return aggregated

    finally:
        session.close()


@celery_app.task(name='core.tasks.aggregate_metrics')
def aggregate_metrics() -> Dict[str, Any]:
    """Aggregate metrics across all recent simulations.

    Returns:
        dict: Aggregated statistics
    """
    logger.info("Aggregating system-wide metrics")

    db_manager = DatabaseManager()
    session = db_manager.get_session()

    try:
        # Get simulations from last 24 hours
        cutoff = datetime.utcnow() - timedelta(hours=24)
        recent_sims = session.query(Simulation).filter(
            Simulation.started_at >= cutoff
        ).all()

        stats = {
            'period': '24h',
            'total_simulations': len(recent_sims),
            'completed': sum(1 for s in recent_sims if s.status == 'completed'),
            'failed': sum(1 for s in recent_sims if s.status == 'failed'),
            'running': sum(1 for s in recent_sims if s.status == 'running'),
            'total_harvested': sum(s.total_harvested or 0 for s in recent_sims),
            'avg_duration': sum(
                s.duration_seconds or 0 for s in recent_sims if s.duration_seconds
            ) / max(len([s for s in recent_sims if s.duration_seconds]), 1)
        }

        logger.info(f"System-wide metrics: {stats}")
        return stats

    finally:
        session.close()


@celery_app.task(name='core.tasks.cleanup_old_data')
def cleanup_old_data(days: int = 30) -> Dict[str, int]:
    """Clean up old simulation data.

    Args:
        days: Delete data older than this many days

    Returns:
        dict: Cleanup statistics
    """
    logger.info(f"Cleaning up data older than {days} days")

    db_manager = DatabaseManager()
    session = db_manager.get_session()

    try:
        cutoff = datetime.utcnow() - timedelta(days=days)

        # Delete old simulations and their metrics (cascade)
        deleted_sims = session.query(Simulation).filter(
            Simulation.started_at < cutoff
        ).delete()

        session.commit()

        stats = {
            'cutoff_date': cutoff.isoformat(),
            'deleted_simulations': deleted_sims,
        }

        logger.info(f"Cleanup complete: {stats}")
        audit_logger.log_action(
            action="data_cleanup",
            user="system",
            resource="database",
            result="success",
            details=stats
        )

        return stats

    finally:
        session.close()


@celery_app.task(name='core.tasks.generate_report')
def generate_report(
    simulation_id: int,
    report_type: str = 'summary'
) -> Dict[str, Any]:
    """Generate report for a simulation.

    Args:
        simulation_id: Simulation ID
        report_type: Type of report (summary/detailed/performance)

    Returns:
        dict: Report data
    """
    logger.info(f"Generating {report_type} report for simulation {simulation_id}")

    db_manager = DatabaseManager()
    session = db_manager.get_session()

    try:
        sim = session.query(Simulation).get(simulation_id)
        if not sim:
            return {'error': 'Simulation not found'}

        metrics = session.query(SimulationMetric).filter_by(
            simulation_id=simulation_id
        ).order_by(SimulationMetric.step).all()

        report = {
            'simulation_id': simulation_id,
            'report_type': report_type,
            'generated_at': datetime.utcnow().isoformat(),
            'simulation': {
                'scenario': sim.scenario,
                'status': sim.status,
                'started_at': sim.started_at.isoformat() if sim.started_at else None,
                'completed_at': sim.completed_at.isoformat() if sim.completed_at else None,
                'duration_seconds': sim.duration_seconds,
                'total_harvested': sim.total_harvested,
            },
            'metrics_count': len(metrics),
        }

        if report_type == 'detailed' and metrics:
            report['detailed_metrics'] = [
                {
                    'step': m.step,
                    'harvested': m.total_harvested,
                    'ploughed': m.cells_ploughed,
                    'sown': m.cells_sown,
                    'growing': m.cells_growing,
                }
                for m in metrics
            ]

        logger.info(f"Report generated for simulation {simulation_id}")
        return report

    finally:
        session.close()


@celery_app.task(name='core.tasks.system_health_check')
def system_health_check() -> Dict[str, Any]:
    """Perform system health check.

    Returns:
        dict: Health status
    """
    logger.info("Performing system health check")

    health = {
        'timestamp': datetime.utcnow().isoformat(),
        'status': 'healthy',
        'checks': {}
    }

    # Check database
    try:
        db_manager = DatabaseManager()
        session = db_manager.get_session()
        session.execute('SELECT 1')
        session.close()
        health['checks']['database'] = 'ok'
    except Exception as e:
        health['checks']['database'] = f'error: {e}'
        health['status'] = 'unhealthy'

    # Check Redis
    try:
        from core.cache import get_cache
        cache = get_cache()
        if cache.redis:
            cache.redis.ping()
            health['checks']['redis'] = 'ok'
        else:
            health['checks']['redis'] = 'not configured'
    except Exception as e:
        health['checks']['redis'] = f'error: {e}'
        health['status'] = 'degraded'

    # Check Celery workers
    try:
        from core.celery_app import get_worker_stats
        stats = get_worker_stats()
        worker_count = len(stats.get('stats', {}))
        health['checks']['celery_workers'] = f'{worker_count} active'
        if worker_count == 0:
            health['status'] = 'degraded'
    except Exception as e:
        health['checks']['celery_workers'] = f'error: {e}'

    logger.info(f"Health check complete: {health['status']}")
    return health
