"""Database query optimizations and performance enhancements.

Features:
- Bulk operations (insert, update, delete)
- Advanced query patterns
- Query result caching
- Pagination helpers
- N+1 query prevention
- Query profiling
"""

from typing import List, Dict, Any, Optional, Tuple, Type
from datetime import datetime, timedelta
from sqlalchemy import text, func, and_, or_, desc, asc
from sqlalchemy.orm import Session, joinedload, selectinload, contains_eager
from sqlalchemy.exc import IntegrityError
import logging

from core.database import (
    Simulation,
    SimulationMetric,
    SimulationEvent,
    AgentPerformance,
    ReasoningTrace,
    Base
)
from core.cache import get_cache, cached

logger = logging.getLogger(__name__)


class BulkOperations:
    """Optimized bulk database operations."""

    @staticmethod
    def bulk_insert_metrics(
        session: Session,
        metrics: List[Dict[str, Any]]
    ) -> int:
        """Insert multiple metric records in a single transaction.

        Args:
            session: Database session
            metrics: List of metric dictionaries

        Returns:
            int: Number of records inserted
        """
        try:
            session.bulk_insert_mappings(SimulationMetric, metrics)
            session.commit()
            logger.info(f"Bulk inserted {len(metrics)} metrics")
            return len(metrics)
        except IntegrityError as e:
            session.rollback()
            logger.error(f"Bulk insert failed: {e}")
            return 0

    @staticmethod
    def bulk_insert_events(
        session: Session,
        events: List[Dict[str, Any]]
    ) -> int:
        """Insert multiple event records in a single transaction.

        Args:
            session: Database session
            events: List of event dictionaries

        Returns:
            int: Number of records inserted
        """
        try:
            session.bulk_insert_mappings(SimulationEvent, events)
            session.commit()
            logger.info(f"Bulk inserted {len(events)} events")
            return len(events)
        except IntegrityError as e:
            session.rollback()
            logger.error(f"Bulk insert failed: {e}")
            return 0

    @staticmethod
    def bulk_update_simulations(
        session: Session,
        updates: List[Dict[str, Any]]
    ) -> int:
        """Update multiple simulation records.

        Args:
            session: Database session
            updates: List of dicts with 'id' and fields to update

        Returns:
            int: Number of records updated
        """
        try:
            session.bulk_update_mappings(Simulation, updates)
            session.commit()
            logger.info(f"Bulk updated {len(updates)} simulations")
            return len(updates)
        except Exception as e:
            session.rollback()
            logger.error(f"Bulk update failed: {e}")
            return 0

    @staticmethod
    def delete_old_records(
        session: Session,
        model: Type[Base],
        days_old: int = 30,
        timestamp_field: str = 'created_at'
    ) -> int:
        """Delete records older than specified days.

        Args:
            session: Database session
            model: SQLAlchemy model class
            days_old: Delete records older than this many days
            timestamp_field: Name of timestamp field

        Returns:
            int: Number of records deleted
        """
        cutoff = datetime.utcnow() - timedelta(days=days_old)
        count = session.query(model).filter(
            getattr(model, timestamp_field) < cutoff
        ).delete()
        session.commit()
        logger.info(f"Deleted {count} old {model.__name__} records")
        return count


class OptimizedQueries:
    """Optimized database query patterns."""

    @staticmethod
    @cached(ttl=300, namespace='queries')
    def get_simulation_with_metrics(
        session: Session,
        simulation_id: int
    ) -> Optional[Simulation]:
        """Get simulation with all metrics in a single query (eager loading).

        Args:
            session: Database session
            simulation_id: Simulation ID

        Returns:
            Simulation with loaded metrics
        """
        return session.query(Simulation)\
            .options(joinedload(Simulation.metrics))\
            .filter(Simulation.id == simulation_id)\
            .first()

    @staticmethod
    @cached(ttl=300, namespace='queries')
    def get_simulations_summary(
        session: Session,
        scenario: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get simulation summary with aggregated metrics (single query).

        Args:
            session: Database session
            scenario: Filter by scenario
            status: Filter by status
            limit: Maximum results

        Returns:
            List of simulation summaries
        """
        query = session.query(
            Simulation.id,
            Simulation.scenario,
            Simulation.status,
            Simulation.started_at,
            Simulation.completed_at,
            Simulation.total_harvested,
            func.count(SimulationMetric.id).label('metric_count'),
            func.max(SimulationMetric.step).label('max_step')
        ).outerjoin(SimulationMetric)

        if scenario:
            query = query.filter(Simulation.scenario == scenario)
        if status:
            query = query.filter(Simulation.status == status)

        query = query.group_by(Simulation.id)\
            .order_by(desc(Simulation.started_at))\
            .limit(limit)

        results = []
        for row in query.all():
            results.append({
                'id': row.id,
                'scenario': row.scenario,
                'status': row.status,
                'started_at': row.started_at.isoformat() if row.started_at else None,
                'completed_at': row.completed_at.isoformat() if row.completed_at else None,
                'total_harvested': row.total_harvested,
                'metric_count': row.metric_count,
                'max_step': row.max_step
            })

        return results

    @staticmethod
    def get_metrics_range(
        session: Session,
        simulation_id: int,
        start_step: int,
        end_step: int
    ) -> List[SimulationMetric]:
        """Get metrics for a specific step range (indexed query).

        Args:
            session: Database session
            simulation_id: Simulation ID
            start_step: Start step (inclusive)
            end_step: End step (inclusive)

        Returns:
            List of metrics
        """
        return session.query(SimulationMetric)\
            .filter(
                and_(
                    SimulationMetric.simulation_id == simulation_id,
                    SimulationMetric.step >= start_step,
                    SimulationMetric.step <= end_step
                )
            )\
            .order_by(SimulationMetric.step)\
            .all()

    @staticmethod
    @cached(ttl=60, namespace='queries')
    def get_agent_performance_summary(
        session: Session,
        simulation_id: int
    ) -> List[Dict[str, Any]]:
        """Get aggregated agent performance statistics.

        Args:
            session: Database session
            simulation_id: Simulation ID

        Returns:
            List of agent performance summaries
        """
        results = session.query(
            AgentPerformance.agent_type,
            func.count(AgentPerformance.id).label('agent_count'),
            func.sum(AgentPerformance.tasks_completed).label('total_tasks'),
            func.avg(AgentPerformance.distance_traveled).label('avg_distance'),
            func.avg(AgentPerformance.success_rate).label('avg_success_rate')
        ).filter(AgentPerformance.simulation_id == simulation_id)\
         .group_by(AgentPerformance.agent_type)\
         .all()

        return [
            {
                'agent_type': r.agent_type,
                'agent_count': r.agent_count,
                'total_tasks': r.total_tasks or 0,
                'avg_distance': float(r.avg_distance or 0),
                'avg_success_rate': float(r.avg_success_rate or 0)
            }
            for r in results
        ]

    @staticmethod
    def get_recent_simulations(
        session: Session,
        hours: int = 24,
        include_metrics: bool = False
    ) -> List[Simulation]:
        """Get recent simulations with optional eager loading.

        Args:
            session: Database session
            hours: Get simulations from last N hours
            include_metrics: Whether to eager load metrics

        Returns:
            List of simulations
        """
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        query = session.query(Simulation)\
            .filter(Simulation.started_at >= cutoff)

        if include_metrics:
            # Use selectinload for better performance with collections
            query = query.options(selectinload(Simulation.metrics))

        return query.order_by(desc(Simulation.started_at)).all()

    @staticmethod
    def search_events(
        session: Session,
        simulation_id: Optional[int] = None,
        event_type: Optional[str] = None,
        agent_id: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 1000
    ) -> List[SimulationEvent]:
        """Search events with multiple filters (uses indexes).

        Args:
            session: Database session
            simulation_id: Filter by simulation
            event_type: Filter by event type
            agent_id: Filter by agent
            start_time: Filter by start time
            end_time: Filter by end time
            limit: Maximum results

        Returns:
            List of events
        """
        query = session.query(SimulationEvent)

        filters = []
        if simulation_id is not None:
            filters.append(SimulationEvent.simulation_id == simulation_id)
        if event_type:
            filters.append(SimulationEvent.event_type == event_type)
        if agent_id:
            filters.append(SimulationEvent.agent_id == agent_id)
        if start_time:
            filters.append(SimulationEvent.timestamp >= start_time)
        if end_time:
            filters.append(SimulationEvent.timestamp <= end_time)

        if filters:
            query = query.filter(and_(*filters))

        return query.order_by(desc(SimulationEvent.timestamp)).limit(limit).all()


class Pagination:
    """Pagination helpers for large result sets."""

    @staticmethod
    def paginate(
        query,
        page: int = 1,
        page_size: int = 50
    ) -> Tuple[List[Any], Dict[str, Any]]:
        """Paginate query results.

        Args:
            query: SQLAlchemy query
            page: Page number (1-indexed)
            page_size: Results per page

        Returns:
            Tuple of (results, pagination_info)
        """
        if page < 1:
            page = 1

        # Get total count
        total_count = query.count()

        # Calculate pagination
        total_pages = (total_count + page_size - 1) // page_size
        offset = (page - 1) * page_size

        # Get page results
        results = query.limit(page_size).offset(offset).all()

        pagination_info = {
            'page': page,
            'page_size': page_size,
            'total_count': total_count,
            'total_pages': total_pages,
            'has_next': page < total_pages,
            'has_prev': page > 1,
            'next_page': page + 1 if page < total_pages else None,
            'prev_page': page - 1 if page > 1 else None
        }

        return results, pagination_info

    @staticmethod
    def cursor_paginate(
        query,
        cursor_field: str,
        cursor_value: Any = None,
        limit: int = 50,
        order: str = 'desc'
    ) -> Tuple[List[Any], Optional[Any]]:
        """Cursor-based pagination for better performance on large datasets.

        Args:
            query: SQLAlchemy query
            cursor_field: Field to use for cursor
            cursor_value: Last cursor value from previous page
            limit: Results per page
            order: 'asc' or 'desc'

        Returns:
            Tuple of (results, next_cursor)
        """
        model = query.column_descriptions[0]['type']
        field = getattr(model, cursor_field)

        # Apply cursor filter
        if cursor_value is not None:
            if order == 'desc':
                query = query.filter(field < cursor_value)
            else:
                query = query.filter(field > cursor_value)

        # Order and limit
        if order == 'desc':
            query = query.order_by(desc(field))
        else:
            query = query.order_by(asc(field))

        results = query.limit(limit + 1).all()

        # Check if there are more results
        has_more = len(results) > limit
        if has_more:
            results = results[:limit]

        # Get next cursor
        next_cursor = getattr(results[-1], cursor_field) if results and has_more else None

        return results, next_cursor


class QueryProfiler:
    """Profile and analyze query performance."""

    def __init__(self, session: Session):
        self.session = session
        self.queries: List[Dict[str, Any]] = []

    def profile_query(self, query, description: str = ""):
        """Profile a query execution.

        Args:
            query: SQLAlchemy query
            description: Query description

        Returns:
            Query results
        """
        import time

        # Get SQL
        sql = str(query.statement.compile(
            dialect=self.session.bind.dialect,
            compile_kwargs={"literal_binds": True}
        ))

        # Execute and time
        start = time.time()
        results = query.all()
        duration = time.time() - start

        # Record
        self.queries.append({
            'description': description,
            'sql': sql,
            'duration': duration,
            'result_count': len(results),
            'timestamp': datetime.utcnow()
        })

        logger.info(
            f"Query '{description}' took {duration:.3f}s, "
            f"returned {len(results)} results"
        )

        return results

    def get_slow_queries(self, threshold: float = 1.0) -> List[Dict[str, Any]]:
        """Get queries slower than threshold.

        Args:
            threshold: Minimum duration in seconds

        Returns:
            List of slow queries
        """
        return [
            q for q in self.queries
            if q['duration'] > threshold
        ]

    def get_report(self) -> Dict[str, Any]:
        """Get profiling report.

        Returns:
            Profiling statistics
        """
        if not self.queries:
            return {'total_queries': 0}

        durations = [q['duration'] for q in self.queries]

        return {
            'total_queries': len(self.queries),
            'total_duration': sum(durations),
            'avg_duration': sum(durations) / len(durations),
            'max_duration': max(durations),
            'min_duration': min(durations),
            'slow_queries': len(self.get_slow_queries()),
            'queries': sorted(
                self.queries,
                key=lambda x: x['duration'],
                reverse=True
            )[:10]  # Top 10 slowest
        }


# Convenience functions

def get_paginated_simulations(
    session: Session,
    page: int = 1,
    page_size: int = 50,
    scenario: Optional[str] = None,
    status: Optional[str] = None
) -> Tuple[List[Simulation], Dict[str, Any]]:
    """Get paginated list of simulations.

    Args:
        session: Database session
        page: Page number
        page_size: Results per page
        scenario: Filter by scenario
        status: Filter by status

    Returns:
        Tuple of (simulations, pagination_info)
    """
    query = session.query(Simulation)

    if scenario:
        query = query.filter(Simulation.scenario == scenario)
    if status:
        query = query.filter(Simulation.status == status)

    query = query.order_by(desc(Simulation.started_at))

    return Pagination.paginate(query, page, page_size)


def get_metrics_with_cursor(
    session: Session,
    simulation_id: int,
    cursor_step: Optional[int] = None,
    limit: int = 100
) -> Tuple[List[SimulationMetric], Optional[int]]:
    """Get metrics with cursor-based pagination.

    Args:
        session: Database session
        simulation_id: Simulation ID
        cursor_step: Last step from previous page
        limit: Results per page

    Returns:
        Tuple of (metrics, next_cursor_step)
    """
    query = session.query(SimulationMetric)\
        .filter(SimulationMetric.simulation_id == simulation_id)

    return Pagination.cursor_paginate(
        query,
        cursor_field='step',
        cursor_value=cursor_step,
        limit=limit,
        order='asc'
    )


def execute_raw_query(
    session: Session,
    sql: str,
    params: Optional[Dict[str, Any]] = None
) -> List[Dict[str, Any]]:
    """Execute raw SQL query safely with parameters.

    Args:
        session: Database session
        sql: SQL query string
        params: Query parameters

    Returns:
        List of result dictionaries
    """
    result = session.execute(text(sql), params or {})
    return [dict(row) for row in result]
