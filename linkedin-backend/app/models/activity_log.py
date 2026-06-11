from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from datetime import datetime, timezone
from app.database import Base


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id = Column(Integer, primary_key=True, index=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id"), nullable=False, index=True)
    account_id = Column(Integer, ForeignKey("linkedin_accounts.id"), nullable=True, index=True)
    action = Column(String, nullable=False)
    target = Column(String, nullable=True)
    status = Column(String, default="success")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
