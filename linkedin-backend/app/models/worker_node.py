from sqlalchemy import Column, Integer, String, DateTime
from datetime import datetime, timezone
from app.database import Base


class WorkerNode(Base):
    __tablename__ = "worker_nodes"

    id = Column(Integer, primary_key=True, index=True)
    hostname = Column(String, nullable=False, unique=True, index=True)
    status = Column(String, default="online")  # online | offline | idle | busy
    running_jobs = Column(Integer, default=0)
    last_heartbeat = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
