"""
safety_check.py — Centralised automation safety layer.

Provides get_allowed_count(campaign_id, action_key, campaign_limit)  which
returns how many actions the current run is actually allowed to perform,
taking into account:
  1. How many actions are already logged against this campaign.
  2. The global daily limit stored in the backend settings table.
  3. How many actions of this type have already been performed today.

action_key values expected by the backend API:
  "connection_sent" | "message_sent" | "profile_visit" | "like" | "comment"

Daily-limit settings keys (backend):
  daily_connection_limit | daily_message_limit | daily_profile_visit_limit
  daily_like_limit       | daily_comment_limit
"""

import urllib.request
import urllib.error
import json
import logging
import os
from datetime import date
from typing import Optional

BACKEND_BASE = os.getenv("BACKEND_URL", "http://localhost:8000")

# Worker API key — sent as X-API-KEY header on every backend request
_WORKER_API_KEY = os.getenv("WORKER_API_KEY", "")

# Maps action_key → settings key for the daily limit
_ACTION_TO_SETTINGS_KEY = {
    "connection_sent": "daily_connection_limit",
    "message_sent":    "daily_message_limit",
    "profile_visit":   "daily_profile_visit_limit",
    "like":            "daily_like_limit",
    "comment":         "daily_comment_limit",
}

# Sensible fallback daily limits if the backend is unreachable
_FALLBACK_DAILY_LIMITS = {
    "daily_connection_limit":    20,
    "daily_message_limit":       40,
    "daily_profile_visit_limit": 60,
    "daily_like_limit":          50,
    "daily_comment_limit":       20,
}

logger = logging.getLogger(__name__)


def _get(path: str) -> Optional[dict]:
    """GET request to the backend; returns parsed JSON or None on failure."""
    try:
        url = BACKEND_BASE + path
        req = urllib.request.Request(
            url,
            headers={
                "Accept": "application/json",
                "X-API-KEY": _WORKER_API_KEY,
            },
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode())
    except Exception as exc:
        logger.warning("safety_check: backend request failed (%s): %s", path, exc)
        return None


def _get_daily_limit(action_key: str) -> int:
    """Fetch the per-day global cap for action_key from the settings table."""
    settings_key = _ACTION_TO_SETTINGS_KEY.get(action_key)
    if not settings_key:
        return 999  # unknown action — don't block

    data = _get("/settings")
    if data and settings_key in data:
        try:
            return int(data[settings_key])
        except (ValueError, TypeError):
            pass

    return _FALLBACK_DAILY_LIMITS.get(settings_key, 999)


def _get_campaign_done(campaign_id: int, action_key: str) -> int:
    """Count how many actions of action_key are already logged for campaign_id."""
    data = _get(f"/campaigns/{campaign_id}/progress")
    if data is None:
        return 0

    # Map action_key → progress dict key
    _key_map = {
        "connection_sent": "connections",
        "message_sent":    "messages",
        "profile_visit":   "visits",
        "like":            "likes",
        "comment":         "comments",
    }
    prog_key = _key_map.get(action_key)
    if prog_key is None:
        return 0

    try:
        return int(data["progress"][prog_key]["completed"])
    except (KeyError, TypeError, ValueError):
        return 0


def _get_today_done(action_key: str) -> int:
    """Count how many actions of action_key are logged for today across all campaigns."""
    today = date.today().isoformat()
    data = _get(f"/logs/daily-count?action_type={action_key}&date={today}")
    if data and "count" in data:
        try:
            return int(data["count"])
        except (ValueError, TypeError):
            pass
    return 0


def get_allowed_count(
    campaign_id: Optional[int],
    action_key: str,
    campaign_limit: int,
) -> int:
    """
    Return how many more actions are allowed right now.

    Parameters
    ----------
    campaign_id    : ID of the active campaign (None → skip campaign-level check)
    action_key     : e.g. "connection_sent", "like", "comment"
    campaign_limit : The per-campaign total limit stored on the campaign record

    Returns
    -------
    int — how many more actions may be performed (0 means stop immediately)
    """
    # --- campaign-level remaining ---
    if campaign_id is not None:
        campaign_done = _get_campaign_done(campaign_id, action_key)
        campaign_remaining = max(0, campaign_limit - campaign_done)
    else:
        campaign_remaining = campaign_limit  # no campaign cap, use limit as-is

    # --- global daily remaining ---
    daily_limit = _get_daily_limit(action_key)
    today_done  = _get_today_done(action_key)
    daily_remaining = max(0, daily_limit - today_done)

    allowed = min(campaign_remaining, daily_remaining)

    logger.debug(
        "safety_check [%s] campaign_id=%s campaign_remaining=%d "
        "daily_limit=%d today_done=%d daily_remaining=%d → allowed=%d",
        action_key, campaign_id, campaign_remaining,
        daily_limit, today_done, daily_remaining, allowed,
    )

    if allowed <= 0:
        print(
            f"[safety_check] Action '{action_key}' blocked: "
            f"campaign_remaining={campaign_remaining}, daily_remaining={daily_remaining}"
        )

    return allowed
