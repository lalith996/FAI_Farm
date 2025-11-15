"""Analytics package for FAI-Farm.

Features:
- Advanced data analytics
- KPI tracking and benchmarking
- Automated report generation
- Trend analysis
- Performance insights
"""

from analytics.analyzer import SimulationAnalyzer, PerformanceAnalyzer
from analytics.reporter import ReportGenerator, ReportType
from analytics.kpi_tracker import KPITracker

__all__ = [
    'SimulationAnalyzer',
    'PerformanceAnalyzer',
    'ReportGenerator',
    'ReportType',
    'KPITracker'
]
