from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Optional
from pydantic import BaseModel, IPvAnyAddress
from app.core.database import get_db
from app.models.device import Device, DeviceType
from datetime import datetime
import uuid

router = APIRouter()


class DeviceCreate(BaseModel):
    hostname: str
    ip_address: str
    device_type: DeviceType = DeviceType.UNKNOWN
    location: Optional[str] = None
    description: Optional[str] = None
    snmp_enabled: bool = False
    snmp_community: str = "public"
    snmp_version: str = "2c"
    snmp_v3_user: Optional[str] = None
    snmp_v3_auth_key: Optional[str] = None
    snmp_v3_priv_key: Optional[str] = None


class DeviceUpdate(BaseModel):
    hostname: Optional[str] = None
    device_type: Optional[DeviceType] = None
    location: Optional[str] = None
    description: Optional[str] = None
    snmp_enabled: Optional[bool] = None
    snmp_community: Optional[str] = None
    topology_x: Optional[float] = None
    topology_y: Optional[float] = None
    enabled: Optional[bool] = None


class DeviceResponse(BaseModel):
    id: uuid.UUID
    hostname: str
    ip_address: str
    device_type: DeviceType
    location: Optional[str]
    description: Optional[str]
    is_online: bool
    enabled: bool
    snmp_enabled: bool
    last_cpu: Optional[float]
    last_memory: Optional[float]
    last_latency: Optional[float]
    last_seen: Optional[datetime]
    discovered_at: datetime
    topology_x: Optional[float]
    topology_y: Optional[float]

    class Config:
        from_attributes = True


@router.get("/", response_model=List[DeviceResponse])
async def list_devices(
    device_type: Optional[DeviceType] = None,
    is_online: Optional[bool] = None,
    db: AsyncSession = Depends(get_db)
):
    query = select(Device)
    if device_type:
        query = query.where(Device.device_type == device_type)
    if is_online is not None:
        query = query.where(Device.is_online == is_online)
    result = await db.execute(query.order_by(Device.hostname))
    return result.scalars().all()


@router.post("/", response_model=DeviceResponse, status_code=status.HTTP_201_CREATED)
async def create_device(data: DeviceCreate, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(Device).where(Device.ip_address == data.ip_address))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Device with this IP already exists.")
    device = Device(**data.model_dump())
    db.add(device)
    await db.commit()
    await db.refresh(device)
    return device


@router.get("/summary")
async def get_summary(db: AsyncSession = Depends(get_db)):
    total = await db.execute(select(func.count()).select_from(Device))
    online = await db.execute(select(func.count()).select_from(Device).where(Device.is_online == True))
    offline = await db.execute(select(func.count()).select_from(Device).where(Device.is_online == False))
    return {
        "total": total.scalar(),
        "online": online.scalar(),
        "offline": offline.scalar(),
    }


@router.get("/{device_id}", response_model=DeviceResponse)
async def get_device(device_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Device).where(Device.id == device_id))
    device = result.scalar_one_or_none()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found.")
    return device


@router.patch("/{device_id}", response_model=DeviceResponse)
async def update_device(device_id: uuid.UUID, data: DeviceUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Device).where(Device.id == device_id))
    device = result.scalar_one_or_none()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found.")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(device, field, value)
    await db.commit()
    await db.refresh(device)
    return device


@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_device(device_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Device).where(Device.id == device_id))
    device = result.scalar_one_or_none()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found.")
    await db.delete(device)
    await db.commit()
