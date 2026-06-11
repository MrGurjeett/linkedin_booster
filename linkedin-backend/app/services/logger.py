"""
Direct database logging service for campaign automation.

ARCHITECTURE: campaign_jobs.py (worker)
    ↓
Direct function call: log_activity(campaign_id, account_id, action, target, status)
    ↓
Direct SQLAlchemy insert into activity_logs
    ↓
No HTTP, no duplicate systems, no exceptions

Usage:
    from app.services.logger import log_activity
    
    # Worker code:
    campaign = db.query(Campaign).get(campaign_id)
    account_id = campaign.linkedin_account_id
    
    # Later, in try/except:
    log_activity(campaign_id, account_id, "connection_sent", "https://...", "success")
"""

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import insert, select
from app.database import engine
from app.models import ActivityLog

logger = logging.getLogger(__name__)


def log_activity(
    campaign_id: int,
    account_id: int,
    action: str,
    target: str,
    status: str = "success",
) -> None:
    """
    Direct database logging with fail-safe error handling.
    
    CRITICAL REQUIREMENTS:
    1. account_id MUST be provided (caller validates it exists)
    2. Direct SQLAlchemy insert (no ORM session overhead)
    3. NEVER raise exception (wrapped in try/except)
    4. Returns None (fire-and-forget)
    
    Args:
        campaign_id: Campaign ID (required, already validated by caller)
        account_id: LinkedIn account ID (required, from campaign.linkedin_account_id)
        action: Action type (e.g., "connection_sent")
        target: Target URL or identifier
        status: Status (default: "success")
    """
    try:
        # Dedupe protection: avoid inserting the exact same log repeatedly
        # (common when jobs retry or multiple schedulers enqueue the same work).
        # We only dedupe within a short window to avoid suppressing legitimate
        # repeated actions over time.
        normalized_target = target[:500] if target else None
        dedupe_cutoff = datetime.now(timezone.utc) - timedelta(seconds=60)

        stmt = insert(ActivityLog).values(
            campaign_id=campaign_id,
            account_id=account_id,
            action=action,
            target=normalized_target,  # Truncate long targets
            status=status,
            created_at=datetime.now(timezone.utc),
        )
        
        with engine.connect() as conn:
            existing = conn.execute(
                select(ActivityLog.id)
                .where(
                    ActivityLog.campaign_id == campaign_id,
                    ActivityLog.account_id == account_id,
                    ActivityLog.action == action,
                    ActivityLog.target == normalized_target,
                    ActivityLog.status == status,
                    ActivityLog.created_at >= dedupe_cutoff,
                )
                .limit(1)
            ).first()
            if existing is not None:
                logger.debug(
                    "↺ Skipped duplicate log: %s (campaign=%s, account=%s)",
                    action,
                    campaign_id,
                    account_id,
                )
                return

            conn.execute(stmt)
            conn.commit()
        
        logger.debug(f"✓ Logged: {action} (campaign={campaign_id}, account={account_id})")
        
    except Exception as e:
        # CRITICAL: Log the error but NEVER raise
        # Logging failures must not interrupt campaign execution
        logger.warning(
            f"⚠️ Logging failed (but continuing): {action} for campaign={campaign_id}, error: {str(e)}",
            exc_info=False  # Don't spam with full traceback in production
        )
