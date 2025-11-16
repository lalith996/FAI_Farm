"""Machine Learning package for FAI-Farm.

Features:
- Disease prediction models
- Crop yield forecasting
- Agent performance optimization
- Anomaly detection
"""

from ml.disease_predictor import DiseasePredictor, DiseasePredictionModel
from ml.feature_engineering import FeatureExtractor
from ml.model_trainer import ModelTrainer

__all__ = [
    'DiseasePredictor',
    'DiseasePredictionModel',
    'FeatureExtractor',
    'ModelTrainer'
]
