"""Feature engineering for machine learning models.

Extracts and transforms simulation data into features for ML models.
"""

from typing import List, Dict, Any, Optional, Tuple
import numpy as np
import pandas as pd
from datetime import datetime
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)


class FeatureExtractor:
    """Extract features from simulation data for ML models."""

    def __init__(self):
        """Initialize feature extractor."""
        self.feature_names = []
        self.scaler = None

    def extract_cell_features(
        self,
        cell_data: Dict[str, Any],
        neighbor_data: Optional[List[Dict[str, Any]]] = None,
        historical_data: Optional[List[Dict[str, Any]]] = None
    ) -> np.ndarray:
        """Extract features for a single cell.

        Args:
            cell_data: Current cell data
            neighbor_data: Data from neighboring cells
            historical_data: Historical data for this cell

        Returns:
            Feature vector
        """
        features = []

        # Current state features
        features.extend(self._extract_current_state_features(cell_data))

        # Neighbor features
        if neighbor_data:
            features.extend(self._extract_neighbor_features(neighbor_data))
        else:
            features.extend([0] * 10)  # Placeholder

        # Historical/temporal features
        if historical_data:
            features.extend(self._extract_temporal_features(historical_data))
        else:
            features.extend([0] * 8)  # Placeholder

        # Environmental features
        features.extend(self._extract_environmental_features(cell_data))

        return np.array(features, dtype=np.float32)

    def _extract_current_state_features(self, cell_data: Dict[str, Any]) -> List[float]:
        """Extract features from current cell state.

        Args:
            cell_data: Cell data

        Returns:
            List of features
        """
        features = []

        # Cell state (one-hot encoded)
        state_mapping = {
            'unprepared': 0, 'ploughed': 1, 'sown': 2, 'growing': 3,
            'need_water': 4, 'diseased': 5, 'ready_to_harvest': 6, 'harvested': 7
        }
        state = cell_data.get('state', 'unprepared')
        state_idx = state_mapping.get(state, 0)

        # One-hot encoding for state
        state_one_hot = [0] * 8
        state_one_hot[state_idx] = 1
        features.extend(state_one_hot)

        # Growth progress
        features.append(cell_data.get('growth_progress', 0.0))

        # Water level
        features.append(cell_data.get('water_level', 0.5))

        # Soil quality
        features.append(cell_data.get('soil_quality', 1.0))

        # Days since last watering
        features.append(cell_data.get('days_since_watering', 0))

        # Days since planting
        features.append(cell_data.get('days_since_planting', 0))

        # Position features (normalized)
        x = cell_data.get('x', 0)
        y = cell_data.get('y', 0)
        grid_size = cell_data.get('grid_size', 100)
        features.append(x / grid_size)
        features.append(y / grid_size)

        return features

    def _extract_neighbor_features(self, neighbor_data: List[Dict[str, Any]]) -> List[float]:
        """Extract aggregate features from neighboring cells.

        Args:
            neighbor_data: List of neighbor cell data

        Returns:
            List of features
        """
        features = []

        if not neighbor_data:
            return [0] * 10

        # Count of diseased neighbors
        diseased_count = sum(1 for n in neighbor_data if n.get('state') == 'diseased')
        features.append(diseased_count)

        # Count of healthy growing neighbors
        growing_count = sum(1 for n in neighbor_data if n.get('state') == 'growing')
        features.append(growing_count)

        # Count of water-deficient neighbors
        need_water_count = sum(1 for n in neighbor_data if n.get('state') == 'need_water')
        features.append(need_water_count)

        # Average water level in neighborhood
        water_levels = [n.get('water_level', 0.5) for n in neighbor_data]
        avg_water = np.mean(water_levels) if water_levels else 0.5
        features.append(avg_water)

        # Min water level in neighborhood
        min_water = np.min(water_levels) if water_levels else 0.5
        features.append(min_water)

        # Average growth progress in neighborhood
        growth_levels = [n.get('growth_progress', 0) for n in neighbor_data]
        avg_growth = np.mean(growth_levels) if growth_levels else 0
        features.append(avg_growth)

        # Soil quality variance
        soil_qualities = [n.get('soil_quality', 1.0) for n in neighbor_data]
        soil_variance = np.var(soil_qualities) if soil_qualities else 0
        features.append(soil_variance)

        # Density of neighbors
        features.append(len(neighbor_data))

        # Homogeneity score (same state as neighbors)
        if neighbor_data:
            states = [n.get('state') for n in neighbor_data]
            most_common = max(set(states), key=states.count)
            homogeneity = states.count(most_common) / len(states)
            features.append(homogeneity)
        else:
            features.append(0)

        # Disease pressure (weighted by distance)
        disease_pressure = diseased_count / max(len(neighbor_data), 1)
        features.append(disease_pressure)

        return features

    def _extract_temporal_features(self, historical_data: List[Dict[str, Any]]) -> List[float]:
        """Extract temporal/historical features.

        Args:
            historical_data: Historical data points

        Returns:
            List of features
        """
        features = []

        if not historical_data:
            return [0] * 8

        # Trend in water level (increasing/decreasing)
        water_levels = [h.get('water_level', 0.5) for h in historical_data]
        if len(water_levels) >= 2:
            water_trend = water_levels[-1] - water_levels[0]
        else:
            water_trend = 0
        features.append(water_trend)

        # Growth rate
        growth_levels = [h.get('growth_progress', 0) for h in historical_data]
        if len(growth_levels) >= 2:
            growth_rate = (growth_levels[-1] - growth_levels[0]) / len(growth_levels)
        else:
            growth_rate = 0
        features.append(growth_rate)

        # Number of state changes
        states = [h.get('state') for h in historical_data]
        state_changes = sum(1 for i in range(1, len(states)) if states[i] != states[i-1])
        features.append(state_changes)

        # Time in current state
        time_in_state = sum(1 for s in reversed(states) if s == states[-1])
        features.append(time_in_state)

        # Disease history (ever been diseased)
        ever_diseased = 1 if 'diseased' in states else 0
        features.append(ever_diseased)

        # Watering frequency
        watering_events = sum(1 for h in historical_data if h.get('watered', False))
        features.append(watering_events / max(len(historical_data), 1))

        # Volatility in water level
        water_volatility = np.std(water_levels) if len(water_levels) > 1 else 0
        features.append(water_volatility)

        # Recovery rate (if was diseased, how long to recover)
        recovery_time = 0
        was_diseased = False
        for h in historical_data:
            if h.get('state') == 'diseased':
                was_diseased = True
                recovery_time = 0
            elif was_diseased and h.get('state') != 'diseased':
                recovery_time += 1
        features.append(recovery_time)

        return features

    def _extract_environmental_features(self, cell_data: Dict[str, Any]) -> List[float]:
        """Extract environmental features.

        Args:
            cell_data: Cell data

        Returns:
            List of features
        """
        features = []

        # Season (encoded as 0-3)
        season = cell_data.get('season', 0)
        features.append(season / 4.0)

        # Temperature
        temperature = cell_data.get('temperature', 20.0)
        features.append(temperature / 40.0)  # Normalize to 0-1

        # Humidity
        humidity = cell_data.get('humidity', 0.5)
        features.append(humidity)

        # Rainfall
        rainfall = cell_data.get('rainfall', 0.0)
        features.append(rainfall)

        # Sunlight exposure
        sunlight = cell_data.get('sunlight', 1.0)
        features.append(sunlight)

        return features

    def extract_batch_features(
        self,
        cells_data: List[Dict[str, Any]],
        grid_data: Optional[Dict[Tuple[int, int], Dict[str, Any]]] = None
    ) -> np.ndarray:
        """Extract features for multiple cells.

        Args:
            cells_data: List of cell data dictionaries
            grid_data: Complete grid data for neighbor lookup

        Returns:
            Feature matrix (n_samples, n_features)
        """
        features_list = []

        for cell in cells_data:
            # Get neighbors if grid data provided
            neighbors = None
            if grid_data and 'x' in cell and 'y' in cell:
                neighbors = self._get_neighbors(cell['x'], cell['y'], grid_data)

            # Extract features
            cell_features = self.extract_cell_features(cell, neighbors)
            features_list.append(cell_features)

        return np.array(features_list)

    def _get_neighbors(
        self,
        x: int,
        y: int,
        grid_data: Dict[Tuple[int, int], Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Get data for neighboring cells.

        Args:
            x: Cell x coordinate
            y: Cell y coordinate
            grid_data: Complete grid data

        Returns:
            List of neighbor data
        """
        neighbors = []
        offsets = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]

        for dx, dy in offsets:
            nx, ny = x + dx, y + dy
            if (nx, ny) in grid_data:
                neighbors.append(grid_data[(nx, ny)])

        return neighbors

    def create_dataframe_from_simulation(
        self,
        simulation_metrics: List[Dict[str, Any]]
    ) -> pd.DataFrame:
        """Create feature dataframe from simulation metrics.

        Args:
            simulation_metrics: List of metric dictionaries from simulation

        Returns:
            DataFrame with features
        """
        records = []

        for metric in simulation_metrics:
            record = {
                'step': metric.get('step', 0),
                'total_harvested': metric.get('total_harvested', 0),
                'cells_ploughed': metric.get('cells_ploughed', 0),
                'cells_sown': metric.get('cells_sown', 0),
                'cells_growing': metric.get('cells_growing', 0),
                'cells_harvested': metric.get('cells_harvested', 0),
                'cells_diseased': metric.get('cells_diseased', 0),
                'active_agents': metric.get('active_agents', 0),
                'total_water_used': metric.get('total_water_used', 0),
            }

            # Derived features
            total_cells = (
                record['cells_ploughed'] + record['cells_sown'] +
                record['cells_growing'] + record['cells_harvested'] +
                record['cells_diseased']
            )
            record['disease_rate'] = record['cells_diseased'] / max(total_cells, 1)
            record['harvest_efficiency'] = record['total_harvested'] / max(record['step'], 1)
            record['water_efficiency'] = record['total_harvested'] / max(record['total_water_used'], 1)

            records.append(record)

        return pd.DataFrame(records)

    def engineer_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Engineer additional features from dataframe.

        Args:
            df: Input dataframe

        Returns:
            DataFrame with engineered features
        """
        df = df.copy()

        # Rolling statistics (if enough data)
        if len(df) >= 5:
            df['disease_rate_ma5'] = df['disease_rate'].rolling(window=5).mean()
            df['harvest_efficiency_ma5'] = df['harvest_efficiency'].rolling(window=5).mean()
            df['disease_rate_std5'] = df['disease_rate'].rolling(window=5).std()
        else:
            df['disease_rate_ma5'] = df['disease_rate']
            df['harvest_efficiency_ma5'] = df['harvest_efficiency']
            df['disease_rate_std5'] = 0

        # Lag features
        df['disease_rate_lag1'] = df['disease_rate'].shift(1).fillna(0)
        df['disease_rate_lag2'] = df['disease_rate'].shift(2).fillna(0)

        # Difference features
        df['disease_rate_diff'] = df['disease_rate'].diff().fillna(0)
        df['harvest_diff'] = df['total_harvested'].diff().fillna(0)

        # Cumulative features
        df['cumulative_diseased'] = df['cells_diseased'].cumsum()
        df['cumulative_harvested'] = df['total_harvested'].cumsum()

        # Fill NaN values
        df = df.fillna(0)

        return df

    def get_feature_names(self) -> List[str]:
        """Get names of all features.

        Returns:
            List of feature names
        """
        return [
            # Current state (one-hot)
            'state_unprepared', 'state_ploughed', 'state_sown', 'state_growing',
            'state_need_water', 'state_diseased', 'state_ready_to_harvest', 'state_harvested',
            # Current properties
            'growth_progress', 'water_level', 'soil_quality',
            'days_since_watering', 'days_since_planting',
            'position_x', 'position_y',
            # Neighbor features
            'neighbor_diseased_count', 'neighbor_growing_count', 'neighbor_need_water_count',
            'neighbor_avg_water', 'neighbor_min_water', 'neighbor_avg_growth',
            'neighbor_soil_variance', 'neighbor_density', 'neighbor_homogeneity',
            'disease_pressure',
            # Temporal features
            'water_trend', 'growth_rate', 'state_changes', 'time_in_state',
            'ever_diseased', 'watering_frequency', 'water_volatility', 'recovery_time',
            # Environmental features
            'season', 'temperature', 'humidity', 'rainfall', 'sunlight'
        ]
