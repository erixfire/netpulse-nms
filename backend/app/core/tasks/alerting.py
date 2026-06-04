"""Celery tasks for threshold evaluation and alert generation."""
from app.core.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.models.alert import Alert, AlertSeverity, AlertStatus
from app.models.device import Device
from loguru import logger
import asyncio
from datetime import datetime, timezone


@celery_app.task(name="app.core.tasks.alerting.evaluate_all_alerts", bind=True)
def evaluate_all_alerts(self):
    asyncio.run(_evaluate_async())


async def _evaluate_async():
    from app.core.config import settings
    async with AsyncSessionLocal() as db:
        from sqlalchemy import select
        result = await db.execute(select(Device).where(Device.enabled == True, Device.is_online == True))
        devices = result.scalars().all()
        for device in devices:
            await _check_device_thresholds(device, db, settings)
        await db.commit()


async def _check_device_thresholds(device: Device, db, settings):
    """Evaluate CPU, memory, and connectivity thresholds."""
    checks = [
        ("cpu_percent", device.last_cpu, settings.CPU_WARN_THRESHOLD, settings.CPU_CRIT_THRESHOLD, "CPU"),
        ("memory_percent", device.last_memory, settings.MEM_WARN_THRESHOLD, settings.MEM_CRIT_THRESHOLD, "Memory"),
    ]
    for metric_name, value, warn, crit, label in checks:
        if value is None:
            continue
        severity = None
        if value >= crit:
            severity = AlertSeverity.CRITICAL
        elif value >= warn:
            severity = AlertSeverity.WARNING

        if severity:
            await _create_or_update_alert(
                db=db,
                device_id=device.id,
                metric_name=metric_name,
                severity=severity,
                message=f"{label} usage at {value:.1f}% on {device.hostname} ({device.ip_address})",
                value=value,
            )

    # Offline check (device marked online but no recent poll)
    if not device.is_online:
        await _create_or_update_alert(
            db=db,
            device_id=device.id,
            metric_name="host_reachability",
            severity=AlertSeverity.CRITICAL,
            message=f"Device {device.hostname} ({device.ip_address}) is UNREACHABLE",
            value=0,
        )


async def _create_or_update_alert(db, device_id, metric_name, severity, message, value):
    from sqlalchemy import select
    result = await db.execute(
        select(Alert).where(
            Alert.device_id == device_id,
            Alert.metric_name == metric_name,
            Alert.status == AlertStatus.ACTIVE,
        )
    )
    existing = result.scalar_one_or_none()
    if existing:
        existing.severity = severity
        existing.message = message
        existing.value = value
        existing.updated_at = datetime.now(timezone.utc)
    else:
        db.add(Alert(
            device_id=device_id,
            metric_name=metric_name,
            severity=severity,
            status=AlertStatus.ACTIVE,
            message=message,
            value=value,
            triggered_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        ))
    logger.warning(f"Alert [{severity.value}]: {message}")
