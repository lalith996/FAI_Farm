"""KPI tracking and monitoring system.

Track and monitor key performance indicators over time.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from enum import Enum
import pandas as pd
import logging

from core.database import DatabaseManager, Simulation, SimulationMetric
from core.cache import cached

logger = logging.getLogger(__name__)


class KPIType(Enum):
    """Types of KPIs."""
    HARVEST_EFFICIENCY = "harvest_efficiency"
    WATER_EFFICIENCY = "water_efficiency"
    DISEASE_RATE = "disease_rate"
    AGENT_UTILIZATION = "agent_utilization"
    COMPLETION_RATE = "completion_rate"
    THROUGHPUT = "throughput"
    UPTIME = "uptime"


class KPITracker:
    """Track and monitor KPIs."""

    def __init__(self, db_manager: DatabaseManager):
        """Initialize KPI tracker.

        Args:
            db_manager: Database manager
        """
        self.db_manager = db_manager
        self.thresholds = self._get_default_thresholds()

    def _get_default_thresholds(self) -> Dict[str, Dict[str, float]]:
        """Get default KPI thresholds.

        Returns:
            Dictionary of thresholds
        """
        return {
            KPIType.HARVEST_EFFICIENCY.value: {
                'critical': 0.3,
                'warning': 0.6,
                'good': 0.8,
                'excellent': 0.95
            },
            KPIType.WATER_EFFICIENCY.value: {
                'critical': 0.5,
                'warning': 1.0,
                'good': 1.5,
                'excellent': 2.0
            },
            KPIType.DISEASE_RATE.value: {
                'excellent': 0.05,
                'good': 0.1,
                'warning': 0.2,
                'critical': 0.3
            },
            KPIType.AGENT_UTILIZATION.value: {
                'critical': 0.4,
                'warning': 0.6,
                'good': 0.8,
                'excellent': 0.9
            },
            KPIType.COMPLETION_RATE.value: {
                'critical': 0.7,
                'warning': 0.85,
                'good': 0.95,
                'excellent': 0.99
            }
        }

    @cached(ttl=60, namespace='kpi')
    def get_current_kpis(self, time_window_hours: int = 24) -> Dict[str, Any]:
        """Get current KPI values.

        Args:
            time_window_hours: Time window for KPI calculation

        Returns:
            Current KPI values
        """
        cutoff = datetime.utcnow() - timedelta(hours=time_window_hours)

        session = self.db_manager.get_session()

        try:
            sims = session.query(Simulation).filter(
                Simulation.started_at >= cutoff
            ).all()

            if not sims:
                return self._get_empty_kpis()

            # Calculate KPIs
            kpis = {}

            # Harvest efficiency
            completed_sims = [s for s in sims if s.status == 'completed']
            if completed_sims:
                total_harvest = sum(s.total_harvested or 0 for s in completed_sims)
                total_steps = sum(s.num_steps or 0 for s in completed_sims)
                kpis[KPIType.HARVEST_EFFICIENCY.value] = {
                    'value': total_harvest / max(total_steps, 1),
                    'status': self._get_status(
                        total_harvest / max(total_steps, 1),
                        KPIType.HARVEST_EFFICIENCY.value
                    ),
                    'unit': 'harvest/step'
                }

                # Water efficiency
                total_water = sum(
                    s.total_water_used or 0 for s in completed_sims
                    if s.total_water_used
                )
                if total_water > 0:
                    kpis[KPIType.WATER_EFFICIENCY.value] = {
                        'value': total_harvest / total_water,
                        'status': self._get_status(
                            total_harvest / total_water,
                            KPIType.WATER_EFFICIENCY.value
                        ),
                        'unit': 'harvest/water'
                    }

            # Completion rate
            total_sims = len(sims)
            completed = len(completed_sims)
            completion_rate = completed / max(total_sims, 1)

            kpis[KPIType.COMPLETION_RATE.value] = {
                'value': completion_rate,
                'status': self._get_status(completion_rate, KPIType.COMPLETION_RATE.value),
                'unit': 'percentage',
                'count': f"{completed}/{total_sims}"
            }

            # Throughput
            duration_hours = time_window_hours
            kpis[KPIType.THROUGHPUT.value] = {
                'value': len(completed_sims) / max(duration_hours, 1),
                'status': 'good' if len(completed_sims) > 0 else 'warning',
                'unit': 'simulations/hour'
            }

            # Disease rate (from recent metrics)
            disease_rates = []
            for sim in completed_sims:
                metrics = session.query(SimulationMetric).filter(
                    SimulationMetric.simulation_id == sim.id
                ).all()

                if metrics:
                    avg_diseased = sum(m.cells_diseased or 0 for m in metrics) / len(metrics)
                    avg_growing = sum(m.cells_growing or 0 for m in metrics) / len(metrics)
                    if avg_growing > 0:
                        disease_rates.append(avg_diseased / avg_growing)

            if disease_rates:
                avg_disease_rate = sum(disease_rates) / len(disease_rates)
                kpis[KPIType.DISEASE_RATE.value] = {
                    'value': avg_disease_rate,
                    'status': self._get_status(
                        avg_disease_rate,
                        KPIType.DISEASE_RATE.value,
                        inverted=True
                    ),
                    'unit': 'percentage'
                }

            # Add metadata
            kpis['_metadata'] = {
                'time_window_hours': time_window_hours,
                'timestamp': datetime.utcnow().isoformat(),
                'total_simulations': total_sims,
                'completed_simulations': completed
            }

            return kpis

        finally:
            session.close()

    def _get_empty_kpis(self) -> Dict[str, Any]:
        """Get empty KPI structure.

        Returns:
            Empty KPIs
        """
        return {
            '_metadata': {
                'timestamp': datetime.utcnow().isoformat(),
                'total_simulations': 0,
                'message': 'No data available'
            }
        }

    def _get_status(
        self,
        value: float,
        kpi_type: str,
        inverted: bool = False
    ) -> str:
        """Get status level for a KPI value.

        Args:
            value: KPI value
            kpi_type: KPI type
            inverted: If True, lower is better

        Returns:
            Status level
        """
        if kpi_type not in self.thresholds:
            return 'unknown'

        thresholds = self.thresholds[kpi_type]

        if inverted:
            # Lower is better (e.g., disease rate)
            if value <= thresholds.get('excellent', 0):
                return 'excellent'
            elif value <= thresholds.get('good', 0):
                return 'good'
            elif value <= thresholds.get('warning', 1):
                return 'warning'
            else:
                return 'critical'
        else:
            # Higher is better
            if value >= thresholds.get('excellent', 1):
                return 'excellent'
            elif value >= thresholds.get('good', 0.8):
                return 'good'
            elif value >= thresholds.get('warning', 0.5):
                return 'warning'
            else:
                return 'critical'

    def get_kpi_trends(
        self,
        kpi_type: KPIType,
        days: int = 7,
        granularity: str = 'day'
    ) -> pd.DataFrame:
        """Get historical trends for a KPI.

        Args:
            kpi_type: KPI to track
            days: Number of days of history
            granularity: 'hour', 'day', or 'week'

        Returns:
            DataFrame with trends
        """
        cutoff = datetime.utcnow() - timedelta(days=days)

        session = self.db_manager.get_session()

        try:
            sims = session.query(Simulation).filter(
                Simulation.started_at >= cutoff,
                Simulation.status == 'completed'
            ).all()

            if not sims:
                return pd.DataFrame()

            # Create time series
            data = []

            for sim in sims:
                timestamp = sim.started_at

                kpi_value = self._calculate_kpi(session, sim, kpi_type)

                if kpi_value is not None:
                    data.append({
                        'timestamp': timestamp,
                        'value': kpi_value,
                        'simulation_id': sim.id,
                        'scenario': sim.scenario
                    })

            df = pd.DataFrame(data)

            if len(df) == 0:
                return df

            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df = df.set_index('timestamp')

            # Resample based on granularity
            if granularity == 'hour':
                df_resampled = df.resample('H')['value'].mean()
            elif granularity == 'day':
                df_resampled = df.resample('D')['value'].mean()
            elif granularity == 'week':
                df_resampled = df.resample('W')['value'].mean()
            else:
                df_resampled = df['value']

            return df_resampled.reset_index()

        finally:
            session.close()

    def _calculate_kpi(
        self,
        session,
        sim: Simulation,
        kpi_type: KPIType
    ) -> Optional[float]:
        """Calculate KPI value for a simulation.

        Args:
            session: Database session
            sim: Simulation object
            kpi_type: KPI type

        Returns:
            KPI value
        """
        if kpi_type == KPIType.HARVEST_EFFICIENCY:
            return (sim.total_harvested or 0) / max(sim.num_steps or 1, 1)

        elif kpi_type == KPIType.WATER_EFFICIENCY:
            if sim.total_water_used and sim.total_water_used > 0:
                return (sim.total_harvested or 0) / sim.total_water_used
            return None

        elif kpi_type == KPIType.DISEASE_RATE:
            metrics = session.query(SimulationMetric).filter(
                SimulationMetric.simulation_id == sim.id
            ).all()

            if metrics:
                avg_diseased = sum(m.cells_diseased or 0 for m in metrics) / len(metrics)
                avg_growing = sum(m.cells_growing or 0 for m in metrics) / len(metrics)
                if avg_growing > 0:
                    return avg_diseased / avg_growing

            return None

        elif kpi_type == KPIType.COMPLETION_RATE:
            return 1.0 if sim.status == 'completed' else 0.0

        return None

    def get_kpi_summary(self) -> Dict[str, Any]:
        """Get comprehensive KPI summary.

        Returns:
            KPI summary with current values and trends
        """
        current_kpis = self.get_current_kpis(time_window_hours=24)

        summary = {
            'current': current_kpis,
            'trends_7d': {},
            'alerts': []
        }

        # Get trends for each KPI
        for kpi_type in KPIType:
            try:
                trend_df = self.get_kpi_trends(kpi_type, days=7)
                if len(trend_df) > 0:
                    summary['trends_7d'][kpi_type.value] = {
                        'current': float(trend_df['value'].iloc[-1]),
                        'avg': float(trend_df['value'].mean()),
                        'min': float(trend_df['value'].min()),
                        'max': float(trend_df['value'].max()),
                        'trend': 'up' if trend_df['value'].iloc[-1] > trend_df['value'].iloc[0] else 'down'
                    }
            except Exception as e:
                logger.error(f"Failed to get trend for {kpi_type}: {e}")

        # Generate alerts for critical KPIs
        for kpi_name, kpi_data in current_kpis.items():
            if kpi_name.startswith('_'):
                continue

            if isinstance(kpi_data, dict) and kpi_data.get('status') == 'critical':
                summary['alerts'].append({
                    'kpi': kpi_name,
                    'value': kpi_data['value'],
                    'status': 'critical',
                    'message': f"{kpi_name} is at critical level: {kpi_data['value']:.3f}"
                })

        return summary

    def export_kpis_to_csv(self, filepath: str, days: int = 30):
        """Export KPI data to CSV.

        Args:
            filepath: Output file path
            days: Number of days of history
        """
        all_data = []

        for kpi_type in KPIType:
            try:
                df = self.get_kpi_trends(kpi_type, days=days)
                if len(df) > 0:
                    df['kpi_type'] = kpi_type.value
                    all_data.append(df)
            except Exception as e:
                logger.error(f"Failed to export {kpi_type}: {e}")

        if all_data:
            combined_df = pd.concat(all_data, ignore_index=True)
            combined_df.to_csv(filepath, index=False)
            logger.info(f"KPIs exported to {filepath}")
        else:
            logger.warning("No KPI data to export")
