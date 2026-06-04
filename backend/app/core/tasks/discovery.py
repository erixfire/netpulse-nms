"""Celery tasks for network discovery."""
from app.core.celery_app import celery_app
from app.core.ping_engine import ping_range
from app.core.snmp_engine import get_system_info
from app.core.database import AsyncSessionLocal
from app.models.device import Device, DeviceType
from loguru import logger
import asyncio
from datetime import datetime, timezone


@celery_app.task(name="app.core.tasks.discovery.run_scheduled_discovery", bind=True)
def run_scheduled_discovery(self):
    """Run discovery on all configured subnets."""
    from app.core.config import settings
    # Default subnets - override via env DISCOVERY_SUBNETS
    import os
    subnets = os.getenv("DISCOVERY_SUBNETS", "192.168.1.0/24").split(",")
    asyncio.run(_discover_subnets(subnets))


@celery_app.task(name="app.core.tasks.discovery.run_subnet_discovery", bind=True)
def run_subnet_discovery(self, cidr: str):
    """Run ad-hoc discovery on a specific subnet."""
    logger.info(f"Ad-hoc discovery on {cidr}")
    asyncio.run(_discover_subnets([cidr]))


async def _discover_subnets(subnets: list):
    for cidr in subnets:
        cidr = cidr.strip()
        logger.info(f"Discovering hosts in {cidr}")
        alive_hosts = await ping_range(cidr)
        await _process_discovered_hosts(alive_hosts, cidr)


async def _process_discovered_hosts(hosts: list, source_subnet: str):
    async with AsyncSessionLocal() as db:
        from sqlalchemy import select
        for host_info in hosts:
            ip = host_info["host"]
            result = await db.execute(select(Device).where(Device.ip_address == ip))
            existing = result.scalar_one_or_none()
            if existing:
                existing.is_online = True
                existing.last_seen = datetime.now(timezone.utc)
                continue

            # Try SNMP for system info
            sys_info = await get_system_info(ip)
            descr = sys_info.get("description", "").lower()

            # Heuristic device type detection
            dtype = DeviceType.UNKNOWN
            if any(k in descr for k in ["cisco", "juniper", "router"]):
                dtype = DeviceType.ROUTER
            elif any(k in descr for k in ["switch", "catalyst"]):
                dtype = DeviceType.SWITCH
            elif any(k in descr for k in ["linux", "ubuntu", "debian", "centos", "windows"]):
                dtype = DeviceType.SERVER
            elif any(k in descr for k in ["access point", "ap", "wireless"]):
                dtype = DeviceType.ACCESS_POINT

            new_device = Device(
                ip_address=ip,
                hostname=sys_info.get("hostname", ip),
                description=sys_info.get("description", ""),
                location=sys_info.get("location", ""),
                device_type=dtype,
                source_subnet=source_subnet,
                is_online=True,
                discovered_at=datetime.now(timezone.utc),
                last_seen=datetime.now(timezone.utc),
                snmp_enabled=bool(sys_info.get("hostname")),
            )
            db.add(new_device)
            logger.info(f"Discovered new device: {ip} ({dtype.value})")

        await db.commit()
