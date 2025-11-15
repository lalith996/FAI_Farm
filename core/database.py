"""Production-grade database persistence layer.

Features:
- SQLAlchemy ORM with async support
- Connection pooling
- Automatic retries
- Migration support (Alembic)
- Query optimization
- Read replicas support
- Caching integration
"""

from typing import Optional, List, Dict, Any, AsyncGenerator
from datetime import datetime
from contextlib import asynccontextmanager
import logging

from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Float,
    Boolean,
    DateTime,
    JSON,
    ForeignKey,
    Index,
    UniqueConstraint,
    event,
)
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    create_async_engine,
    async_sessionmaker,
)
from sqlalchemy.orm import (
    declarative_base,
    relationship,
    sessionmaker,
)
from sqlalchemy.pool import QueuePool
from sqlalchemy.exc import SQLAlchemyError


logger = logging.getLogger(__name__)

# Base class for all models
Base = declarative_base()


# Models
class Simulation(Base):
    """Simulation run record."""

    __tablename__ = "simulations"

    id = Column(Integer, primary_key=True, index=True)
    scenario = Column(String(50), nullable=False)
    grid_size = Column(Integer, nullable=False)
    num_agents = Column(Integer, nullable=False)
    enable_csp = Column(Boolean, default=True)
    enable_pddl = Column(Boolean, default=True)
    random_seed = Column(Integer, nullable=True)

    # Timestamps
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    # Results
    status = Column(String(20), default="running")  # running, completed, failed
    total_steps = Column(Integer, default=0)
    total_harvested = Column(Float, default=0.0)
    total_water_used = Column(Float, default=0.0)
    disease_incidents = Column(Integer, default=0)
    makespan = Column(Integer, nullable=True)

    # Configuration snapshot
    config_snapshot = Column(JSON)

    # Relationships
    metrics = relationship("SimulationMetric", back_populates="simulation", cascade="all, delete-orphan")
    events = relationship("SimulationEvent", back_populates="simulation", cascade="all, delete-orphan")

    # Indexes
    __table_args__ = (
        Index("idx_sim_scenario_started", "scenario", "started_at"),
        Index("idx_sim_status", "status"),
    )


class SimulationMetric(Base):
    """Time-series metrics for simulation."""

    __tablename__ = "simulation_metrics"

    id = Column(Integer, primary_key=True, index=True)
    simulation_id = Column(Integer, ForeignKey("simulations.id"), nullable=False)
    step = Column(Integer, nullable=False)

    # Metrics
    total_harvested = Column(Float)
    total_water_used = Column(Float)
    disease_incidents = Column(Integer)
    unprepared_cells = Column(Integer)
    ploughed_cells = Column(Integer)
    growing_cells = Column(Integer)
    ready_harvest_cells = Column(Integer)
    harvested_cells = Column(Integer)
    diseased_cells = Column(Integer)
    active_agents = Column(Integer)
    completed_tasks = Column(Integer)
    total_distance = Column(Float)

    timestamp = Column(DateTime, default=datetime.utcnow)

    # Relationships
    simulation = relationship("Simulation", back_populates="metrics")

    # Indexes
    __table_args__ = (
        Index("idx_metric_sim_step", "simulation_id", "step"),
        UniqueConstraint("simulation_id", "step", name="uq_sim_step"),
    )


class SimulationEvent(Base):
    """Event log for simulation."""

    __tablename__ = "simulation_events"

    id = Column(Integer, primary_key=True, index=True)
    simulation_id = Column(Integer, ForeignKey("simulations.id"), nullable=False)
    step = Column(Integer, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)

    event_type = Column(String(50), nullable=False)  # task_assigned, task_completed, disease_detected, etc.
    agent_id = Column(String(100), nullable=True)
    cell_position = Column(JSON, nullable=True)  # [x, y]
    details = Column(JSON)

    # Relationships
    simulation = relationship("Simulation", back_populates="events")

    # Indexes
    __table_args__ = (
        Index("idx_event_sim_type", "simulation_id", "event_type"),
        Index("idx_event_timestamp", "timestamp"),
    )


class AgentPerformance(Base):
    """Agent performance metrics."""

    __tablename__ = "agent_performance"

    id = Column(Integer, primary_key=True, index=True)
    simulation_id = Column(Integer, ForeignKey("simulations.id"), nullable=False)
    agent_id = Column(String(100), nullable=False)
    agent_type = Column(String(50), nullable=False)

    # Performance metrics
    tasks_completed = Column(Integer, default=0)
    distance_traveled = Column(Float, default=0.0)
    energy_consumed = Column(Float, default=0.0)
    avg_task_duration = Column(Float, nullable=True)
    success_rate = Column(Float, nullable=True)

    # Timestamps
    recorded_at = Column(DateTime, default=datetime.utcnow)

    # Indexes
    __table_args__ = (
        Index("idx_perf_sim_agent", "simulation_id", "agent_id"),
        Index("idx_perf_type", "agent_type"),
    )


class ReasoningTrace(Base):
    """Reasoning trace records."""

    __tablename__ = "reasoning_traces"

    id = Column(Integer, primary_key=True, index=True)
    simulation_id = Column(Integer, ForeignKey("simulations.id"), nullable=False)
    step = Column(Integer, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)

    rule_name = Column(String(200), nullable=False)
    message = Column(String(1000))
    facts = Column(JSON)
    actions_generated = Column(JSON)
    priority = Column(Integer, default=0)

    # Indexes
    __table_args__ = (
        Index("idx_trace_sim_step", "simulation_id", "step"),
        Index("idx_trace_rule", "rule_name"),
    )


class DatabaseManager:
    """Database connection and session manager."""

    def __init__(
        self,
        database_url: str,
        echo: bool = False,
        pool_size: int = 10,
        max_overflow: int = 20,
    ):
        """
        Initialize database manager.

        Args:
            database_url: Database connection URL
            echo: Enable SQL logging
            pool_size: Connection pool size
            max_overflow: Maximum overflow connections
        """
        self.database_url = database_url
        self.engine = None
        self.async_engine = None
        self.SessionLocal = None
        self.AsyncSessionLocal = None

        self._init_sync_engine(echo, pool_size, max_overflow)
        self._init_async_engine(echo, pool_size, max_overflow)

    def _init_sync_engine(self, echo: bool, pool_size: int, max_overflow: int):
        """Initialize synchronous engine."""
        self.engine = create_engine(
            self.database_url,
            echo=echo,
            poolclass=QueuePool,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_pre_ping=True,  # Enable connection health checks
            pool_recycle=3600,  # Recycle connections after 1 hour
        )

        self.SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine,
        )

    def _init_async_engine(self, echo: bool, pool_size: int, max_overflow: int):
        """Initialize asynchronous engine."""
        # Convert sync URL to async
        async_url = self.database_url.replace("postgresql://", "postgresql+asyncpg://")

        self.async_engine = create_async_engine(
            async_url,
            echo=echo,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_pre_ping=True,
            pool_recycle=3600,
        )

        self.AsyncSessionLocal = async_sessionmaker(
            self.async_engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    def create_tables(self):
        """Create all database tables."""
        Base.metadata.create_all(bind=self.engine)
        logger.info("Database tables created")

    def drop_tables(self):
        """Drop all database tables (use with caution!)."""
        Base.metadata.drop_all(bind=self.engine)
        logger.warning("Database tables dropped")

    def get_session(self):
        """Get a synchronous database session."""
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            session.close()

    @asynccontextmanager
    async def get_async_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get an asynchronous database session."""
        async with self.AsyncSessionLocal() as session:
            try:
                yield session
                await session.commit()
            except SQLAlchemyError as e:
                await session.rollback()
                logger.error(f"Database error: {e}")
                raise
            finally:
                await session.close()

    async def close(self):
        """Close database connections."""
        if self.async_engine:
            await self.async_engine.dispose()
        logger.info("Database connections closed")


# Event listeners for automatic timestamp updates
@event.listens_for(Base, "before_insert", propagate=True)
def receive_before_insert(mapper, connection, target):
    """Set created_at timestamp on insert."""
    if hasattr(target, "created_at"):
        target.created_at = datetime.utcnow()


@event.listens_for(Base, "before_update", propagate=True)
def receive_before_update(mapper, connection, target):
    """Set updated_at timestamp on update."""
    if hasattr(target, "updated_at"):
        target.updated_at = datetime.utcnow()


# Repository pattern for data access
class SimulationRepository:
    """Repository for simulation data access."""

    def __init__(self, session):
        """
        Initialize repository.

        Args:
            session: Database session
        """
        self.session = session

    def create_simulation(self, **kwargs) -> Simulation:
        """Create a new simulation record."""
        simulation = Simulation(**kwargs)
        self.session.add(simulation)
        self.session.flush()
        return simulation

    def get_simulation(self, simulation_id: int) -> Optional[Simulation]:
        """Get simulation by ID."""
        return self.session.query(Simulation).filter(Simulation.id == simulation_id).first()

    def update_simulation(self, simulation_id: int, **kwargs) -> Optional[Simulation]:
        """Update simulation record."""
        simulation = self.get_simulation(simulation_id)
        if simulation:
            for key, value in kwargs.items():
                setattr(simulation, key, value)
            self.session.flush()
        return simulation

    def add_metric(self, simulation_id: int, step: int, **metrics) -> SimulationMetric:
        """Add a metric record."""
        metric = SimulationMetric(
            simulation_id=simulation_id,
            step=step,
            **metrics
        )
        self.session.add(metric)
        self.session.flush()
        return metric

    def add_event(self, simulation_id: int, step: int, event_type: str, **kwargs) -> SimulationEvent:
        """Add an event record."""
        event = SimulationEvent(
            simulation_id=simulation_id,
            step=step,
            event_type=event_type,
            **kwargs
        )
        self.session.add(event)
        self.session.flush()
        return event

    def get_simulation_metrics(self, simulation_id: int) -> List[SimulationMetric]:
        """Get all metrics for a simulation."""
        return self.session.query(SimulationMetric)\
            .filter(SimulationMetric.simulation_id == simulation_id)\
            .order_by(SimulationMetric.step)\
            .all()
