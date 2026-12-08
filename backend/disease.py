from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
import logging
import json

from database import get_db
from models import Prediction, PredictionType, User
from ml.auth import get_optional_user
from schema import (
    DiseaseDetectionRequest,
    DiseaseDetectionResponse,
    DiseaseDetectionDetailedResponse,
    PredictionHistoryResponse,
)
from ml.disease_detector import DiseaseDetector

router = APIRouter()
logger = logging.getLogger(__name__)
detector = None


def get_detector():
    global detector
    if detector is None:
        detector = DiseaseDetector()
    return detector


@router.post("/detect", response_model=DiseaseDetectionResponse)
async def detect_disease(request: DiseaseDetectionRequest):
    """Detect plant disease from base64-encoded leaf image."""
    try:
        det = get_detector()
        prediction = det.predict(
            request.image_base64,
            crop=request.crop,
            district=request.district,
            language=request.language or "en",
        )
        return {
            "disease": prediction["disease"],
            "confidence": prediction["confidence"],
            "treatment": prediction["treatment"],
            "severity": prediction["severity"],
            "symptoms": prediction["symptoms"],
            "causes": prediction["causes"],
            "affected_percentage": prediction["affected_percentage"],
            "crop": request.crop,
            "district": request.district,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Error detecting disease: {e}")
        raise HTTPException(status_code=500, detail="Failed to analyze leaf image.")


@router.post("/detect-detailed", response_model=DiseaseDetectionDetailedResponse)
async def detect_disease_detailed(
    request: DiseaseDetectionRequest,
    user_id: int = None,
    current_user: User = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Analyze leaf photo with OpenCV + RandomForest ML model and optionally persist to DB."""
    try:
        det = get_detector()
        prediction = det.predict(
            request.image_base64,
            crop=request.crop,
            district=request.district,
            language=request.language or "en",
        )

        effective_user_id = current_user.id if current_user else user_id
        try:
            db_prediction = Prediction(
                user_id=effective_user_id,
                prediction_type=PredictionType.disease.value,
                crop=request.crop,
                district=request.district,
                input_data=json.dumps({"image_size": len(request.image_base64)}),
                result=json.dumps(prediction),
                confidence=prediction["confidence"],
            )
            db.add(db_prediction)
            db.commit()
        except Exception as db_error:
            db.rollback()
            logger.warning(f"Prediction DB save skipped: {db_error}")

        return {
            "disease": prediction["disease"],
            "confidence": prediction["confidence"],
            "treatment": prediction["treatment"],
            "severity": prediction["severity"],
            "symptoms": prediction["symptoms"],
            "causes": prediction["causes"],
            "affected_percentage": prediction["affected_percentage"],
            "crop": request.crop,
            "district": request.district,
            "recommendations": prediction["recommendations"],
            "model_name": prediction["model_name"],
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Error in detailed disease detection: {e}")
        raise HTTPException(status_code=500, detail="Failed to analyze leaf image.")


@router.get("/analysis-history/{user_id}", response_model=PredictionHistoryResponse)
async def get_disease_analysis_history(user_id: int, db: Session = Depends(get_db)):
    """Get last 10 disease detection analyses for a user."""
    try:
        predictions = (
            db.query(Prediction)
            .filter(
                Prediction.user_id == user_id,
                Prediction.prediction_type == PredictionType.disease.value,
            )
            .order_by(Prediction.created_at.desc())
            .limit(10)
            .all()
        )
        analyses = []
        for p in predictions:
            try:
                parsed_result = json.loads(p.result) if p.result else {}
            except Exception:
                parsed_result = {}
            analyses.append({
                "id": p.id,
                "crop": p.crop,
                "district": p.district,
                "result": parsed_result,
                "confidence": p.confidence,
                "analyzed_at": p.created_at.isoformat() if p.created_at else "",
            })
        return {
            "user_id": user_id,
            "total_analyses": len(analyses),
            "analyses": analyses,
        }
    except Exception as e:
        logger.error(f"Error fetching disease history: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch analysis history")
