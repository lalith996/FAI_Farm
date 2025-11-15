"""FastAPI application with async endpoints.

Features:
- Async simulation execution via Celery
- Real-time WebSocket updates
- Paginated results
- Response compression
- Rate limiting
- OpenAPI documentation
"""

from typing import Optional, List
from datetime import datetime

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException, Query, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from celery.result import AsyncResult

from core.celery_app import get_celery_app
from core.tasks import run_simulation_async, get_task_status
from core.websocket import get_connection_manager, get_broadcaster, handle_websocket_message
from core.database import DatabaseManager, Simulation
from core.db_optimization import get_paginated_simulations, OptimizedQueries, Pagination
from core.middleware import setup_middleware
from core.metrics import MetricsCollector
from core.logging_config import get_logger
from config import get_config

# Initialize app
app = FastAPI(
    title="FAI-Farm API",
    description="Production-grade multi-agent farming simulation platform",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Setup middleware
setup_middleware(app)

# Include routers
from api.ml_endpoints import router as ml_router
from api.analytics_endpoints import router as analytics_router

app.include_router(ml_router)
app.include_router(analytics_router)

# Initialize components
config = get_config()
logger = get_logger(__name__)
metrics = MetricsCollector()
celery_app = get_celery_app()


# Pydantic models
class SimulationCreateRequest(BaseModel):
    """Request to create a simulation."""
    scenario: str = Field(..., description="Scenario size (small/medium/large)")
    num_steps: int = Field(100, ge=1, le=10000, description="Number of simulation steps")
    enable_csp: bool = Field(True, description="Enable CSP scheduler")
    enable_pddl: bool = Field(True, description="Enable PDDL planner")

    class Config:
        json_schema_extra = {
            "example": {
                "scenario": "medium",
                "num_steps": 200,
                "enable_csp": True,
                "enable_pddl": True
            }
        }


class SimulationResponse(BaseModel):
    """Simulation information."""
    simulation_id: Optional[int] = None
    task_id: str
    status: str
    scenario: str
    num_steps: int
    message: str


class TaskStatusResponse(BaseModel):
    """Task status information."""
    task_id: str
    status: str
    ready: bool
    successful: Optional[bool] = None
    result: Optional[dict] = None
    error: Optional[str] = None


class PaginatedResponse(BaseModel):
    """Paginated response wrapper."""
    items: List[dict]
    page: int
    page_size: int
    total_count: int
    total_pages: int
    has_next: bool
    has_prev: bool


# Dependency injection
def get_db():
    """Get database session."""
    db_manager = DatabaseManager(config.database.url)
    session = db_manager.get_session()
    try:
        yield session
    finally:
        session.close()


# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "2.0.0"
    }


# Metrics endpoint
@app.get("/metrics")
async def get_metrics():
    """Prometheus metrics endpoint."""
    from core.metrics import get_metrics_text
    return get_metrics_text()


# Simulation endpoints
@app.post("/api/simulations", response_model=SimulationResponse, status_code=202)
async def create_simulation(
    request: SimulationCreateRequest,
    background_tasks: BackgroundTasks
):
    """Create and start a new simulation asynchronously.

    The simulation runs in the background via Celery.
    Use the returned task_id to check status.

    Args:
        request: Simulation configuration

    Returns:
        Simulation and task information
    """
    logger.info(f"Creating simulation: {request.scenario}")

    # Start async task
    task = run_simulation_async.delay(
        scenario=request.scenario,
        num_steps=request.num_steps,
        enable_csp=request.enable_csp,
        enable_pddl=request.enable_pddl
    )

    metrics.increment_counter('api_simulations_created', {'scenario': request.scenario})

    return SimulationResponse(
        task_id=task.id,
        status='pending',
        scenario=request.scenario,
        num_steps=request.num_steps,
        message=f"Simulation started. Use task_id {task.id} to check status."
    )


@app.get("/api/simulations", response_model=PaginatedResponse)
async def list_simulations(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Results per page"),
    scenario: Optional[str] = Query(None, description="Filter by scenario"),
    status: Optional[str] = Query(None, description="Filter by status"),
    db=Depends(get_db)
):
    """Get paginated list of simulations.

    Supports filtering by scenario and status.

    Args:
        page: Page number (1-indexed)
        page_size: Results per page
        scenario: Filter by scenario type
        status: Filter by simulation status
        db: Database session

    Returns:
        Paginated simulation list
    """
    simulations, pagination_info = get_paginated_simulations(
        db,
        page=page,
        page_size=page_size,
        scenario=scenario,
        status=status
    )

    items = [
        {
            'id': sim.id,
            'scenario': sim.scenario,
            'status': sim.status,
            'started_at': sim.started_at.isoformat() if sim.started_at else None,
            'completed_at': sim.completed_at.isoformat() if sim.completed_at else None,
            'total_harvested': sim.total_harvested,
            'num_steps': sim.num_steps
        }
        for sim in simulations
    ]

    return PaginatedResponse(
        items=items,
        **pagination_info
    )


@app.get("/api/simulations/{simulation_id}")
async def get_simulation(
    simulation_id: int,
    include_metrics: bool = Query(False, description="Include metrics data"),
    db=Depends(get_db)
):
    """Get simulation details.

    Args:
        simulation_id: Simulation ID
        include_metrics: Whether to include metrics
        db: Database session

    Returns:
        Simulation details

    Raises:
        HTTPException: If simulation not found
    """
    if include_metrics:
        sim = OptimizedQueries.get_simulation_with_metrics(db, simulation_id)
    else:
        sim = db.query(Simulation).filter(Simulation.id == simulation_id).first()

    if not sim:
        raise HTTPException(status_code=404, detail="Simulation not found")

    response = {
        'id': sim.id,
        'scenario': sim.scenario,
        'status': sim.status,
        'started_at': sim.started_at.isoformat() if sim.started_at else None,
        'completed_at': sim.completed_at.isoformat() if sim.completed_at else None,
        'total_harvested': sim.total_harvested,
        'num_steps': sim.num_steps,
        'enable_csp': sim.enable_csp,
        'enable_pddl': sim.enable_pddl
    }

    if include_metrics and sim.metrics:
        response['metrics'] = [
            {
                'step': m.step,
                'total_harvested': m.total_harvested,
                'active_agents': m.active_agents,
            }
            for m in sim.metrics
        ]

    return response


@app.get("/api/simulations/{simulation_id}/metrics")
async def get_simulation_metrics(
    simulation_id: int,
    start_step: Optional[int] = Query(None, description="Start step"),
    end_step: Optional[int] = Query(None, description="End step"),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=1000),
    db=Depends(get_db)
):
    """Get simulation metrics with optional filtering.

    Args:
        simulation_id: Simulation ID
        start_step: Filter start step
        end_step: Filter end step
        page: Page number
        page_size: Results per page
        db: Database session

    Returns:
        Paginated metrics
    """
    sim = db.query(Simulation).filter(Simulation.id == simulation_id).first()
    if not sim:
        raise HTTPException(status_code=404, detail="Simulation not found")

    if start_step is not None and end_step is not None:
        metrics_list = OptimizedQueries.get_metrics_range(
            db, simulation_id, start_step, end_step
        )
        # Manual pagination for range query
        total = len(metrics_list)
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        paginated_metrics = metrics_list[start_idx:end_idx]

        pagination_info = {
            'page': page,
            'page_size': page_size,
            'total_count': total,
            'total_pages': (total + page_size - 1) // page_size,
            'has_next': end_idx < total,
            'has_prev': page > 1
        }
    else:
        from core.db_optimization import get_metrics_with_cursor
        paginated_metrics, next_cursor = get_metrics_with_cursor(
            db, simulation_id, limit=page_size
        )
        pagination_info = {
            'page': page,
            'page_size': page_size,
            'next_cursor': next_cursor
        }

    items = [
        {
            'step': m.step,
            'total_harvested': m.total_harvested,
            'cells_ploughed': m.cells_ploughed,
            'cells_sown': m.cells_sown,
            'cells_growing': m.cells_growing,
            'cells_harvested': m.cells_harvested,
            'active_agents': m.active_agents,
            'timestamp': m.timestamp.isoformat() if m.timestamp else None
        }
        for m in paginated_metrics
    ]

    return {
        'simulation_id': simulation_id,
        'items': items,
        **pagination_info
    }


@app.get("/api/simulations/{simulation_id}/summary")
async def get_simulation_summary(
    simulation_id: int,
    db=Depends(get_db)
):
    """Get simulation summary with aggregated statistics.

    Args:
        simulation_id: Simulation ID
        db: Database session

    Returns:
        Simulation summary with aggregated metrics
    """
    sim = db.query(Simulation).filter(Simulation.id == simulation_id).first()
    if not sim:
        raise HTTPException(status_code=404, detail="Simulation not found")

    # Get agent performance summary
    agent_summary = OptimizedQueries.get_agent_performance_summary(db, simulation_id)

    return {
        'simulation': {
            'id': sim.id,
            'scenario': sim.scenario,
            'status': sim.status,
            'total_harvested': sim.total_harvested,
            'duration_seconds': sim.duration_seconds
        },
        'agent_performance': agent_summary
    }


# Task management endpoints
@app.get("/api/tasks/{task_id}", response_model=TaskStatusResponse)
async def get_task(task_id: str):
    """Get status of a Celery task.

    Args:
        task_id: Task ID

    Returns:
        Task status information
    """
    status_info = get_task_status(task_id)
    return TaskStatusResponse(**status_info)


@app.post("/api/tasks/{task_id}/cancel")
async def cancel_task(task_id: str):
    """Cancel a running task.

    Args:
        task_id: Task ID to cancel

    Returns:
        Cancellation status
    """
    from core.celery_app import revoke_task

    success = revoke_task(task_id, terminate=True)

    if success:
        return {"message": f"Task {task_id} cancelled", "success": True}
    else:
        raise HTTPException(status_code=500, detail="Failed to cancel task")


# WebSocket endpoint
@app.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    """WebSocket endpoint for real-time updates.

    Clients can subscribe to simulation updates.

    Args:
        websocket: WebSocket connection
        client_id: Unique client identifier
    """
    manager = get_connection_manager()
    await manager.connect(websocket, client_id)

    try:
        while True:
            # Receive message from client
            data = await websocket.receive_json()

            # Handle message
            await handle_websocket_message(data, client_id)

    except WebSocketDisconnect:
        manager.disconnect(client_id)
        logger.info(f"Client {client_id} disconnected")


# Admin endpoints
@app.get("/api/admin/stats")
async def get_system_stats():
    """Get system statistics (admin only).

    Returns:
        System statistics
    """
    from core.celery_app import get_worker_stats, get_active_tasks
    from core.websocket import get_connection_manager
    from core.cache import get_cache

    return {
        'celery': {
            'workers': get_worker_stats(),
            'active_tasks': get_active_tasks()
        },
        'websockets': get_connection_manager().get_stats(),
        'cache': get_cache().get_stats(),
        'metrics': metrics.get_all_metrics()
    }


@app.get("/api/admin/health-detailed")
async def detailed_health_check():
    """Detailed health check with component status.

    Returns:
        Detailed health information
    """
    from core.tasks import system_health_check

    # Run health check task
    task = system_health_check.delay()
    result = task.get(timeout=10)

    return result


# Startup and shutdown events
@app.on_event("startup")
async def startup_event():
    """Initialize components on startup."""
    logger.info("FAI-Farm API starting up...")

    # Initialize database
    db_manager = DatabaseManager(config.database.url)
    db_manager.create_tables()

    logger.info("FAI-Farm API ready!")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    logger.info("FAI-Farm API shutting down...")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=config.api.host,
        port=config.api.port,
        reload=config.environment == "development",
        workers=config.api.workers if config.environment == "production" else 1
    )
