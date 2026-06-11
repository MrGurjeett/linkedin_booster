from sqlalchemy import Column, Integer, String, DateTime
from datetime import datetime, timezone
from app.database import Base


class Lead(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    company = Column(String)
    linkedin_url = Column(String, nullable=True)
    campaign = Column(String, nullable=True)         # kept for backward compat
    campaign_id = Column(Integer, nullable=True, index=True)
    status = Column(String, default="pending")       # pending | contacted | replied
    last_action = Column(String, nullable=True)      # last automation action on this lead
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
