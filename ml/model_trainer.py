"""Model training utilities and pipelines.

Automated training, evaluation, and hyperparameter tuning for ML models.
"""

from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import pandas as pd
from datetime import datetime
import logging
from pathlib import Path

from sklearn.model_selection import GridSearchCV, RandomizedSearchCV
from sklearn.metrics import make_scorer, f1_score
import joblib

from ml.disease_predictor import DiseasePredictionModel
from ml.feature_engineering import FeatureExtractor
from core.database import DatabaseManager, Simulation, SimulationMetric

logger = logging.getLogger(__name__)


class ModelTrainer:
    """Automated model training and evaluation."""

    def __init__(
        self,
        db_manager: Optional[DatabaseManager] = None,
        output_dir: str = "models/training"
    ):
        """Initialize model trainer.

        Args:
            db_manager: Database manager for loading training data
            output_dir: Directory for saving training artifacts
        """
        self.db_manager = db_manager
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.feature_extractor = FeatureExtractor()
        self.training_history = []

    def load_training_data_from_db(
        self,
        min_simulations: int = 10,
        scenario: Optional[str] = None
    ) -> Tuple[np.ndarray, np.ndarray, List[str]]:
        """Load training data from database.

        Args:
            min_simulations: Minimum number of simulations to use
            scenario: Filter by scenario type

        Returns:
            Tuple of (X, y, feature_names)
        """
        if not self.db_manager:
            raise ValueError("Database manager not configured")

        logger.info("Loading training data from database...")

        session = self.db_manager.get_session()

        try:
            # Query simulations
            query = session.query(Simulation).filter(
                Simulation.status == 'completed'
            )

            if scenario:
                query = query.filter(Simulation.scenario == scenario)

            simulations = query.limit(min_simulations * 10).all()

            if len(simulations) < min_simulations:
                raise ValueError(
                    f"Not enough simulations: found {len(simulations)}, "
                    f"need {min_simulations}"
                )

            logger.info(f"Found {len(simulations)} completed simulations")

            # Extract features and labels
            X_list = []
            y_list = []

            for sim in simulations:
                # Get metrics
                metrics = session.query(SimulationMetric).filter(
                    SimulationMetric.simulation_id == sim.id
                ).order_by(SimulationMetric.step).all()

                if not metrics:
                    continue

                # Create features from metrics
                for metric in metrics:
                    # Create synthetic features (in real scenario, this would come from cell data)
                    features = {
                        'cells_growing': metric.cells_growing,
                        'cells_diseased': metric.cells_diseased,
                        'water_level': metric.total_water_used / max(metric.step, 1),
                        'neighbor_diseased_count': 0,  # Would need actual grid data
                        'days_since_watering': 0,
                    }

                    # Label: 1 if disease rate increased, 0 otherwise
                    disease_rate = metric.cells_diseased / max(
                        metric.cells_growing + metric.cells_diseased, 1
                    )
                    label = 1 if disease_rate > 0.1 else 0

                    X_list.append(list(features.values()))
                    y_list.append(label)

            X = np.array(X_list)
            y = np.array(y_list)

            feature_names = list(features.keys())

            logger.info(f"Loaded {len(X)} training samples")
            logger.info(f"Class distribution: {np.bincount(y)}")

            return X, y, feature_names

        finally:
            session.close()

    def load_training_data_from_file(
        self,
        filepath: str
    ) -> Tuple[np.ndarray, np.ndarray, List[str]]:
        """Load training data from CSV file.

        Args:
            filepath: Path to CSV file

        Returns:
            Tuple of (X, y, feature_names)
        """
        logger.info(f"Loading training data from {filepath}")

        df = pd.read_csv(filepath)

        # Assume last column is target
        feature_columns = df.columns[:-1]
        target_column = df.columns[-1]

        X = df[feature_columns].values
        y = df[target_column].values
        feature_names = list(feature_columns)

        logger.info(f"Loaded {len(X)} samples with {len(feature_names)} features")

        return X, y, feature_names

    def generate_synthetic_training_data(
        self,
        n_samples: int = 1000,
        disease_rate: float = 0.2
    ) -> Tuple[np.ndarray, np.ndarray, List[str]]:
        """Generate synthetic training data for testing.

        Args:
            n_samples: Number of samples to generate
            disease_rate: Fraction of diseased samples

        Returns:
            Tuple of (X, y, feature_names)
        """
        logger.info(f"Generating {n_samples} synthetic training samples")

        np.random.seed(42)

        # Generate features
        n_diseased = int(n_samples * disease_rate)
        n_healthy = n_samples - n_diseased

        # Healthy cells
        X_healthy = np.random.randn(n_healthy, 20)
        X_healthy[:, 0] += 0.5  # Higher water level
        X_healthy[:, 1] += 0.8  # Higher growth progress

        # Diseased cells
        X_diseased = np.random.randn(n_diseased, 20)
        X_diseased[:, 0] -= 0.5  # Lower water level
        X_diseased[:, 2] += 1.5  # More diseased neighbors

        X = np.vstack([X_healthy, X_diseased])
        y = np.array([0] * n_healthy + [1] * n_diseased)

        # Shuffle
        indices = np.random.permutation(n_samples)
        X = X[indices]
        y = y[indices]

        feature_names = self.feature_extractor.get_feature_names()[:20]

        return X, y, feature_names

    def train_with_hyperparameter_search(
        self,
        X: np.ndarray,
        y: np.ndarray,
        model_type: str = "rf",
        search_type: str = "grid",
        cv: int = 5
    ) -> Tuple[DiseasePredictionModel, Dict[str, Any]]:
        """Train model with hyperparameter search.

        Args:
            X: Feature matrix
            y: Target labels
            model_type: Type of model
            search_type: 'grid' or 'random'
            cv: Number of cross-validation folds

        Returns:
            Tuple of (best_model, search_results)
        """
        logger.info(f"Starting {search_type} search for {model_type} model")

        # Define parameter grids
        param_grids = {
            'rf': {
                'n_estimators': [50, 100, 200],
                'max_depth': [5, 10, 15, None],
                'min_samples_split': [2, 5, 10],
                'min_samples_leaf': [1, 2, 4]
            },
            'gb': {
                'n_estimators': [50, 100, 200],
                'learning_rate': [0.01, 0.1, 0.2],
                'max_depth': [3, 5, 7],
            },
            'lr': {
                'C': [0.001, 0.01, 0.1, 1, 10],
                'penalty': ['l1', 'l2'],
                'solver': ['liblinear', 'saga']
            }
        }

        param_grid = param_grids.get(model_type, param_grids['rf'])

        # Create base model
        model = DiseasePredictionModel(model_type=model_type)

        # Scale features
        X_scaled = model.scaler.fit_transform(X)

        # Search
        scorer = make_scorer(f1_score)

        if search_type == 'grid':
            search = GridSearchCV(
                model.model,
                param_grid,
                scoring=scorer,
                cv=cv,
                n_jobs=-1,
                verbose=1
            )
        else:
            search = RandomizedSearchCV(
                model.model,
                param_grid,
                n_iter=20,
                scoring=scorer,
                cv=cv,
                n_jobs=-1,
                verbose=1,
                random_state=42
            )

        search.fit(X_scaled, y)

        # Update model with best parameters
        model.model = search.best_estimator_
        model.is_trained = True

        results = {
            'best_params': search.best_params_,
            'best_score': search.best_score_,
            'cv_results': pd.DataFrame(search.cv_results_)
        }

        logger.info(f"Best F1 score: {search.best_score_:.3f}")
        logger.info(f"Best parameters: {search.best_params_}")

        return model, results

    def train_multiple_models(
        self,
        X: np.ndarray,
        y: np.ndarray,
        feature_names: List[str],
        model_types: List[str] = ['rf', 'gb', 'lr', 'ensemble']
    ) -> Dict[str, DiseasePredictionModel]:
        """Train multiple model types and compare.

        Args:
            X: Feature matrix
            y: Target labels
            feature_names: Feature names
            model_types: List of model types to train

        Returns:
            Dictionary of trained models
        """
        logger.info(f"Training {len(model_types)} different models")

        models = {}
        results = []

        for model_type in model_types:
            logger.info(f"\n{'='*50}")
            logger.info(f"Training {model_type} model")
            logger.info(f"{'='*50}")

            model = DiseasePredictionModel(model_type=model_type)
            metrics = model.train(X, y, feature_names)

            models[model_type] = model

            results.append({
                'model_type': model_type,
                **metrics
            })

            # Save model
            model_path = self.output_dir / f"disease_{model_type}.joblib"
            model.save(str(model_path))

        # Save comparison
        results_df = pd.DataFrame(results)
        results_df.to_csv(self.output_dir / "model_comparison.csv", index=False)

        logger.info("\nModel Comparison:")
        logger.info(results_df.to_string())

        # Save training history
        self.training_history.append({
            'timestamp': datetime.utcnow().isoformat(),
            'n_samples': len(X),
            'n_features': X.shape[1],
            'model_types': model_types,
            'results': results
        })

        return models

    def evaluate_model(
        self,
        model: DiseasePredictionModel,
        X_test: np.ndarray,
        y_test: np.ndarray
    ) -> Dict[str, Any]:
        """Evaluate model on test data.

        Args:
            model: Trained model
            X_test: Test features
            y_test: Test labels

        Returns:
            Evaluation metrics
        """
        from sklearn.metrics import classification_report, confusion_matrix

        y_pred = model.predict(X_test)
        y_pred_proba = model.predict_proba(X_test)

        # Classification report
        report = classification_report(y_test, y_pred, output_dict=True)

        # Confusion matrix
        cm = confusion_matrix(y_test, y_pred)

        results = {
            'classification_report': report,
            'confusion_matrix': cm.tolist(),
            'accuracy': report['accuracy'],
            'f1_weighted': report['weighted avg']['f1-score'],
            'timestamp': datetime.utcnow().isoformat()
        }

        logger.info("Evaluation Results:")
        logger.info(f"Accuracy: {results['accuracy']:.3f}")
        logger.info(f"F1 (weighted): {results['f1_weighted']:.3f}")
        logger.info(f"\nConfusion Matrix:\n{cm}")

        return results

    def save_training_history(self, filepath: Optional[str] = None):
        """Save training history to file.

        Args:
            filepath: Path to save history (default: output_dir/training_history.json)
        """
        if filepath is None:
            filepath = self.output_dir / "training_history.json"

        import json
        with open(filepath, 'w') as f:
            json.dump(self.training_history, f, indent=2)

        logger.info(f"Training history saved to {filepath}")

    def create_training_report(self) -> str:
        """Create comprehensive training report.

        Returns:
            Markdown formatted report
        """
        report = []
        report.append("# Disease Prediction Model Training Report")
        report.append(f"\nGenerated: {datetime.utcnow().isoformat()}\n")

        if not self.training_history:
            report.append("No training history available.")
            return "\n".join(report)

        latest = self.training_history[-1]

        report.append(f"## Latest Training Session")
        report.append(f"- **Timestamp**: {latest['timestamp']}")
        report.append(f"- **Samples**: {latest['n_samples']}")
        report.append(f"- **Features**: {latest['n_features']}")
        report.append(f"- **Models Trained**: {', '.join(latest['model_types'])}\n")

        report.append("## Model Performance\n")

        results_df = pd.DataFrame(latest['results'])
        report.append(results_df.to_markdown(index=False))

        report.append("\n## Best Model\n")
        best_model = results_df.loc[results_df['f1'].idxmax()]
        report.append(f"- **Type**: {best_model['model_type']}")
        report.append(f"- **Accuracy**: {best_model['accuracy']:.3f}")
        report.append(f"- **F1 Score**: {best_model['f1']:.3f}")
        report.append(f"- **ROC-AUC**: {best_model['roc_auc']:.3f}")

        return "\n".join(report)
