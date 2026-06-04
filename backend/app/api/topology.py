from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional, List
from app.core.database import get_db
from app.models.device import Device
import uuid

router = APIRouter()


class TopologyNode(BaseModel):
    id: str
    hostname: str
    ip_address: str
    device_type: str
    is_online: bool
    x: Optional[float] = None
    y: Optional[float] = None


class TopologyEdge(BaseModel):
    source: str
    target: str
    label: Optional[str] = None


class TopologyGraph(BaseModel):
    nodes: List[TopologyNode]
    edges: List[TopologyEdge]


class PositionUpdate(BaseModel):
    device_id: uuid.UUID
    x: float
    y: float
    parent_device_id: Optional[uuid.UUID] = None


@router.get("/graph", response_model=TopologyGraph)
async def get_topology(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Device).where(Device.enabled == True))
    devices = result.scalars().all()
    nodes = []
    edges = []
    for d in devices:
        nodes.append(TopologyNode(
            id=str(d.id),
            hostname=d.hostname,
            ip_address=d.ip_address,
            device_type=d.device_type.value,
            is_online=d.is_online,
            x=d.topology_x,
            y=d.topology_y,
        ))
        if d.parent_device_id:
            edges.append(TopologyEdge(
                source=str(d.parent_device_id),
                target=str(d.id),
            ))
    return TopologyGraph(nodes=nodes, edges=edges)


@router.post("/positions")
async def update_positions(updates: List[PositionUpdate], db: AsyncSession = Depends(get_db)):
    for update in updates:
        result = await db.execute(select(Device).where(Device.id == update.device_id))
        device = result.scalar_one_or_none()
        if device:
            device.topology_x = update.x
            device.topology_y = update.y
            if update.parent_device_id:
                device.parent_device_id = update.parent_device_id
    await db.commit()
    return {"status": "ok", "updated": len(updates)}
