from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from datetime import datetime, timezone
from app.database import Base


class Campaign(Base):
    __tablename__ = "campaigns"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    linkedin_account_id = Column(Integer, ForeignKey("linkedin_accounts.id"), nullable=True, index=True)
    name = Column(String, unique=True, index=True)
    type = Column(String, default="lead")            # "lead" | "warmup" | "standard"
    message = Column(String)                         # kept for backward compat
    message_template = Column(String, nullable=True)
    connection_limit = Column(Integer, default=50)
    message_limit = Column(Integer, default=50)
    profile_visit_limit = Column(Integer, default=20)
    like_limit = Column(Integer, default=15)
    comment_limit = Column(Integer, default=5)
    delay_seconds = Column(Integer, default=10)
    status = Column(String, default="idle")
    task_id = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
