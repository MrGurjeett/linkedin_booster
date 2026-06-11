from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from datetime import datetime, timezone
from app.database import Base


class LimitRequest(Base):
    """
    Future: stores user requests to increase their personal action limits.
    Not wired to UI yet — table created for forward-compatibility.
    Status values: pending | approved | rejected
    """
    __tablename__ = "limit_requests"

    id                  = Column(Integer, primary_key=True, index=True)
    user_id             = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    profile_visit_limit = Column(Integer, nullable=True)
    like_limit          = Column(Integer, nullable=True)
    comment_limit       = Column(Integer, nullable=True)
    connection_limit    = Column(Integer, nullable=True)
    message_limit       = Column(Integer, nullable=True)
    status              = Column(String, default="pending", nullable=False)  # pending | approved | rejected
    admin_response      = Column(String, nullable=True)
    created_at          = Column(DateTime, default=lambda: datetime.now(timezone.utc))
