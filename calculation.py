from sqlalchemy.orm import Session
from models_db import User, Metrics

from sqlalchemy.orm import Session
from models_db import User, Metrics

def latest_metrics(db: Session):
    """
    Fetch the latest metrics from the Metrics table
    """
    latest = db.query(Metrics).order_by(Metrics.timestamp.desc()).first()
    if not latest:
        return {"heart_rate": None, "motion_intensity": None, "stress_intensity": None, "timestamp": None}

    return {
        "heart_rate": latest.heart_rate,
        "motion_intensity": latest.motion_intensity,
        "stress_intensity": latest.stress_intensity,
        "timestamp": latest.timestamp,
        "user_id": latest.user_id
    }


def generate_alerts(db: Session):
    """
    Generate alerts if abnormal heart rate or stress levels are detected
    """
    alerts = []
    all_metrics = db.query(Metrics).all()

    for data in all_metrics:
        if data.heart_rate > 100:
            alerts.append(f"High heart rate detected for user_id {data.user_id}")
        if data.stress_intensity > 80:
            alerts.append(f"High stress level detected for user_id {data.user_id}")

    return alerts

