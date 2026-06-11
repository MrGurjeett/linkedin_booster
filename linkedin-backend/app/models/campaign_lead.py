from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey
from datetime import datetime, timezone
from app.database import Base


class CampaignLead(Base):
    __tablename__ = "campaign_leads"

    id = Column(Integer, primary_key=True, index=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id"), nullable=False, index=True)
    profile_url = Column(String, nullable=False, index=True)
    status = Column(String, default="pending")  # pending | visited | liked | commented | failed
    visited = Column(Boolean, default=False)
    liked = Column(Boolean, default=False)
    commented = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
