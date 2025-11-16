"""Disease prediction models using machine learning.

Predicts disease outbreak probability and severity using ensemble methods.
"""

from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import pandas as pd
from datetime import datetime
import joblib
import logging
from pathlib import Path

from sklearn.ensemble import (
    RandomForestClassifier,
    GradientBoostingClassifier,
    VotingClassifier
)
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    classification_report,
    confusion_matrix
)

logger = logging.getLogger(__name__)


class DiseasePredictionModel:
    """ML model for predicting crop disease."""

    def __init__(
        self,
        model_type: str = 'ensemble',
        random_state: int = 42
    ):
        """Initialize disease prediction model.

        Args:
            model_type: Type of model ('rf', 'gb', 'lr', 'ensemble')
            random_state: Random seed for reproducibility
        """
        self.model_type = model_type
        self.random_state = random_state
        self.model = None
        self.scaler = StandardScaler()
        self.is_trained = False
        self.feature_names = []
        self.metrics = {}

        self._init_model()

    def _init_model(self):
        """Initialize the ML model based on type."""
        if self.model_type == 'rf':
            self.model = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                min_samples_split=5,
                min_samples_leaf=2,
                random_state=self.random_state,
                n_jobs=-1
            )
        elif self.model_type == 'gb':
            self.model = GradientBoostingClassifier(
                n_estimators=100,
                learning_rate=0.1,
                max_depth=5,
                random_state=self.random_state
            )
        elif self.model_type == 'lr':
            self.model = LogisticRegression(
                max_iter=1000,
                random_state=self.random_state
            )
        elif self.model_type == 'ensemble':
            # Ensemble of multiple models
            rf = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                random_state=self.random_state,
                n_jobs=-1
            )
            gb = GradientBoostingClassifier(
                n_estimators=100,
                learning_rate=0.1,
                max_depth=5,
                random_state=self.random_state
            )
            lr = LogisticRegression(
                max_iter=1000,
                random_state=self.random_state
            )

            self.model = VotingClassifier(
                estimators=[('rf', rf), ('gb', gb), ('lr', lr)],
                voting='soft',
                n_jobs=-1
            )
        else:
            raise ValueError(f"Unknown model type: {self.model_type}")

    def train(
        self,
        X: np.ndarray,
        y: np.ndarray,
        feature_names: Optional[List[str]] = None,
        validation_split: float = 0.2
    ) -> Dict[str, float]:
        """Train the disease prediction model.

        Args:
            X: Feature matrix (n_samples, n_features)
            y: Target labels (0=healthy, 1=diseased)
            feature_names: Names of features
            validation_split: Fraction of data for validation

        Returns:
            Dictionary of training metrics
        """
        logger.info(f"Training {self.model_type} model on {len(X)} samples")

        # Store feature names
        if feature_names:
            self.feature_names = feature_names

        # Split data
        X_train, X_val, y_train, y_val = train_test_split(
            X, y, test_size=validation_split, random_state=self.random_state, stratify=y
        )

        # Scale features
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_val_scaled = self.scaler.transform(X_val)

        # Train model
        self.model.fit(X_train_scaled, y_train)
        self.is_trained = True

        # Evaluate
        y_pred = self.model.predict(X_val_scaled)
        y_pred_proba = self.model.predict_proba(X_val_scaled)[:, 1]

        self.metrics = {
            'accuracy': accuracy_score(y_val, y_pred),
            'precision': precision_score(y_val, y_pred, zero_division=0),
            'recall': recall_score(y_val, y_pred, zero_division=0),
            'f1': f1_score(y_val, y_pred, zero_division=0),
            'roc_auc': roc_auc_score(y_val, y_pred_proba),
            'train_size': len(X_train),
            'val_size': len(X_val),
        }

        logger.info(f"Model trained - Accuracy: {self.metrics['accuracy']:.3f}, "
                   f"F1: {self.metrics['f1']:.3f}, ROC-AUC: {self.metrics['roc_auc']:.3f}")

        # Cross-validation scores
        cv_scores = cross_val_score(
            self.model, X_train_scaled, y_train, cv=5, scoring='f1'
        )
        self.metrics['cv_f1_mean'] = cv_scores.mean()
        self.metrics['cv_f1_std'] = cv_scores.std()

        # Feature importance (if available)
        if hasattr(self.model, 'feature_importances_'):
            self.metrics['feature_importance'] = dict(zip(
                feature_names or range(X.shape[1]),
                self.model.feature_importances_
            ))
        elif hasattr(self.model, 'estimators_'):
            # For ensemble, use first estimator
            if hasattr(self.model.estimators_[0], 'feature_importances_'):
                self.metrics['feature_importance'] = dict(zip(
                    feature_names or range(X.shape[1]),
                    self.model.estimators_[0].feature_importances_
                ))

        return self.metrics

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Predict disease labels.

        Args:
            X: Feature matrix

        Returns:
            Predicted labels (0=healthy, 1=diseased)
        """
        if not self.is_trained:
            raise ValueError("Model must be trained before prediction")

        X_scaled = self.scaler.transform(X)
        return self.model.predict(X_scaled)

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        """Predict disease probability.

        Args:
            X: Feature matrix

        Returns:
            Probability of disease for each sample
        """
        if not self.is_trained:
            raise ValueError("Model must be trained before prediction")

        X_scaled = self.scaler.transform(X)
        return self.model.predict_proba(X_scaled)[:, 1]

    def predict_risk_level(self, X: np.ndarray) -> List[str]:
        """Predict disease risk level.

        Args:
            X: Feature matrix

        Returns:
            List of risk levels ('low', 'medium', 'high', 'critical')
        """
        probabilities = self.predict_proba(X)

        risk_levels = []
        for prob in probabilities:
            if prob < 0.25:
                risk_levels.append('low')
            elif prob < 0.5:
                risk_levels.append('medium')
            elif prob < 0.75:
                risk_levels.append('high')
            else:
                risk_levels.append('critical')

        return risk_levels

    def get_feature_importance(self, top_n: int = 10) -> List[Tuple[str, float]]:
        """Get top N most important features.

        Args:
            top_n: Number of top features to return

        Returns:
            List of (feature_name, importance) tuples
        """
        if 'feature_importance' not in self.metrics:
            return []

        importance = self.metrics['feature_importance']
        sorted_features = sorted(
            importance.items(),
            key=lambda x: x[1],
            reverse=True
        )

        return sorted_features[:top_n]

    def save(self, filepath: str):
        """Save model to disk.

        Args:
            filepath: Path to save model
        """
        if not self.is_trained:
            raise ValueError("Cannot save untrained model")

        model_data = {
            'model': self.model,
            'scaler': self.scaler,
            'model_type': self.model_type,
            'feature_names': self.feature_names,
            'metrics': self.metrics,
            'random_state': self.random_state
        }

        joblib.dump(model_data, filepath)
        logger.info(f"Model saved to {filepath}")

    @classmethod
    def load(cls, filepath: str) -> 'DiseasePredictionModel':
        """Load model from disk.

        Args:
            filepath: Path to load model from

        Returns:
            Loaded model instance
        """
        model_data = joblib.load(filepath)

        instance = cls(
            model_type=model_data['model_type'],
            random_state=model_data['random_state']
        )

        instance.model = model_data['model']
        instance.scaler = model_data['scaler']
        instance.feature_names = model_data['feature_names']
        instance.metrics = model_data['metrics']
        instance.is_trained = True

        logger.info(f"Model loaded from {filepath}")
        return instance


class DiseasePredictor:
    """High-level interface for disease prediction."""

    def __init__(
        self,
        model_dir: str = "models/disease",
        auto_load: bool = True
    ):
        """Initialize disease predictor.

        Args:
            model_dir: Directory for model storage
            auto_load: Automatically load existing models
        """
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)

        self.models: Dict[str, DiseasePredictionModel] = {}

        if auto_load:
            self._load_existing_models()

    def _load_existing_models(self):
        """Load all existing models from disk."""
        for model_file in self.model_dir.glob("*.joblib"):
            try:
                model_name = model_file.stem
                self.models[model_name] = DiseasePredictionModel.load(str(model_file))
                logger.info(f"Loaded model: {model_name}")
            except Exception as e:
                logger.error(f"Failed to load {model_file}: {e}")

    def train_model(
        self,
        X: np.ndarray,
        y: np.ndarray,
        model_name: str = "default",
        model_type: str = "ensemble",
        feature_names: Optional[List[str]] = None
    ) -> Dict[str, float]:
        """Train a new disease prediction model.

        Args:
            X: Feature matrix
            y: Target labels
            model_name: Name for the model
            model_type: Type of model to train
            feature_names: Feature names

        Returns:
            Training metrics
        """
        model = DiseasePredictionModel(model_type=model_type)
        metrics = model.train(X, y, feature_names)

        # Save model
        model_path = self.model_dir / f"{model_name}.joblib"
        model.save(str(model_path))

        # Store in registry
        self.models[model_name] = model

        return metrics

    def predict(
        self,
        X: np.ndarray,
        model_name: str = "default"
    ) -> Dict[str, Any]:
        """Make disease prediction.

        Args:
            X: Feature matrix
            model_name: Name of model to use

        Returns:
            Prediction results
        """
        if model_name not in self.models:
            raise ValueError(f"Model '{model_name}' not found")

        model = self.models[model_name]

        predictions = model.predict(X)
        probabilities = model.predict_proba(X)
        risk_levels = model.predict_risk_level(X)

        return {
            'predictions': predictions.tolist(),
            'probabilities': probabilities.tolist(),
            'risk_levels': risk_levels,
            'model_name': model_name,
            'model_type': model.model_type,
            'timestamp': datetime.utcnow().isoformat()
        }

    def predict_single(
        self,
        features: np.ndarray,
        model_name: str = "default"
    ) -> Dict[str, Any]:
        """Predict disease for a single cell.

        Args:
            features: Feature vector
            model_name: Model to use

        Returns:
            Prediction result
        """
        if len(features.shape) == 1:
            features = features.reshape(1, -1)

        result = self.predict(features, model_name)

        return {
            'diseased': bool(result['predictions'][0]),
            'probability': result['probabilities'][0],
            'risk_level': result['risk_levels'][0],
            'model_name': model_name,
            'timestamp': result['timestamp']
        }

    def get_model_info(self, model_name: str = "default") -> Dict[str, Any]:
        """Get information about a model.

        Args:
            model_name: Name of model

        Returns:
            Model information
        """
        if model_name not in self.models:
            raise ValueError(f"Model '{model_name}' not found")

        model = self.models[model_name]

        return {
            'name': model_name,
            'type': model.model_type,
            'is_trained': model.is_trained,
            'metrics': model.metrics,
            'feature_names': model.feature_names,
            'top_features': model.get_feature_importance(10)
        }

    def list_models(self) -> List[str]:
        """List all available models.

        Returns:
            List of model names
        """
        return list(self.models.keys())

    def compare_models(self) -> pd.DataFrame:
        """Compare metrics across all models.

        Returns:
            DataFrame with model comparison
        """
        comparison = []

        for name, model in self.models.items():
            if model.is_trained:
                comparison.append({
                    'model_name': name,
                    'model_type': model.model_type,
                    'accuracy': model.metrics.get('accuracy', 0),
                    'precision': model.metrics.get('precision', 0),
                    'recall': model.metrics.get('recall', 0),
                    'f1': model.metrics.get('f1', 0),
                    'roc_auc': model.metrics.get('roc_auc', 0),
                })

        return pd.DataFrame(comparison)
