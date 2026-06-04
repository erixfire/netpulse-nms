from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Optional
from pydantic import BaseModel
from app.core.database import get_db
from app.models.alert import Alert, AlertSeverity, AlertStatus
from datetime import datetime, timezone
import uuid

router = APIRouter()


class AlertResponse(BaseModel):
    id: uuid.UUID
    device_id: uuid.UUID
    metric_name: str
    severity: AlertSeverity
    status: AlertStatus
    message: str
    value: Optional[float]
    triggered_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


@router.get("/", response_model=List[AlertResponse])
async def list_alerts(
    severity: Optional[AlertSeverity] = None,
    status: Optional[AlertStatus] = AlertStatus.ACTIVE,
    db: AsyncSession = Depends(get_db)
):
    query = select(Alert)
    if severity:
        query = query.where(Alert.severity == severity)
    if status:
        query = query.where(Alert.status == status)
    result = await db.execute(query.order_by(Alert.triggered_at.desc()).limit(500))
    return result.scalars().all()


@router.post("/{alert_id}/acknowledge")
async def acknowledge_alert(
    alert_id: uuid.UUID,
    acknowledged_by: str = "admin",
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.status = AlertStatus.ACKNOWLEDGED
    alert.acknowledged_at = datetime.now(timezone.utc)
    alert.acknowledged_by = acknowledged_by
    await db.commit()
    return {"status": "acknowledged"}


@router.post("/{alert_id}/resolve")
async def resolve_alert(alert_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.status = AlertStatus.RESOLVED
    alert.resolved_at = datetime.now(timezone.utc)
    await db.commit()
    return {"status": "resolved"}


@router.get("/summary")
async def alert_summary(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Alert.severity, Alert.status, func.count().label("count"))
        .group_by(Alert.severity, Alert.status)
    )
    rows = result.fetchall()
    return [{"severity": r[0], "status": r[1], "count": r[2]} for r in rows]
