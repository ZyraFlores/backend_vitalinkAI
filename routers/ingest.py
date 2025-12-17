from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime
from database import get_db
from utils.auth_utils import get_current_user
from models_db import Metrics
import numpy as np
import joblib
import os

router = APIRouter(prefix="/ingest", tags=["Ingest + AI"])

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
MODEL_PATH = os.path.join(PROJECT_ROOT, "model.joblib")
SCALER_PATH = os.path.join(PROJECT_ROOT, "scaler.joblib")

model = joblib.load(MODEL_PATH)
scaler = joblib.load(SCALER_PATH)

class MetricsData(BaseModel):
    heart_rate: float
    motion_intensity: float


@router.post("/")
def ingest_and_analyze(
    data: MetricsData,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    try:
       
        X = np.array([[data.heart_rate, data.motion_intensity]])
        X_scaled = scaler.transform(X)
        pred = model.predict(X_scaled)[0]
        score = model.decision_function(X_scaled)[0]
        prob_normal = 1 / (1 + np.exp(-5 * score))
        confidence_normal = int(round(prob_normal * 100))
        confidence_anomaly = 100 - confidence_normal

        label = "STRESSED" if pred == -1 else "NORMAL"

        new_record = Metrics(
            user_id=current_user.id,
            heart_rate=data.heart_rate,
            motion_intensity=data.motion_intensity,
            prediction=label,
            anomaly_score=float(score),
            confidence_normal=confidence_normal,
            confidence_anomaly=confidence_anomaly,
            timestamp=datetime.utcnow(),
        )

        db.add(new_record)
        db.commit()
        db.refresh(new_record)

        return {
            "message": "Metrics + AI prediction saved.",
            "record_id": new_record.id,
            "prediction": label,
            "anomaly_score": score,
            "confidence_normal": confidence_normal,
            "confidence_anomaly": confidence_anomaly
        }

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
