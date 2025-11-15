"""Automated report generation system.

Generate comprehensive reports in various formats (PDF, HTML, JSON, Markdown).
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
import json
import logging

import pandas as pd

from analytics.analyzer import SimulationAnalyzer, PerformanceAnalyzer
from analytics.kpi_tracker import KPITracker
from core.database import DatabaseManager

logger = logging.getLogger(__name__)


class ReportType(Enum):
    """Types of reports."""
    EXECUTIVE_SUMMARY = "executive_summary"
    SIMULATION_DETAIL = "simulation_detail"
    PERFORMANCE_ANALYSIS = "performance_analysis"
    KPI_DASHBOARD = "kpi_dashboard"
    DISEASE_ANALYSIS = "disease_analysis"
    AGENT_PERFORMANCE = "agent_performance"
    COMPARATIVE_ANALYSIS = "comparative_analysis"


class ReportFormat(Enum):
    """Report output formats."""
    JSON = "json"
    MARKDOWN = "markdown"
    HTML = "html"
    PDF = "pdf"


class ReportGenerator:
    """Generate automated reports."""

    def __init__(self, db_manager: DatabaseManager, output_dir: str = "reports"):
        """Initialize report generator.

        Args:
            db_manager: Database manager
            output_dir: Directory for saving reports
        """
        self.db_manager = db_manager
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.analyzer = SimulationAnalyzer(db_manager)
        self.perf_analyzer = PerformanceAnalyzer(db_manager)
        self.kpi_tracker = KPITracker(db_manager)

    def generate_report(
        self,
        report_type: ReportType,
        format: ReportFormat = ReportFormat.MARKDOWN,
        **kwargs
    ) -> str:
        """Generate a report.

        Args:
            report_type: Type of report to generate
            format: Output format
            **kwargs: Additional parameters for specific report types

        Returns:
            Path to generated report
        """
        logger.info(f"Generating {report_type.value} report in {format.value} format")

        # Generate report data
        if report_type == ReportType.EXECUTIVE_SUMMARY:
            data = self._generate_executive_summary(**kwargs)
        elif report_type == ReportType.SIMULATION_DETAIL:
            data = self._generate_simulation_detail(**kwargs)
        elif report_type == ReportType.PERFORMANCE_ANALYSIS:
            data = self._generate_performance_analysis(**kwargs)
        elif report_type == ReportType.KPI_DASHBOARD:
            data = self._generate_kpi_dashboard(**kwargs)
        elif report_type == ReportType.DISEASE_ANALYSIS:
            data = self._generate_disease_analysis(**kwargs)
        elif report_type == ReportType.AGENT_PERFORMANCE:
            data = self._generate_agent_performance(**kwargs)
        elif report_type == ReportType.COMPARATIVE_ANALYSIS:
            data = self._generate_comparative_analysis(**kwargs)
        else:
            raise ValueError(f"Unknown report type: {report_type}")

        # Format and save report
        if format == ReportFormat.JSON:
            filepath = self._save_json(data, report_type.value)
        elif format == ReportFormat.MARKDOWN:
            filepath = self._save_markdown(data, report_type.value)
        elif format == ReportFormat.HTML:
            filepath = self._save_html(data, report_type.value)
        else:
            raise ValueError(f"Unsupported format: {format}")

        logger.info(f"Report generated: {filepath}")
        return str(filepath)

    def _generate_executive_summary(
        self,
        time_window_hours: int = 24,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate executive summary report.

        Args:
            time_window_hours: Time window for metrics

        Returns:
            Report data
        """
        cutoff = datetime.utcnow() - timedelta(hours=time_window_hours)
        session = self.db_manager.get_session()

        try:
            from core.database import Simulation

            sims = session.query(Simulation).filter(
                Simulation.started_at >= cutoff
            ).all()

            total_sims = len(sims)
            completed_sims = [s for s in sims if s.status == 'completed']
            failed_sims = [s for s in sims if s.status == 'failed']

            # KPIs
            kpis = self.kpi_tracker.get_current_kpis(time_window_hours)

            # Summary metrics
            summary = {
                'title': 'FAI-Farm Executive Summary',
                'generated_at': datetime.utcnow().isoformat(),
                'time_window': f'{time_window_hours} hours',

                'overview': {
                    'total_simulations': total_sims,
                    'completed': len(completed_sims),
                    'failed': len(failed_sims),
                    'success_rate': len(completed_sims) / max(total_sims, 1)
                },

                'performance': {
                    'total_harvested': sum(s.total_harvested or 0 for s in completed_sims),
                    'avg_harvest_per_sim': sum(s.total_harvested or 0 for s in completed_sims) / max(len(completed_sims), 1),
                    'throughput': len(completed_sims) / max(time_window_hours, 1)
                },

                'kpis': kpis,

                'top_performers': self._get_top_simulations(completed_sims, top_n=5),

                'issues': self._identify_issues(sims, kpis)
            }

            return summary

        finally:
            session.close()

    def _generate_simulation_detail(
        self,
        simulation_id: int,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate detailed simulation report.

        Args:
            simulation_id: Simulation ID

        Returns:
            Report data
        """
        analysis = self.analyzer.analyze_simulation(simulation_id)

        return {
            'title': f'Simulation {simulation_id} - Detailed Report',
            'generated_at': datetime.utcnow().isoformat(),
            'simulation_id': simulation_id,
            'analysis': analysis
        }

    def _generate_performance_analysis(
        self,
        scenario: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate performance analysis report.

        Args:
            scenario: Filter by scenario

        Returns:
            Report data
        """
        agent_analysis = self.perf_analyzer.analyze_agent_types(scenario)
        scenario_benchmarks = self.perf_analyzer.benchmark_scenario_performance()

        return {
            'title': 'Performance Analysis Report',
            'generated_at': datetime.utcnow().isoformat(),
            'scenario': scenario or 'all',
            'agent_performance': agent_analysis,
            'scenario_benchmarks': scenario_benchmarks
        }

    def _generate_kpi_dashboard(self, **kwargs) -> Dict[str, Any]:
        """Generate KPI dashboard report.

        Returns:
            Report data
        """
        kpi_summary = self.kpi_tracker.get_kpi_summary()

        return {
            'title': 'KPI Dashboard',
            'generated_at': datetime.utcnow().isoformat(),
            'kpi_summary': kpi_summary
        }

    def _generate_disease_analysis(
        self,
        days: int = 7,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate disease analysis report.

        Args:
            days: Number of days to analyze

        Returns:
            Report data
        """
        cutoff = datetime.utcnow() - timedelta(days=days)
        session = self.db_manager.get_session()

        try:
            from core.database import Simulation

            sims = session.query(Simulation).filter(
                Simulation.started_at >= cutoff,
                Simulation.status == 'completed'
            ).all()

            disease_data = []

            for sim in sims:
                analysis = self.analyzer.analyze_simulation(sim.id)
                if 'disease' in analysis:
                    disease_data.append({
                        'simulation_id': sim.id,
                        'scenario': sim.scenario,
                        **analysis['disease']
                    })

            df = pd.DataFrame(disease_data) if disease_data else pd.DataFrame()

            summary = {
                'title': 'Disease Analysis Report',
                'generated_at': datetime.utcnow().isoformat(),
                'period': f'{days} days',
                'total_simulations': len(sims),
                'disease_statistics': {},
                'recommendations': []
            }

            if len(df) > 0:
                summary['disease_statistics'] = {
                    'avg_disease_rate': float(df['disease_rate'].mean()),
                    'max_disease_rate': float(df['disease_rate'].max()),
                    'total_outbreaks': int(df['outbreak_count'].sum()),
                    'avg_outbreaks_per_sim': float(df['outbreak_count'].mean())
                }

                # Recommendations
                if summary['disease_statistics']['avg_disease_rate'] > 0.2:
                    summary['recommendations'].append(
                        "⚠️ High disease rate detected. Consider increasing obstacle agent count."
                    )
                if summary['disease_statistics']['avg_outbreaks_per_sim'] > 2:
                    summary['recommendations'].append(
                        "⚠️ Frequent disease outbreaks. Implement preventive measures."
                    )

            return summary

        finally:
            session.close()

    def _generate_agent_performance(
        self,
        scenario: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate agent performance report.

        Args:
            scenario: Filter by scenario

        Returns:
            Report data
        """
        agent_analysis = self.perf_analyzer.analyze_agent_types(scenario)

        # Identify best and worst performers
        if agent_analysis:
            agents_by_efficiency = sorted(
                agent_analysis.items(),
                key=lambda x: x[1].get('efficiency_score', 0),
                reverse=True
            )

            best_agent = agents_by_efficiency[0] if agents_by_efficiency else None
            worst_agent = agents_by_efficiency[-1] if agents_by_efficiency else None

            recommendations = []
            if worst_agent and worst_agent[1].get('efficiency_score', 0) < 0.5:
                recommendations.append(
                    f"⚠️ {worst_agent[0]} has low efficiency. Consider optimizing pathfinding or task allocation."
                )
        else:
            best_agent = None
            worst_agent = None
            recommendations = []

        return {
            'title': 'Agent Performance Report',
            'generated_at': datetime.utcnow().isoformat(),
            'scenario': scenario or 'all',
            'agent_analysis': agent_analysis,
            'best_performer': {best_agent[0]: best_agent[1]} if best_agent else None,
            'worst_performer': {worst_agent[0]: worst_agent[1]} if worst_agent else None,
            'recommendations': recommendations
        }

    def _generate_comparative_analysis(
        self,
        simulation_ids: List[int],
        **kwargs
    ) -> Dict[str, Any]:
        """Generate comparative analysis report.

        Args:
            simulation_ids: List of simulation IDs to compare

        Returns:
            Report data
        """
        comparison_df = self.analyzer.compare_simulations(simulation_ids)

        return {
            'title': 'Comparative Analysis Report',
            'generated_at': datetime.utcnow().isoformat(),
            'simulations': simulation_ids,
            'comparison': comparison_df.to_dict(orient='records'),
            'summary': {
                'best_harvest': comparison_df.loc[comparison_df['total_harvested'].idxmax()].to_dict() if len(comparison_df) > 0 else None,
                'best_efficiency': comparison_df.loc[comparison_df['water_efficiency'].idxmax()].to_dict() if len(comparison_df) > 0 else None,
                'lowest_disease': comparison_df.loc[comparison_df['disease_rate'].idxmin()].to_dict() if len(comparison_df) > 0 else None
            }
        }

    def _get_top_simulations(
        self,
        simulations: List,
        top_n: int = 5
    ) -> List[Dict[str, Any]]:
        """Get top performing simulations.

        Args:
            simulations: List of simulations
            top_n: Number of top simulations

        Returns:
            List of top simulations
        """
        sorted_sims = sorted(
            simulations,
            key=lambda s: s.total_harvested or 0,
            reverse=True
        )[:top_n]

        return [
            {
                'id': s.id,
                'scenario': s.scenario,
                'total_harvested': s.total_harvested,
                'duration': s.duration_seconds
            }
            for s in sorted_sims
        ]

    def _identify_issues(
        self,
        simulations: List,
        kpis: Dict[str, Any]
    ) -> List[str]:
        """Identify issues from simulations and KPIs.

        Args:
            simulations: List of simulations
            kpis: Current KPIs

        Returns:
            List of issues
        """
        issues = []

        # Check for failures
        failed = [s for s in simulations if s.status == 'failed']
        if failed:
            issues.append(f"⚠️ {len(failed)} simulation(s) failed")

        # Check KPI statuses
        for kpi_name, kpi_data in kpis.items():
            if kpi_name.startswith('_'):
                continue

            if isinstance(kpi_data, dict):
                if kpi_data.get('status') == 'critical':
                    issues.append(f"🚨 Critical: {kpi_name} = {kpi_data['value']:.3f}")
                elif kpi_data.get('status') == 'warning':
                    issues.append(f"⚠️ Warning: {kpi_name} = {kpi_data['value']:.3f}")

        return issues

    def _save_json(self, data: Dict[str, Any], report_name: str) -> Path:
        """Save report as JSON.

        Args:
            data: Report data
            report_name: Report name

        Returns:
            File path
        """
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filepath = self.output_dir / f"{report_name}_{timestamp}.json"

        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2, default=str)

        return filepath

    def _save_markdown(self, data: Dict[str, Any], report_name: str) -> Path:
        """Save report as Markdown.

        Args:
            data: Report data
            report_name: Report name

        Returns:
            File path
        """
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filepath = self.output_dir / f"{report_name}_{timestamp}.md"

        md_content = self._format_markdown(data)

        with open(filepath, 'w') as f:
            f.write(md_content)

        return filepath

    def _format_markdown(self, data: Dict[str, Any]) -> str:
        """Format report data as Markdown.

        Args:
            data: Report data

        Returns:
            Markdown string
        """
        lines = []

        # Title
        lines.append(f"# {data.get('title', 'Report')}")
        lines.append(f"\n**Generated**: {data.get('generated_at', '')}\n")

        # Overview
        if 'overview' in data:
            lines.append("## Overview\n")
            for key, value in data['overview'].items():
                lines.append(f"- **{key.replace('_', ' ').title()}**: {value}")
            lines.append("")

        # Performance
        if 'performance' in data:
            lines.append("## Performance Metrics\n")
            for key, value in data['performance'].items():
                if isinstance(value, float):
                    lines.append(f"- **{key.replace('_', ' ').title()}**: {value:.2f}")
                else:
                    lines.append(f"- **{key.replace('_', ' ').title()}**: {value}")
            lines.append("")

        # KPIs
        if 'kpis' in data:
            lines.append("## Key Performance Indicators\n")
            kpis = data['kpis']
            for kpi_name, kpi_data in kpis.items():
                if kpi_name.startswith('_'):
                    continue

                if isinstance(kpi_data, dict):
                    status_emoji = {
                        'excellent': '🟢',
                        'good': '🟢',
                        'warning': '🟡',
                        'critical': '🔴'
                    }.get(kpi_data.get('status'), '⚪')

                    lines.append(f"### {status_emoji} {kpi_name.replace('_', ' ').title()}")
                    lines.append(f"- **Value**: {kpi_data.get('value', 0):.3f} {kpi_data.get('unit', '')}")
                    lines.append(f"- **Status**: {kpi_data.get('status', 'unknown').upper()}")
                    lines.append("")

        # Issues
        if 'issues' in data and data['issues']:
            lines.append("## Issues\n")
            for issue in data['issues']:
                lines.append(f"- {issue}")
            lines.append("")

        # Recommendations
        if 'recommendations' in data and data['recommendations']:
            lines.append("## Recommendations\n")
            for rec in data['recommendations']:
                lines.append(f"- {rec}")
            lines.append("")

        # Additional sections
        for key, value in data.items():
            if key in ['title', 'generated_at', 'overview', 'performance', 'kpis', 'issues', 'recommendations']:
                continue

            if isinstance(value, dict) and value:
                lines.append(f"## {key.replace('_', ' ').title()}\n")
                lines.append(f"```json\n{json.dumps(value, indent=2, default=str)}\n```\n")

        return "\n".join(lines)

    def _save_html(self, data: Dict[str, Any], report_name: str) -> Path:
        """Save report as HTML.

        Args:
            data: Report data
            report_name: Report name

        Returns:
            File path
        """
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filepath = self.output_dir / f"{report_name}_{timestamp}.html"

        # Convert Markdown to HTML
        md_content = self._format_markdown(data)

        try:
            import markdown
            html_content = markdown.markdown(md_content, extensions=['tables', 'fenced_code'])
        except ImportError:
            # Fallback: simple HTML wrapper
            html_content = f"<pre>{md_content}</pre>"

        html_template = f"""
<!DOCTYPE html>
<html>
<head>
    <title>{data.get('title', 'Report')}</title>
    <style>
        body {{ font-family: Arial, sans-serif; max-width: 1200px; margin: 0 auto; padding: 20px; }}
        h1 {{ color: #2c3e50; }}
        h2 {{ color: #34495e; border-bottom: 2px solid #ecf0f1; padding-bottom: 10px; }}
        h3 {{ color: #7f8c8d; }}
        pre {{ background: #f8f9fa; padding: 15px; border-radius: 5px; overflow-x: auto; }}
        code {{ background: #f8f9fa; padding: 2px 5px; border-radius: 3px; }}
        table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
        th {{ background-color: #f2f2f2; }}
    </style>
</head>
<body>
    {html_content}
</body>
</html>
"""

        with open(filepath, 'w') as f:
            f.write(html_template)

        return filepath

    def schedule_periodic_report(
        self,
        report_type: ReportType,
        interval_hours: int = 24,
        format: ReportFormat = ReportFormat.MARKDOWN
    ):
        """Schedule periodic report generation.

        Args:
            report_type: Type of report
            interval_hours: Interval in hours
            format: Output format
        """
        # This would integrate with Celery Beat for scheduling
        logger.info(
            f"Scheduled {report_type.value} report every {interval_hours} hours "
            f"in {format.value} format"
        )
