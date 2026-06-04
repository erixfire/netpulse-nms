from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel
from app.core.tasks.discovery import run_subnet_discovery
import ipaddress

router = APIRouter()


class DiscoveryRequest(BaseModel):
    cidr: str


@router.post("/scan")
async def trigger_discovery(req: DiscoveryRequest, background_tasks: BackgroundTasks):
    try:
        ipaddress.ip_network(req.cidr, strict=False)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid CIDR: {req.cidr}")
    background_tasks.add_task(run_subnet_discovery.delay, req.cidr)
    return {"status": "queued", "cidr": req.cidr, "message": f"Discovery queued for {req.cidr}"}
