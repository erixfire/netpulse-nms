"""Celery tasks for continuous device polling."""
from celery import shared_task
from sqlalchemy.orm import Session
from app.core.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.core.snmp_engine import get_system_info, get_cpu_usage, get_memory_usage, get_interfaces
from app.core.ping_engine import ping_host
from app.models.device import Device
from app.models.metric import Metric
from loguru import logger
import asyncio
from datetime import datetime, timezone


@celery_app.task(name="app.core.tasks.polling.poll_all_devices", bind=True, max_retries=2)
def poll_all_devices(self):
    """Poll all enabled devices and store metrics."""
    logger.info("Starting scheduled poll of all devices.")
    asyncio.run(_poll_all_async())


async def _poll_all_async():
    async with AsyncSessionLocal() as db:
        from sqlalchemy import select
        result = await db.execute(select(Device).where(Device.enabled == True))
        devices = result.scalars().all()
        tasks = [poll_device(device, db) for device in devices]
        await asyncio.gather(*tasks, return_exceptions=True)
        await db.commit()


async def poll_device(device: Device, db):
    """Poll a single device for all metrics."""
    host = device.ip_address
    device_cfg = {
        "snmp_community": device.snmp_community,
        "snmp_version": device.snmp_version,
        "snmp_v3_user": device.snmp_v3_user,
        "snmp_v3_auth_key": device.snmp_v3_auth_key,
        "snmp_v3_priv_key": device.snmp_v3_priv_key,
    }
    timestamp = datetime.now(timezone.utc)
    metrics_to_insert = []

    # Ping check
    ping_result = await ping_host(host)
    is_alive = ping_result["alive"]
    device.is_online = is_alive
    device.last_seen = timestamp if is_alive else device.last_seen

    metrics_to_insert.append(Metric(
        device_id=device.id,
        metric_name="ping_latency_ms",
        value=ping_result["latency_ms"] or 0,
        timestamp=timestamp,
    ))
    metrics_to_insert.append(Metric(
        device_id=device.id,
        metric_name="packet_loss_pct",
        value=ping_result["packet_loss_pct"],
        timestamp=timestamp,
    ))

    if is_alive and device.snmp_enabled:
        # CPU
        cpu = await get_cpu_usage(host, device_cfg)
        if cpu is not None:
            metrics_to_insert.append(Metric(
                device_id=device.id,
                metric_name="cpu_percent",
                value=cpu,
                timestamp=timestamp,
            ))
            device.last_cpu = cpu

        # Memory
        mem = await get_memory_usage(host, device_cfg)
        if mem:
            metrics_to_insert.append(Metric(
                device_id=device.id,
                metric_name="memory_percent",
                value=mem["percent"],
                timestamp=timestamp,
            ))
            device.last_memory = mem["percent"]

        # Interfaces
        ifaces = await get_interfaces(host, device_cfg)
        for iface in ifaces:
            metrics_to_insert.append(Metric(
                device_id=device.id,
                metric_name=f"iface_{iface['index']}_in_octets",
                value=iface["in_octets"],
                timestamp=timestamp,
                tags={"interface": iface["name"], "status": iface["status"]},
            ))
            metrics_to_insert.append(Metric(
                device_id=device.id,
                metric_name=f"iface_{iface['index']}_out_octets",
                value=iface["out_octets"],
                timestamp=timestamp,
                tags={"interface": iface["name"]},
            ))

    db.add_all(metrics_to_insert)
    logger.debug(f"Polled {host}: alive={is_alive}, metrics={len(metrics_to_insert)}")
