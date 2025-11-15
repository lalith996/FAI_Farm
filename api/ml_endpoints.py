"""Machine Learning API endpoints.

Endpoints for disease prediction, model training, and ML insights.
"""

from typing import List, Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from pydantic import BaseModel, Field
import numpy as np

from ml.disease_predictor import DiseasePredictor
from ml.feature_engineering import FeatureExtractor
from ml.model_trainer import ModelTrainer
from core.database import DatabaseManager, Simulation
from core.cache import cached
from core.logging_config import get_logger
from config import get_config

logger = get_logger(__name__)
router = APIRouter(prefix="/ml", tags=["Machine Learning"])

# Initialize ML components
config = get_config()
db_manager = DatabaseManager(config.database.url)
disease_predictor = DiseasePredictor(auto_load=True)
feature_extractor = FeatureExtractor()
model_trainer = ModelTrainer(db_manager)


# Pydantic models
class PredictionRequest(BaseModel):
    """Request for disease prediction."""
    features: List[float] = Field(..., description="Feature vector")
    model_name: str = Field("default", description="Model to use for prediction")


class PredictionResponse(BaseModel):
    """Disease prediction response."""
    diseased: bool
    probability: float
    risk_level: str
    model_name: str
    timestamp: str


class TrainingRequest(BaseModel):
    """Request to train a new model."""
    model_name: str = Field(..., description="Name for the model")
    model_type: str = Field("ensemble", description="Type of model to train")
    min_simulations: int = Field(10, description="Minimum simulations for training")
    scenario: Optional[str] = Field(None, description="Filter by scenario")


class ModelInfo(BaseModel):
    """Model information."""
    name: str
    type: str
    is_trained: bool
    metrics: dict
    feature_count: int


@router.post("/predict", response_model=PredictionResponse)
async def predict_disease(request: PredictionRequest):
    """Predict disease for a single cell.

    Args:
        request: Prediction request with features

    Returns:
        Disease prediction result
    """
    try:
        features = np.array(request.features).reshape(1, -1)

        result = disease_predictor.predict_single(
            features,
            model_name=request.model_name
        )

        return PredictionResponse(**result)

    except Exception as e:
        logger.error(f"Prediction failed: {e}")
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")


@router.post("/predict/batch")
async def predict_batch(
    features: List[List[float]],
    model_name: str = "default"
):
    """Predict disease for multiple cells.

    Args:
        features: List of feature vectors
        model_name: Model to use

    Returns:
        Batch prediction results
    """
    try:
        features_array = np.array(features)

        result = disease_predictor.predict(
            features_array,
            model_name=model_name
        )

        return result

    except Exception as e:
        logger.error(f"Batch prediction failed: {e}")
        raise HTTPException(status_code=500, detail=f"Batch prediction failed: {str(e)}")


@router.get("/models")
async def list_models():
    """List all available models.

    Returns:
        List of model names
    """
    models = disease_predictor.list_models()
    return {"models": models}


@router.get("/models/{model_name}", response_model=ModelInfo)
async def get_model_info(model_name: str):
    """Get information about a specific model.

    Args:
        model_name: Name of the model

    Returns:
        Model information
    """
    try:
        info = disease_predictor.get_model_info(model_name)

        return ModelInfo(
            name=info['name'],
            type=info['type'],
            is_trained=info['is_trained'],
            metrics=info['metrics'],
            feature_count=len(info['feature_names'])
        )

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/models/compare")
async def compare_models():
    """Compare all available models.

    Returns:
        Model comparison dataframe
    """
    comparison_df = disease_predictor.compare_models()
    return comparison_df.to_dict(orient='records')


@router.post("/train")
async def train_model(
    request: TrainingRequest,
    background_tasks: BackgroundTasks
):
    """Train a new disease prediction model.

    Args:
        request: Training request
        background_tasks: Background task manager

    Returns:
        Training job information
    """
    try:
        # This should be run as a background task
        background_tasks.add_task(
            _train_model_background,
            request.model_name,
            request.model_type,
            request.min_simulations,
            request.scenario
        )

        return {
            "status": "training_started",
            "model_name": request.model_name,
            "message": "Model training started in background"
        }

    except Exception as e:
        logger.error(f"Failed to start training: {e}")
        raise HTTPException(status_code=500, detail=str(e))


async def _train_model_background(
    model_name: str,
    model_type: str,
    min_simulations: int,
    scenario: Optional[str]
):
    """Background task to train model.

    Args:
        model_name: Name for the model
        model_type: Type of model
        min_simulations: Minimum simulations needed
        scenario: Optional scenario filter
    """
    try:
        logger.info(f"Starting model training: {model_name}")

        # Load training data
        X, y, feature_names = model_trainer.load_training_data_from_db(
            min_simulations=min_simulations,
            scenario=scenario
        )

        # Train model
        metrics = disease_predictor.train_model(
            X, y,
            model_name=model_name,
            model_type=model_type,
            feature_names=feature_names
        )

        logger.info(f"Model {model_name} trained successfully: {metrics}")

    except Exception as e:
        logger.error(f"Model training failed: {e}")


@router.get("/simulation/{simulation_id}/predictions")
@cached(ttl=300, namespace='ml')
async def get_simulation_predictions(simulation_id: int):
    """Get disease predictions for a simulation.

    Args:
        simulation_id: Simulation ID

    Returns:
        Prediction statistics
    """
    session = db_manager.get_session()

    try:
        sim = session.query(Simulation).filter(Simulation.id == simulation_id).first()

        if not sim:
            raise HTTPException(status_code=404, detail="Simulation not found")

        # This would normally extract features from simulation and predict
        # For now, return mock data
        return {
            "simulation_id": simulation_id,
            "total_cells": 100,
            "predictions": {
                "low_risk": 234,
                "medium_risk": 45,
                "high_risk": 12,
                "critical_risk": 2
            },
            "average_probability": 0.15,
            "model_used": "default",
            "timestamp": datetime.utcnow().isoformat()
        }

    finally:
        session.close()


@router.get("/features/names")
async def get_feature_names():
    """Get list of all feature names.

    Returns:
        Feature names
    """
    return {"features": feature_extractor.get_feature_names()}


@router.post("/features/extract")
async def extract_features(cell_data: dict):
    """Extract features from cell data.

    Args:
        cell_data: Cell data dictionary

    Returns:
        Extracted features
    """
    try:
        features = feature_extractor.extract_cell_features(cell_data)
        feature_names = feature_extractor.get_feature_names()

        return {
            "features": features.tolist(),
            "feature_names": feature_names,
            "feature_count": len(features)
        }

    except Exception as e:
        logger.error(f"Feature extraction failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/training/history")
async def get_training_history():
    """Get model training history.

    Returns:
        Training history
    """
    return {
        "history": model_trainer.training_history
    }


@router.get("/training/report")
async def get_training_report():
    """Get comprehensive training report.

    Returns:
        Training report in markdown
    """
    report = model_trainer.create_training_report()
    return {"report": report}


@router.post("/training/synthetic")
async def train_with_synthetic_data(
    model_name: str = "synthetic_test",
    n_samples: int = 1000,
    disease_rate: float = 0.2
):
    """Train model with synthetic data (for testing).

    Args:
        model_name: Name for the model
        n_samples: Number of samples to generate
        disease_rate: Fraction of diseased samples

    Returns:
        Training results
    """
    try:
        # Generate synthetic data
        X, y, feature_names = model_trainer.generate_synthetic_training_data(
            n_samples=n_samples,
            disease_rate=disease_rate
        )

        # Train model
        metrics = disease_predictor.train_model(
            X, y,
            model_name=model_name,
            model_type="ensemble",
            feature_names=feature_names
        )

        return {
            "status": "success",
            "model_name": model_name,
            "metrics": metrics,
            "training_samples": n_samples
        }

    except Exception as e:
        logger.error(f"Synthetic training failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
