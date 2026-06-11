"""Warmup policy for newly connected LinkedIn accounts."""

import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


"""Warmup policy for newly connected LinkedIn accounts."""

import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


def get_warmup_limits(account_obj_or_date) -> dict[str, int] | None:
    """
    Return warmup limits for accounts younger than 8 days since connection.
    
    Warmup schedule:
    Day 1-2: connections=10
    Day 3-4: connections=20
    Day 5-7: connections=40
    Day 8+: connections=80 (no warmup, normal limits apply)
    
    Args:
        account_obj_or_date: Either LinkedInAccount object or datetime
    
    Returns None when warmup is not needed (account >= 8 days).
    """
    if not account_obj_or_date:
        return None

    # Support both LinkedInAccount object and raw datetime for backward compatibility
    if hasattr(account_obj_or_date, 'connected_at'):
        # LinkedInAccount object
        ref_date = account_obj_or_date.connected_at
    else:
        # Raw datetime (created_at)
        ref_date = account_obj_or_date

    if not ref_date:
        return None

    now = datetime.now(timezone.utc)
    if ref_date.tzinfo is None:
        ref_date = ref_date.replace(tzinfo=timezone.utc)

    age_days = max(0, (now - ref_date).days)

    # REQUIREMENT: Updated warmup schedule (matches Day 1-2: 10, 3-4: 20, 5-7: 40, 8+: 80)
    if age_days >= 8:
        # Out of warmup
        return None
    elif age_days >= 5:
        # Day 5-7
        limits = {
            "profile_visit": 60,
            "like": 50,
            "comment": 20,
            "connection": 40,
            "message": 30,
        }
    elif age_days >= 3:
        # Day 3-4
        limits = {
            "profile_visit": 40,
            "like": 30,
            "comment": 10,
            "connection": 20,
            "message": 15,
        }
    else:
        # Day 1-2
        limits = {
            "profile_visit": 20,
            "like": 15,
            "comment": 5,
            "connection": 10,
            "message": 8,
        }

    logger.info(
        "[ACCOUNT_WARMUP] Warmup limits applied: age_days=%s, connections=%s",
        age_days, limits["connection"]
    )
    return limits


def apply_warmup_caps(base_limits: dict[str, int | None], warmup_limits: dict[str, int] | None) -> dict[str, int | None]:
    """Cap normal limits by warmup limits while preserving explicit disabled limits (0)."""
    if not warmup_limits:
        return dict(base_limits)

    result: dict[str, int | None] = {}
    for action, value in base_limits.items():
        if value == 0:
            result[action] = 0
            continue
        warmup_cap = warmup_limits.get(action)
        if warmup_cap is None:
            result[action] = value
            continue
        if value is None:
            result[action] = warmup_cap
        else:
            result[action] = min(value, warmup_cap)
    return result
