"""Advanced analytics for simulation data.

Provides in-depth analysis of simulation performance, trends, and patterns.
"""

from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from scipy import stats
from scipy.signal import find_peaks
import logging

from core.database import DatabaseManager, Simulation, SimulationMetric, AgentPerformance

logger = logging.getLogger(__name__)


class SimulationAnalyzer:
    """Analyze simulation data for insights and trends."""

    def __init__(self, db_manager: DatabaseManager):
        """Initialize analyzer.

        Args:
            db_manager: Database manager
        """
        self.db_manager = db_manager

    def analyze_simulation(self, simulation_id: int) -> Dict[str, Any]:
        """Comprehensive analysis of a single simulation.

        Args:
            simulation_id: Simulation ID

        Returns:
            Analysis results
        """
        logger.info(f"Analyzing simulation {simulation_id}")

        session = self.db_manager.get_session()

        try:
            sim = session.query(Simulation).filter(
                Simulation.id == simulation_id
            ).first()

            if not sim:
                raise ValueError(f"Simulation {simulation_id} not found")

            metrics = session.query(SimulationMetric).filter(
                SimulationMetric.simulation_id == simulation_id
            ).order_by(SimulationMetric.step).all()

            if not metrics:
                return {'error': 'No metrics found'}

            # Convert to dataframe for analysis
            df = self._metrics_to_dataframe(metrics)

            analysis = {
                'simulation_id': simulation_id,
                'scenario': sim.scenario,
                'status': sim.status,
                'duration_seconds': sim.duration_seconds,
                'timestamp': datetime.utcnow().isoformat(),

                # Overall metrics
                'overall': self._analyze_overall_performance(sim, df),

                # Trend analysis
                'trends': self._analyze_trends(df),

                # Efficiency analysis
                'efficiency': self._analyze_efficiency(df),

                # Anomaly detection
                'anomalies': self._detect_anomalies(df),

                # Disease analysis
                'disease': self._analyze_disease_patterns(df),

                # Agent performance
                'agents': self._analyze_agent_performance(session, simulation_id),

                # Key insights
                'insights': self._generate_insights(df, sim)
            }

            return analysis

        finally:
            session.close()

    def _metrics_to_dataframe(self, metrics: List[SimulationMetric]) -> pd.DataFrame:
        """Convert metrics to pandas DataFrame.

        Args:
            metrics: List of metric objects

        Returns:
            DataFrame
        """
        data = []
        for m in metrics:
            data.append({
                'step': m.step,
                'total_harvested': m.total_harvested or 0,
                'cells_ploughed': m.cells_ploughed or 0,
                'cells_sown': m.cells_sown or 0,
                'cells_growing': m.cells_growing or 0,
                'cells_harvested': m.cells_harvested or 0,
                'cells_diseased': m.cells_diseased or 0,
                'active_agents': m.active_agents or 0,
                'total_water_used': m.total_water_used or 0,
            })

        return pd.DataFrame(data)

    def _analyze_overall_performance(
        self,
        sim: Simulation,
        df: pd.DataFrame
    ) -> Dict[str, Any]:
        """Analyze overall performance metrics.

        Args:
            sim: Simulation object
            df: Metrics dataframe

        Returns:
            Overall performance stats
        """
        total_cells = df['cells_harvested'].iloc[-1] if len(df) > 0 else 0
        total_steps = len(df)

        return {
            'total_harvested': float(df['total_harvested'].iloc[-1]) if len(df) > 0 else 0,
            'total_cells_processed': int(total_cells),
            'total_steps': total_steps,
            'avg_harvest_per_step': float(df['total_harvested'].mean()) if len(df) > 0 else 0,
            'max_active_agents': int(df['active_agents'].max()) if len(df) > 0 else 0,
            'avg_active_agents': float(df['active_agents'].mean()) if len(df) > 0 else 0,
            'total_water_used': float(df['total_water_used'].iloc[-1]) if len(df) > 0 else 0,
            'completion_rate': 1.0 if sim.status == 'completed' else 0.0
        }

    def _analyze_trends(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze trends in simulation data.

        Args:
            df: Metrics dataframe

        Returns:
            Trend analysis
        """
        if len(df) < 5:
            return {'error': 'Not enough data for trend analysis'}

        trends = {}

        # Harvest trend
        x = df['step'].values
        y_harvest = df['total_harvested'].values

        if len(y_harvest) > 0:
            slope_harvest, intercept, r_value, p_value, std_err = stats.linregress(x, y_harvest)
            trends['harvest_trend'] = {
                'slope': float(slope_harvest),
                'r_squared': float(r_value ** 2),
                'p_value': float(p_value),
                'direction': 'increasing' if slope_harvest > 0 else 'decreasing',
                'strength': 'strong' if abs(r_value) > 0.7 else 'moderate' if abs(r_value) > 0.4 else 'weak'
            }

        # Disease trend
        y_disease = df['cells_diseased'].values
        if len(y_disease) > 0:
            slope_disease, _, r_value_disease, p_value_disease, _ = stats.linregress(x, y_disease)
            trends['disease_trend'] = {
                'slope': float(slope_disease),
                'r_squared': float(r_value_disease ** 2),
                'p_value': float(p_value_disease),
                'direction': 'increasing' if slope_disease > 0 else 'decreasing',
                'avg_diseased': float(df['cells_diseased'].mean())
            }

        # Growth rate analysis
        df['harvest_rate'] = df['total_harvested'].diff().fillna(0)
        trends['growth_phases'] = self._identify_growth_phases(df)

        return trends

    def _identify_growth_phases(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Identify different growth phases in simulation.

        Args:
            df: Metrics dataframe

        Returns:
            List of growth phases
        """
        harvest_rate = df['harvest_rate'].values

        if len(harvest_rate) < 10:
            return []

        # Find peaks and valleys
        peaks, _ = find_peaks(harvest_rate, prominence=np.std(harvest_rate))
        valleys, _ = find_peaks(-harvest_rate, prominence=np.std(harvest_rate))

        phases = []

        # Identify phases
        if len(df) > 0:
            quartiles = np.percentile(df['step'], [25, 50, 75])

            for i, (start, end) in enumerate(zip(
                [0] + list(quartiles),
                list(quartiles) + [len(df)]
            )):
                phase_df = df.iloc[int(start):int(end)]
                if len(phase_df) > 0:
                    phases.append({
                        'phase': i + 1,
                        'start_step': int(phase_df['step'].iloc[0]),
                        'end_step': int(phase_df['step'].iloc[-1]),
                        'avg_harvest_rate': float(phase_df['harvest_rate'].mean()),
                        'max_harvest_rate': float(phase_df['harvest_rate'].max()),
                        'total_harvested': float(phase_df['total_harvested'].iloc[-1] - phase_df['total_harvested'].iloc[0])
                    })

        return phases

    def _analyze_efficiency(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze operational efficiency.

        Args:
            df: Metrics dataframe

        Returns:
            Efficiency metrics
        """
        if len(df) == 0:
            return {}

        total_harvested = df['total_harvested'].iloc[-1]
        total_water = max(df['total_water_used'].iloc[-1], 1)
        total_steps = len(df)

        efficiency = {
            'water_efficiency': float(total_harvested / total_water),
            'time_efficiency': float(total_harvested / total_steps),
            'agent_utilization': float(df['active_agents'].mean() / max(df['active_agents'].max(), 1)),
            'harvest_rate_stability': float(1 - df['harvest_rate'].std() / max(df['harvest_rate'].mean(), 0.1))
        }

        # Cell processing efficiency
        final_harvested = df['cells_harvested'].iloc[-1]
        max_possible = df['cells_sown'].max()
        if max_possible > 0:
            efficiency['harvest_completion_rate'] = float(final_harvested / max_possible)

        return efficiency

    def _detect_anomalies(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect anomalies in simulation data.

        Args:
            df: Metrics dataframe

        Returns:
            List of anomalies
        """
        anomalies = []

        if len(df) < 10:
            return anomalies

        # Z-score based anomaly detection
        for column in ['total_harvested', 'cells_diseased', 'active_agents']:
            if column in df.columns:
                values = df[column].values
                z_scores = np.abs(stats.zscore(values))

                # Find outliers (z-score > 3)
                outlier_indices = np.where(z_scores > 3)[0]

                for idx in outlier_indices:
                    anomalies.append({
                        'step': int(df.iloc[idx]['step']),
                        'metric': column,
                        'value': float(df.iloc[idx][column]),
                        'z_score': float(z_scores[idx]),
                        'severity': 'high' if z_scores[idx] > 4 else 'medium'
                    })

        # Sudden drops in harvest rate
        if 'harvest_rate' in df.columns:
            harvest_diff = df['harvest_rate'].diff()
            sudden_drops = harvest_diff[harvest_diff < -2 * harvest_diff.std()]

            for idx in sudden_drops.index:
                anomalies.append({
                    'step': int(df.loc[idx, 'step']),
                    'metric': 'harvest_rate_drop',
                    'value': float(harvest_diff.loc[idx]),
                    'severity': 'high',
                    'description': 'Sudden drop in harvest rate'
                })

        return anomalies

    def _analyze_disease_patterns(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze disease patterns and outbreaks.

        Args:
            df: Metrics dataframe

        Returns:
            Disease analysis
        """
        if 'cells_diseased' not in df.columns or len(df) == 0:
            return {}

        disease_data = df['cells_diseased'].values

        analysis = {
            'total_disease_incidents': int(df['cells_diseased'].sum()),
            'avg_diseased_cells': float(df['cells_diseased'].mean()),
            'max_diseased_cells': int(df['cells_diseased'].max()),
            'disease_rate': float(df['cells_diseased'].mean() / max(df['cells_growing'].mean(), 1))
        }

        # Identify disease outbreaks (rapid increase)
        disease_diff = np.diff(disease_data)
        outbreak_threshold = 2 * np.std(disease_diff) if len(disease_diff) > 0 else 0

        outbreaks = []
        for i, diff in enumerate(disease_diff):
            if diff > outbreak_threshold:
                outbreaks.append({
                    'step': int(df.iloc[i + 1]['step']),
                    'increase': int(diff),
                    'total_diseased': int(disease_data[i + 1])
                })

        analysis['outbreaks'] = outbreaks
        analysis['outbreak_count'] = len(outbreaks)

        return analysis

    def _analyze_agent_performance(
        self,
        session,
        simulation_id: int
    ) -> Dict[str, Any]:
        """Analyze agent performance.

        Args:
            session: Database session
            simulation_id: Simulation ID

        Returns:
            Agent performance analysis
        """
        agents = session.query(AgentPerformance).filter(
            AgentPerformance.simulation_id == simulation_id
        ).all()

        if not agents:
            return {}

        agent_data = pd.DataFrame([
            {
                'agent_type': a.agent_type,
                'tasks_completed': a.tasks_completed,
                'distance_traveled': a.distance_traveled,
                'success_rate': a.success_rate or 0
            }
            for a in agents
        ])

        # Group by agent type
        grouped = agent_data.groupby('agent_type').agg({
            'tasks_completed': ['sum', 'mean'],
            'distance_traveled': ['sum', 'mean'],
            'success_rate': 'mean'
        })

        analysis = {}
        for agent_type in grouped.index:
            analysis[agent_type] = {
                'total_tasks': int(grouped.loc[agent_type, ('tasks_completed', 'sum')]),
                'avg_tasks': float(grouped.loc[agent_type, ('tasks_completed', 'mean')]),
                'total_distance': float(grouped.loc[agent_type, ('distance_traveled', 'sum')]),
                'avg_distance': float(grouped.loc[agent_type, ('distance_traveled', 'mean')]),
                'avg_success_rate': float(grouped.loc[agent_type, ('success_rate', 'mean')])
            }

        return analysis

    def _generate_insights(
        self,
        df: pd.DataFrame,
        sim: Simulation
    ) -> List[str]:
        """Generate key insights from analysis.

        Args:
            df: Metrics dataframe
            sim: Simulation object

        Returns:
            List of insights
        """
        insights = []

        if len(df) == 0:
            return insights

        # Harvest performance
        final_harvest = df['total_harvested'].iloc[-1]
        if final_harvest > 1000:
            insights.append(f"✅ High productivity: {final_harvest:.0f} total harvested")
        elif final_harvest < 100:
            insights.append(f"⚠️ Low productivity: Only {final_harvest:.0f} harvested")

        # Disease control
        avg_diseased = df['cells_diseased'].mean()
        if avg_diseased < 5:
            insights.append("✅ Excellent disease control: Low disease incidence")
        elif avg_diseased > 20:
            insights.append(f"⚠️ Poor disease control: Average {avg_diseased:.0f} diseased cells")

        # Efficiency
        if 'harvest_rate' in df.columns:
            harvest_stability = 1 - df['harvest_rate'].std() / max(df['harvest_rate'].mean(), 0.1)
            if harvest_stability > 0.8:
                insights.append("✅ Stable harvest rate throughout simulation")

        # Water usage
        final_water = df['total_water_used'].iloc[-1]
        water_efficiency = final_harvest / max(final_water, 1)
        if water_efficiency > 1.5:
            insights.append(f"✅ Excellent water efficiency: {water_efficiency:.2f} harvest/water")
        elif water_efficiency < 0.5:
            insights.append(f"⚠️ Poor water efficiency: {water_efficiency:.2f} harvest/water")

        # Agent utilization
        max_agents = df['active_agents'].max()
        avg_agents = df['active_agents'].mean()
        utilization = avg_agents / max(max_agents, 1)
        if utilization > 0.8:
            insights.append("✅ High agent utilization: Agents consistently active")
        elif utilization < 0.5:
            insights.append("⚠️ Low agent utilization: Many idle agents")

        return insights

    def compare_simulations(
        self,
        simulation_ids: List[int]
    ) -> pd.DataFrame:
        """Compare multiple simulations.

        Args:
            simulation_ids: List of simulation IDs

        Returns:
            Comparison dataframe
        """
        comparisons = []

        for sim_id in simulation_ids:
            try:
                analysis = self.analyze_simulation(sim_id)
                comparisons.append({
                    'simulation_id': sim_id,
                    'scenario': analysis.get('scenario'),
                    'status': analysis.get('status'),
                    'total_harvested': analysis['overall']['total_harvested'],
                    'avg_harvest_per_step': analysis['overall']['avg_harvest_per_step'],
                    'water_efficiency': analysis['efficiency'].get('water_efficiency', 0),
                    'time_efficiency': analysis['efficiency'].get('time_efficiency', 0),
                    'disease_rate': analysis['disease'].get('disease_rate', 0),
                    'outbreak_count': analysis['disease'].get('outbreak_count', 0)
                })
            except Exception as e:
                logger.error(f"Failed to analyze simulation {sim_id}: {e}")

        return pd.DataFrame(comparisons)


class PerformanceAnalyzer:
    """Analyze system and agent performance."""

    def __init__(self, db_manager: DatabaseManager):
        """Initialize performance analyzer.

        Args:
            db_manager: Database manager
        """
        self.db_manager = db_manager

    def analyze_agent_types(self, scenario: Optional[str] = None) -> Dict[str, Any]:
        """Analyze performance by agent type across all simulations.

        Args:
            scenario: Filter by scenario

        Returns:
            Agent type analysis
        """
        session = self.db_manager.get_session()

        try:
            query = session.query(AgentPerformance)

            if scenario:
                query = query.join(Simulation).filter(Simulation.scenario == scenario)

            agents = query.all()

            if not agents:
                return {}

            df = pd.DataFrame([
                {
                    'agent_type': a.agent_type,
                    'tasks_completed': a.tasks_completed,
                    'distance_traveled': a.distance_traveled,
                    'success_rate': a.success_rate or 0
                }
                for a in agents
            ])

            analysis = {}
            for agent_type in df['agent_type'].unique():
                type_data = df[df['agent_type'] == agent_type]

                analysis[agent_type] = {
                    'count': len(type_data),
                    'avg_tasks': float(type_data['tasks_completed'].mean()),
                    'median_tasks': float(type_data['tasks_completed'].median()),
                    'avg_distance': float(type_data['distance_traveled'].mean()),
                    'avg_success_rate': float(type_data['success_rate'].mean()),
                    'efficiency_score': float(
                        type_data['tasks_completed'].mean() / max(type_data['distance_traveled'].mean(), 1)
                    )
                }

            return analysis

        finally:
            session.close()

    def benchmark_scenario_performance(self) -> Dict[str, Any]:
        """Benchmark performance across different scenarios.

        Returns:
            Scenario benchmarks
        """
        session = self.db_manager.get_session()

        try:
            sims = session.query(Simulation).filter(
                Simulation.status == 'completed'
            ).all()

            if not sims:
                return {}

            df = pd.DataFrame([
                {
                    'scenario': s.scenario,
                    'total_harvested': s.total_harvested,
                    'duration': s.duration_seconds,
                    'num_steps': s.num_steps
                }
                for s in sims if s.total_harvested is not None
            ])

            benchmarks = {}
            for scenario in df['scenario'].unique():
                scenario_data = df[df['scenario'] == scenario]

                benchmarks[scenario] = {
                    'simulations': len(scenario_data),
                    'avg_harvest': float(scenario_data['total_harvested'].mean()),
                    'max_harvest': float(scenario_data['total_harvested'].max()),
                    'min_harvest': float(scenario_data['total_harvested'].min()),
                    'avg_duration': float(scenario_data['duration'].mean()),
                    'throughput': float(scenario_data['total_harvested'].mean() / scenario_data['duration'].mean())
                }

            return benchmarks

        finally:
            session.close()
