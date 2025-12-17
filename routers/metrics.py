from fastapi import FastAPI, APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from sqlalchemy import func, create_engine, insert, select, text
from database import get_db, Base, engine
from models_db import User, Metrics
from utils.auth_utils import get_current_user
from typing import List
from datetime import datetime, timedelta
from fastapi.security import OAuth2PasswordBearer
from fastapi.middleware.cors import CORSMiddleware
app = APIRouter()



router = APIRouter(prefix="/metrics", tags=["Metrics"])
@router.get("/latest")
def get_latest_metrics(current_user: dict = Depends(get_current_user)):
    user_id = current_user.id  
    table_name = f"metrics_user{user_id}"

    if not engine.dialect.has_table(engine.connect(), table_name):
        raise HTTPException(status_code=404, detail="No metrics found for this user")

    try:
        with engine.connect() as conn:
            query = text(f"SELECT * FROM {table_name} ORDER BY id DESC LIMIT 3")
            results = conn.execute(query).fetchall()

        if not results:
            raise HTTPException(status_code=404, detail="No data available")

        return [dict(row._mapping) for row in results]

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/summary")
def get_heart_rate_summary(
    current_user: dict = Depends(get_current_user),
    period: str = Query("daily", description="Period to group summary by", enum=["daily", "weekly", "monthly"]),
    days: int = Query(None, description="Number of past days to include in summary")
):
    user_id = current_user.id
    table_name = f"metrics_user{user_id}"

    if not engine.dialect.has_table(engine.connect(), table_name):
        raise HTTPException(status_code=404, detail="No metrics found for this user")

    if period == "daily":
        group_by = "DATE(timestamp)"
    elif period == "weekly":
        group_by = "STRFTIME('%Y-%W', timestamp)" 
    elif period == "monthly":
        group_by = "STRFTIME('%Y-%m', timestamp)" 
    else:
        raise HTTPException(status_code=400, detail="Invalid period. Choose daily, weekly, or monthly.")

    where_clauses = []
    params = {}
    if days is not None:
        if days <= 0:
            raise HTTPException(status_code=400, detail="Days must be a positive integer")
        start_date = datetime.utcnow() - timedelta(days=days)
        where_clauses.append("timestamp >= :start_date")
        params["start_date"] = start_date

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    try:
        with engine.connect() as conn:
            query = text(f"""
                SELECT 
                    {group_by} AS period,
                    COUNT(heart_rate) AS count,
                    AVG(heart_rate) AS average,
                    MIN(heart_rate) AS min,
                    MAX(heart_rate) AS max,
                    STDDEV(heart_rate) AS std_dev
                FROM {table_name}
                {where_sql}
                GROUP BY {group_by}
                ORDER BY period DESC
            """)
            results = conn.execute(query, params).fetchall()

        if not results:
            raise HTTPException(status_code=404, detail="No heart rate data available for this period")

        summary_list = []
        for row in results:
            summary_list.append({
                "period": row.period,
                "count": row.count,
                "average": round(row.average, 2) if row.average else None,
                "min": row.min,
                "max": row.max,
                "std_dev": round(row.std_dev, 2) if row.std_dev else None
            })

        return summary_list

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

