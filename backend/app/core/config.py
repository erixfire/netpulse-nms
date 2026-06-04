from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # App
    APP_NAME: str = "NetPulse NMS"
    DEBUG: bool = False
    SECRET_KEY: str = "changeme-super-secret-key-for-jwt"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://netpulse:netpulse@db:5432/netpulse"
    DATABASE_URL_SYNC: str = "postgresql://netpulse:netpulse@db:5432/netpulse"

    # Redis / Celery
    REDIS_URL: str = "redis://redis:6379/0"
    CELERY_BROKER_URL: str = "redis://redis:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://redis:6379/0"

    # CORS
    ALLOWED_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:80", "http://localhost"]

    # SNMP Defaults
    SNMP_COMMUNITY: str = "public"
    SNMP_VERSION: str = "2c"
    SNMP_TIMEOUT: int = 2
    SNMP_RETRIES: int = 1
    SNMP_PORT: int = 161

    # Polling intervals (seconds)
    POLL_INTERVAL: int = 60
    DISCOVERY_TIMEOUT: int = 1  # Ping timeout per host

    # Alert defaults
    CPU_WARN_THRESHOLD: float = 80.0
    CPU_CRIT_THRESHOLD: float = 90.0
    MEM_WARN_THRESHOLD: float = 80.0
    MEM_CRIT_THRESHOLD: float = 90.0
    DISK_WARN_THRESHOLD: float = 80.0
    DISK_CRIT_THRESHOLD: float = 90.0

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
