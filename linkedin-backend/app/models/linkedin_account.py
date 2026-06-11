from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from datetime import datetime, timezone
from app.database import Base


class LinkedInAccount(Base):
    __tablename__ = "linkedin_accounts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    email = Column(String, nullable=False)
    # Keep both names for backward compatibility with existing API consumers.
    linkedin_email = Column(String, nullable=True)
    session_path = Column(String, nullable=True)
    proxy = Column(String, nullable=True)
    proxy_id = Column(Integer, ForeignKey("proxies.id"), nullable=True, index=True)
    status = Column(String, default="connected")  # connected | expired | verification_required | error
    safety_score = Column(Integer, default=100)  # 0-100, tracked for risk management
    connected_at = Column(DateTime, nullable=True)  # When account first connected (for warmup tracking)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
