from sqlalchemy import Column, String, Boolean, Float, DateTime, Enum as SAEnum, Text, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base
from datetime import datetime, timezone
import uuid
import enum


class DeviceType(str, enum.Enum):
    ROUTER = "router"
    SWITCH = "switch"
    SERVER = "server"
    ACCESS_POINT = "access_point"
    FIREWALL = "firewall"
    PRINTER = "printer"
    UNKNOWN = "unknown"


class Device(Base):
    __tablename__ = "devices"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    hostname = Column(String(255), nullable=False, index=True)
    ip_address = Column(String(45), unique=True, nullable=False, index=True)
    mac_address = Column(String(17), nullable=True)
    description = Column(Text, nullable=True)
    location = Column(String(255), nullable=True)
    device_type = Column(SAEnum(DeviceType), default=DeviceType.UNKNOWN, nullable=False)
    source_subnet = Column(String(45), nullable=True)

    # Status
    is_online = Column(Boolean, default=False)
    enabled = Column(Boolean, default=True)
    discovered_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_seen = Column(DateTime(timezone=True), nullable=True)

    # SNMP config
    snmp_enabled = Column(Boolean, default=False)
    snmp_community = Column(String(128), default="public")
    snmp_version = Column(String(4), default="2c")
    snmp_v3_user = Column(String(128), nullable=True)
    snmp_v3_auth_key = Column(String(256), nullable=True)
    snmp_v3_priv_key = Column(String(256), nullable=True)

    # Last known metrics (cached for quick dashboard reads)
    last_cpu = Column(Float, nullable=True)
    last_memory = Column(Float, nullable=True)
    last_disk = Column(Float, nullable=True)
    last_latency = Column(Float, nullable=True)

    # Topology
    parent_device_id = Column(UUID(as_uuid=True), nullable=True)
    topology_x = Column(Float, nullable=True)  # Canvas X pos
    topology_y = Column(Float, nullable=True)  # Canvas Y pos
    extra_data = Column(JSON, nullable=True)

    # Relationships
    metrics = relationship("Metric", back_populates="device", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="device", cascade="all, delete-orphan")
