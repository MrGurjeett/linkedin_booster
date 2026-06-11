from sqlalchemy import Column, Integer, DateTime
from datetime import datetime, timezone
from app.database import Base


class AutomationLimits(Base):
    """
    Single-row table that stores the global daily limits for all LinkedIn actions.
    Row id=1 is always the canonical row; the service upserts only that row.
    """
    __tablename__ = "automation_limits"

    id = Column(Integer, primary_key=True, index=True)
    profile_visit_limit = Column(Integer, default=80, nullable=False)
    like_limit          = Column(Integer, default=30, nullable=False)
    comment_limit       = Column(Integer, default=10, nullable=False)
    connection_limit    = Column(Integer, default=15, nullable=False)
    message_limit       = Column(Integer, default=20, nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))
