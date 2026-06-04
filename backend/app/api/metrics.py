from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from typing import List, Optional
from pydantic import BaseModel
from app.core.database import get_db
from app.models.metric import Metric
from datetime import datetime, timezone, timedelta
import uuid

router = APIRouter()


class MetricPoint(BaseModel):
    timestamp: datetime
    value: float
    tags: Optional[dict] = None


@router.get("/{device_id}/{metric_name}", response_model=List[MetricPoint])
async def get_device_metrics(
    device_id: uuid.UUID,
    metric_name: str,
    hours: int = Query(default=6, ge=1, le=168),
    db: AsyncSession = Depends(get_db)
):
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    result = await db.execute(
        select(Metric)
        .where(
            Metric.device_id == device_id,
            Metric.metric_name == metric_name,
            Metric.timestamp >= since,
        )
        .order_by(Metric.timestamp.asc())
        .limit(2000)
    )
    return result.scalars().all()


@router.get("/{device_id}/latest/all")
async def get_latest_metrics(device_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Get most recent value for each metric for a device."""
    result = await db.execute(
        text("""
        SELECT DISTINCT ON (metric_name)
            metric_name, value, timestamp, tags
        FROM metrics
        WHERE device_id = :device_id
        ORDER BY metric_name, timestamp DESC
        """),
        {"device_id": str(device_id)}
    )
    rows = result.fetchall()
    return [{"metric_name": r[0], "value": r[1], "timestamp": r[2], "tags": r[3]} for r in rows]
