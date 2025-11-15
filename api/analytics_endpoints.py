"""Analytics API endpoints.

Endpoints for analytics, KPIs, and reporting.
"""

from typing import Optional, List
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from analytics.analyzer import SimulationAnalyzer, PerformanceAnalyzer
from analytics.kpi_tracker import KPITracker, KPIType
from analytics.reporter import ReportGenerator, ReportType, ReportFormat
from core.database import DatabaseManager
from core.cache import cached
from core.logging_config import get_logger
from config import get_config

logger = get_logger(__name__)
router = APIRouter(prefix="/analytics", tags=["Analytics"])

# Initialize analytics components
config = get_config()
db_manager = DatabaseManager(config.database.url)
sim_analyzer = SimulationAnalyzer(db_manager)
perf_analyzer = PerformanceAnalyzer(db_manager)
kpi_tracker = KPITracker(db_manager)
report_generator = ReportGenerator(db_manager)


# Pydantic models
class AnalysisResponse(BaseModel):
    """Simulation analysis response."""
    simulation_id: int
    analysis: dict
    timestamp: str


@router.get("/simulations/{simulation_id}/analyze")
@cached(ttl=300, namespace='analytics')
async def analyze_simulation(simulation_id: int):
    """Get comprehensive analysis of a simulation.

    Args:
        simulation_id: Simulation ID

    Returns:
        Detailed analysis
    """
    try:
        analysis = sim_analyzer.analyze_simulation(simulation_id)

        return AnalysisResponse(
            simulation_id=simulation_id,
            analysis=analysis,
            timestamp=datetime.utcnow().isoformat()
        )

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Analysis failed for simulation {simulation_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/simulations/compare")
async def compare_simulations(
    ids: str = Query(..., description="Comma-separated simulation IDs")
):
    """Compare multiple simulations.

    Args:
        ids: Comma-separated simulation IDs

    Returns:
        Comparison data
    """
    try:
        sim_ids = [int(sid) for sid in ids.split(',') if sid.strip()]

        if len(sim_ids) < 2:
            raise HTTPException(
                status_code=400,
                detail="At least 2 simulation IDs required"
            )

        comparison_df = sim_analyzer.compare_simulations(sim_ids)

        return {
            "simulations": sim_ids,
            "comparison": comparison_df.to_dict(orient='records'),
            "timestamp": datetime.utcnow().isoformat()
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/kpis")
@cached(ttl=60, namespace='analytics')
async def get_current_kpis(
    time_window_hours: int = Query(24, ge=1, le=720, description="Time window in hours")
):
    """Get current KPI values.

    Args:
        time_window_hours: Time window for KPI calculation

    Returns:
        Current KPIs
    """
    kpis = kpi_tracker.get_current_kpis(time_window_hours)
    return kpis


@router.get("/kpis/summary")
@cached(ttl=60, namespace='analytics')
async def get_kpi_summary():
    """Get comprehensive KPI summary with trends.

    Returns:
        KPI summary with trends and alerts
    """
    summary = kpi_tracker.get_kpi_summary()
    return summary


@router.get("/kpis/{kpi_type}/trends")
async def get_kpi_trends(
    kpi_type: str,
    days: int = Query(7, ge=1, le=90, description="Number of days"),
    granularity: str = Query("day", regex="^(hour|day|week)$")
):
    """Get historical trends for a KPI.

    Args:
        kpi_type: KPI type (e.g., 'harvest_efficiency')
        days: Number of days of history
        granularity: Time granularity

    Returns:
        KPI trend data
    """
    try:
        # Convert string to enum
        kpi_enum = KPIType[kpi_type.upper()]

        trends_df = kpi_tracker.get_kpi_trends(kpi_enum, days, granularity)

        return {
            "kpi_type": kpi_type,
            "days": days,
            "granularity": granularity,
            "data": trends_df.to_dict(orient='records'),
            "timestamp": datetime.utcnow().isoformat()
        }

    except KeyError:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid KPI type: {kpi_type}. Valid types: {[k.value for k in KPIType]}"
        )


@router.get("/agents/performance")
@cached(ttl=300, namespace='analytics')
async def get_agent_performance(scenario: Optional[str] = None):
    """Get agent performance analysis.

    Args:
        scenario: Optional scenario filter

    Returns:
        Agent performance data
    """
    analysis = perf_analyzer.analyze_agent_types(scenario)
    return {
        "scenario": scenario or "all",
        "agent_performance": analysis,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/scenarios/benchmarks")
@cached(ttl=600, namespace='analytics')
async def get_scenario_benchmarks():
    """Get performance benchmarks across scenarios.

    Returns:
        Scenario benchmarks
    """
    benchmarks = perf_analyzer.benchmark_scenario_performance()
    return {
        "benchmarks": benchmarks,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.post("/reports/generate")
async def generate_report(
    report_type: str = Query(..., description="Type of report"),
    format: str = Query("markdown", description="Output format"),
    simulation_id: Optional[int] = None,
    scenario: Optional[str] = None,
    time_window_hours: int = 24
):
    """Generate a report.

    Args:
        report_type: Type of report to generate
        format: Output format (json, markdown, html)
        simulation_id: Optional simulation ID for detail reports
        scenario: Optional scenario filter
        time_window_hours: Time window for summary reports

    Returns:
        Report file path
    """
    try:
        # Convert strings to enums
        report_type_enum = ReportType[report_type.upper()]
        format_enum = ReportFormat[format.upper()]

        # Prepare parameters
        params = {}
        if simulation_id:
            params['simulation_id'] = simulation_id
        if scenario:
            params['scenario'] = scenario
        if report_type == 'executive_summary':
            params['time_window_hours'] = time_window_hours

        # Generate report
        report_path = report_generator.generate_report(
            report_type_enum,
            format_enum,
            **params
        )

        return {
            "status": "success",
            "report_path": report_path,
            "report_type": report_type,
            "format": format,
            "timestamp": datetime.utcnow().isoformat()
        }

    except KeyError as e:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid parameter: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Report generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/reports/types")
async def list_report_types():
    """List available report types.

    Returns:
        Available report types
    """
    return {
        "report_types": [rt.value for rt in ReportType],
        "formats": [rf.value for rf in ReportFormat]
    }


@router.get("/insights/{simulation_id}")
@cached(ttl=300, namespace='analytics')
async def get_simulation_insights(simulation_id: int):
    """Get AI-generated insights for a simulation.

    Args:
        simulation_id: Simulation ID

    Returns:
        Key insights and recommendations
    """
    try:
        analysis = sim_analyzer.analyze_simulation(simulation_id)

        insights = analysis.get('insights', [])

        return {
            "simulation_id": simulation_id,
            "insights": insights,
            "insight_count": len(insights),
            "timestamp": datetime.utcnow().isoformat()
        }

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/anomalies/{simulation_id}")
@cached(ttl=300, namespace='analytics')
async def get_simulation_anomalies(simulation_id: int):
    """Get detected anomalies in a simulation.

    Args:
        simulation_id: Simulation ID

    Returns:
        Detected anomalies
    """
    try:
        analysis = sim_analyzer.analyze_simulation(simulation_id)

        anomalies = analysis.get('anomalies', [])

        return {
            "simulation_id": simulation_id,
            "anomalies": anomalies,
            "anomaly_count": len(anomalies),
            "timestamp": datetime.utcnow().isoformat()
        }

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/health")
async def analytics_health():
    """Analytics service health check.

    Returns:
        Health status
    """
    return {
        "status": "healthy",
        "service": "analytics",
        "version": "2.0.0",
        "components": {
            "analyzer": "operational",
            "kpi_tracker": "operational",
            "performance_analyzer": "operational",
            "report_generator": "operational"
        },
        "timestamp": datetime.utcnow().isoformat()
    }
