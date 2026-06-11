"""LinkedIn rolling-window action safety guard.

Usage:
    from app.services.linkedin_safety import check_daily_limits

    # Raises HTTPException(429) if the account is at its runtime cap.
    check_daily_limits(account_id=42, action_type="connection", db=db)

Supported action_type values:
    "connection" | "message" | "profile_visit" | "like" | "comment"
"""

import logging
import random
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.models.automation_limits import AutomationLimits

logger = logging.getLogger(__name__)

# Map action_type → AutomationLimits column name
_ACTION_LIMIT_COLUMN: dict[str, str] = {
    "connection":    "connection_limit",
    "message":       "message_limit",
    "profile_visit": "profile_visit_limit",
    "like":          "like_limit",
    "comment":       "comment_limit",
}

# Map action_type → action_logs.action string
_ACTION_LOG_VALUE: dict[str, str] = {
    "connection":    "connection_sent",
    "message":       "message_sent",
    "profile_visit": "profile_visited",
    "like":          "post_liked",
    "comment":       "post_commented",
}

# Hard defaults used when the automation_limits row doesn't exist yet
_DEFAULTS: dict[str, int] = {
    "connection_limit":    15,
    "message_limit":       20,
    "profile_visit_limit": 80,
    "like_limit":          30,
    "comment_limit":       10,
}


def _ensure_limits_row(db: Session) -> AutomationLimits:
    """Return the canonical limits row (id=1), creating it with defaults if absent."""
    row = db.query(AutomationLimits).filter(AutomationLimits.id == 1).first()
    if row is None:
        row = AutomationLimits(id=1, **_DEFAULTS)
        db.add(row)
        db.commit()
        db.refresh(row)
        logger.info("automation_limits row id=1 created with defaults")
    return row


def get_randomized_limit(limit_value: int) -> int:
    """
    Randomize the configured limit to reduce deterministic behavior.

    Runtime limit is sampled from 75%-100% of configured limit.
    """
    safe_limit = max(1, int(limit_value))
    min_limit = max(1, int(safe_limit * 0.75))
    return random.randint(min_limit, safe_limit)


def get_usage_24h(db: Session, account_id: int | None = None) -> dict[str, int]:
    """Return successful action usage in the last rolling 24 hours."""
    window_start = datetime.utcnow() - timedelta(hours=24)

    base_sql = """
        SELECT COUNT(al.id)
        FROM action_logs al
        JOIN campaigns c ON al.campaign_id = c.id
        WHERE al.action = :action
          AND al.created_at >= :window_start
          AND al.status = 'success'
    """
    params_base = {"window_start": window_start}
    if account_id is not None:
        base_sql += "\n          AND c.linkedin_account_id = :account_id"
        params_base["account_id"] = account_id

    def _count(action_log_name: str) -> int:
        params = dict(params_base)
        params["action"] = action_log_name
        return db.execute(text(base_sql), params).scalar() or 0

    return {
        "profile_visits_24h": _count("profile_visited"),
        "likes_24h": _count("post_liked"),
        "comments_24h": _count("post_commented"),
        "connections_24h": _count("connection_sent"),
        "messages_24h": _count("message_sent"),
    }


def check_daily_limits(account_id: int, action_type: str, db: Session) -> None:
    """
    Check whether *account_id* has reached its daily cap for *action_type*.

    Raises HTTPException(429) when the cap is reached.
    No-ops silently for unknown action_type values.
    """
    limit_col = _ACTION_LIMIT_COLUMN.get(action_type)
    log_val   = _ACTION_LOG_VALUE.get(action_type)
    if not limit_col or not log_val:
        logger.warning("check_daily_limits: unknown action_type=%r — skipped", action_type)
        return

    # --- Load configured limit then randomize runtime limit ---
    limits_row = _ensure_limits_row(db)
    configured_limit: int = getattr(limits_row, limit_col, _DEFAULTS[limit_col])
    runtime_limit: int = get_randomized_limit(configured_limit)

    # --- Count last 24h actions for this account across all campaigns ---
    window_start = datetime.utcnow() - timedelta(hours=24)
    sql = text(
        """
        SELECT COUNT(al.id)
        FROM action_logs al
        JOIN campaigns c ON al.campaign_id = c.id
        WHERE c.linkedin_account_id = :account_id
          AND al.action = :action
          AND al.created_at >= :window_start
          AND al.status = 'success'
        """
    )
    result = db.execute(
        sql,
        {"account_id": account_id, "action": log_val, "window_start": window_start},
    )
    current_usage: int = result.scalar() or 0

    logger.debug(
        "Safety check: account_id=%s action_type=%s current_usage=%d configured_limit=%d runtime_limit=%d",
        account_id,
        action_type,
        current_usage,
        configured_limit,
        runtime_limit,
    )

    if current_usage >= runtime_limit:
        logger.warning(
            "LinkedIn safety limit reached: account_id=%s action_type=%s current_usage=%d runtime_limit=%d",
            account_id,
            action_type,
            current_usage,
            runtime_limit,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="LinkedIn daily safety limit reached",
        )
