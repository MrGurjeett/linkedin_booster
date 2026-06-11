"""Proxy health tracking for rotation engine."""

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from datetime import datetime, timezone
from app.database import Base


class ProxyHealth(Base):
    """
    Track health metrics for each proxy.
    
    Used by proxy rotation engine to detect unhealthy proxies
    and rotate to healthier alternatives.
    """
    __tablename__ = "proxy_health"

    id = Column(Integer, primary_key=True, index=True)
    proxy_id = Column(Integer, ForeignKey("proxies.id"), nullable=False, index=True)
    
    # Failure tracking
    fail_count = Column(Integer, default=0)  # Total failures with this proxy
    last_failure = Column(DateTime, nullable=True)  # When last failure occurred
    consecutive_failures = Column(Integer, default=0)  # Current failure streak
    
    # Success tracking
    success_count = Column(Integer, default=0)  # Total successes with this proxy
    last_used = Column(DateTime, nullable=True)  # When last used (success or failure)
    
    # Health status
    health_status = Column(String, default="healthy")  # healthy | degraded | unhealthy
    
    # Metadata
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
