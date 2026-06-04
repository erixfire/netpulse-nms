from sqlalchemy import Column, String, Float, DateTime, ForeignKey, JSON, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base
from datetime import datetime, timezone
import uuid


class Metric(Base):
    """Time-series metrics table - hypertable in TimescaleDB."""
    __tablename__ = "metrics"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    device_id = Column(UUID(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    metric_name = Column(String(128), nullable=False, index=True)
    value = Column(Float, nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    tags = Column(JSON, nullable=True)  # e.g. {"interface": "eth0"}

    device = relationship("Device", back_populates="metrics")

    __table_args__ = (
        Index("idx_metrics_device_metric_time", "device_id", "metric_name", "timestamp"),
    )
