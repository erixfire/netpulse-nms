from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from loguru import logger

from app.core.database import engine, Base
from app.api import devices, metrics, alerts, discovery, topology
from app.core.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("NetPulse NMS starting up...")
    # Create DB tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables initialized.")
    yield
    logger.info("NetPulse NMS shutting down.")


app = FastAPI(
    title="NetPulse NMS",
    description="Lightweight open-source Network Management System",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Route registration
app.include_router(devices.router, prefix="/api/v1/devices", tags=["Devices"])
app.include_router(metrics.router, prefix="/api/v1/metrics", tags=["Metrics"])
app.include_router(alerts.router, prefix="/api/v1/alerts", tags=["Alerts"])
app.include_router(discovery.router, prefix="/api/v1/discovery", tags=["Discovery"])
app.include_router(topology.router, prefix="/api/v1/topology", tags=["Topology"])


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "NetPulse NMS"}
