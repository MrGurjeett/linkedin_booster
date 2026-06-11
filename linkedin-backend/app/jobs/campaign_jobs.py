"""
RQ job functions for campaign execution.

Enqueued by FastAPI endpoints, processed by the RQ worker container.
Each function runs inside the worker process — not the API process.
"""

import json
import os
import requests
import subprocess
import sys
import time
import logging
from datetime import date, datetime, timedelta, timezone

from app.utils.randomization import human_delay_seconds

logger = logging.getLogger(__name__)

# ── REQUIREMENT 7: Automation rate limiting ────────────────────────────────────
# Maximum actions per LinkedIn account per 24-hour period
MAX_CONNECTIONS_PER_DAY = 80
MAX_MESSAGES_PER_DAY = 40
MAX_PROFILE_VISITS_PER_DAY = 120
MAX_LIKES_PER_DAY = 100
MAX_COMMENTS_PER_DAY = 50

# ── Automation directory & Python path ─────────────────────────────────────────
_FRAMEWORK_DIR = os.environ.get(
    "AUTOMATION_DIR",
    os.path.normpath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "automation")
    ),
)
_framework_python_candidate = os.path.join(_FRAMEWORK_DIR, ".venv", "bin", "python")
FRAMEWORK_PYTHON = (
    _framework_python_candidate
    if os.path.isfile(_framework_python_candidate)
    else sys.executable  # Docker: single env, no .venv
)
BROWSER_GATEWAY_URL = os.environ.get("BROWSER_GATEWAY_URL", "http://browser_gateway:7000")
WORKER_API_KEY = os.environ.get("WORKER_API_KEY", "")


# ── Logging helpers ───────────────────────────────────────────────────────────

def safe_log(campaign, action, target, status):
    try:
        account_id = campaign.linkedin_account_id

        if not account_id:
            logger.warning(f"[LOGGING SKIPPED] campaign_id={campaign.id}, action={action}")
            return

        from app.services.logger import log_activity
        log_activity(campaign.id, account_id, action, target, status)

        logger.debug(f"[LOGGING] campaign_id={campaign.id}, action={action}, status={status}")

    except Exception as e:
        logger.error(f"[LOGGING ERROR] {e}")


# ── Helpers ────────────────────────────────────────────────────────────────────

def _get_setting(db, key, default):
    from app.models import Settings
    row = db.query(Settings).filter(Settings.key == key).first()
    if row:
        try:
            return int(row.value)
        except (ValueError, TypeError):
            return default
    return default


def _validate_session_before_automation(db, linkedin_account, campaign_id: int) -> bool:
    """
    REQUIREMENT 5: Comprehensive session validation before automation execution.
    
    Checks:
    1. Account exists and has session file
    2. Session file is readable
    3. Session status is 'connected'
    
    Returns True if valid, False otherwise.
    """
    if not linkedin_account:
        logger.error(f"[SESSION_VALIDATION] Account not found for campaign_id={campaign_id}")
        return False
    
    if not linkedin_account.session_path:
        logger.error(f"[SESSION_VALIDATION] No session path: account_id={linkedin_account.id}, campaign_id={campaign_id}")
        return False
    
    if not os.path.exists(linkedin_account.session_path):
        logger.error(f"[SESSION_VALIDATION] Session file not found: account_id={linkedin_account.id}, path={linkedin_account.session_path}")
        return False
    
    if linkedin_account.status != "connected":
        logger.warning(f"[SESSION_VALIDATION] Account not connected: account_id={linkedin_account.id}, status={linkedin_account.status}, campaign_id={campaign_id}")
        return False
    
    # Verify session file is readable and contains cookies
    try:
        with open(linkedin_account.session_path, 'r') as f:
            session_data = json.load(f)
            if not session_data.get('cookies'):
                logger.error(f"[SESSION_VALIDATION] No cookies in session: account_id={linkedin_account.id}, campaign_id={campaign_id}")
                return False
    except Exception as exc:
        logger.error(f"[SESSION_VALIDATION] Failed to read session file: account_id={linkedin_account.id}, error={str(exc)}")
        return False
    
    logger.info(f"[SESSION_VALIDATION] Session valid: account_id={linkedin_account.id}, campaign_id={campaign_id}, status={linkedin_account.status}")
    return True
    """
    REQUIREMENT 7: Check if action is within 24-hour rate limits per account.
    
    Args:
        db: Database session
        account_id: LinkedIn account ID
        action: Action type ('connection_sent', 'message_sent', 'profile_visited', 'post_liked', 'post_commented')
    
    Returns:
        (is_allowed, reason_if_blocked)
    """
    from app.models import ActivityLog
    from sqlalchemy import func
    
    # Map action names to rate limit constants
    action_to_limit = {
        "connection_sent": MAX_CONNECTIONS_PER_DAY,
        "message_sent": MAX_MESSAGES_PER_DAY,
        "profile_visited": MAX_PROFILE_VISITS_PER_DAY,
        "post_liked": MAX_LIKES_PER_DAY,
        "post_commented": MAX_COMMENTS_PER_DAY,
    }
    
    limit = action_to_limit.get(action)
    if not limit or limit <= 0:
        return True, ""  # No limit defined or limit is 0
    
    # Query activity logs from last 24 hours for this account
    # Note: We sum across ALL campaigns for this account
    twenty_four_hours_ago = datetime.now(timezone.utc) - timedelta(hours=24)
    
    count = (
        db.query(func.count())
        .select_from(ActivityLog)
        .filter(
            ActivityLog.account_id == account_id,
            ActivityLog.action == action,
            ActivityLog.created_at >= twenty_four_hours_ago,
        )
        .scalar()
    ) or 0
    
    if count >= limit:
        logger.warning(
            f"[RATE_LIMIT] Rate limit reached: account_id={account_id}, action={action}, "
            f"count={count}, limit={limit}, window=24h"
        )
        return False, f"Rate limit exceeded: {count}/{limit} {action} actions in 24h"
    
    logger.debug(
        f"[RATE_LIMIT] Rate limit check passed: account_id={account_id}, action={action}, "
        f"count={count}, limit={limit}"
    )
    return True, ""


def _today_action_count(db, campaign_id, action):
    from app.models import ActivityLog
    from sqlalchemy import func
    today = date.today()
    return (
        db.query(func.count())
        .select_from(ActivityLog)
        .filter(
            ActivityLog.campaign_id == campaign_id,
            ActivityLog.action == action,
            func.date(ActivityLog.created_at) == today,
        )
        .scalar()
    ) or 0


class _NoLeadsError(Exception):
    """Raised when a lead campaign has no valid leads with a LinkedIn URL."""


class _SessionExpiredError(Exception):
    """Raised when LinkedIn session is expired and campaign should be skipped."""


def _mark_account_expired(db, account_id: int | None) -> None:
    if not account_id:
        return
    from app.models import LinkedInAccount

    acc = db.query(LinkedInAccount).filter(LinkedInAccount.id == account_id).first()
    if acc:
        acc.status = "expired"
        db.commit()


def _call_browser_gateway(account_id: int, action: str, target: str | None, campaign_id: int | None) -> dict:
    url = f"{BROWSER_GATEWAY_URL.rstrip('/')}/browser/execute"
    headers = {"Content-Type": "application/json"}
    if WORKER_API_KEY:
        headers["x-api-key"] = WORKER_API_KEY

    payload = {
        "account_id": account_id,
        "action": action,
        "target": target,
        "campaign_id": campaign_id,
    }
    resp = requests.post(url, json=payload, headers=headers, timeout=120)
    if not resp.ok:
        raise RuntimeError(f"Browser gateway HTTP {resp.status_code}: {resp.text[:160]}")
    return resp.json()


def _record_remote_action_log(db, campaign_id: int, action: str, status: str, error_message: str | None = None):
    from app.models import ActionLog

    row = ActionLog(
        campaign_id=campaign_id,
        action=action,
        status=status,
        error_message=error_message,
    )
    db.add(row)
    db.commit()


# ── Campaign runners ──────────────────────────────────────────────────────────

def _run_lead_campaign(db, campaign, runtime_env=None, effective_limits=None):
    if BROWSER_GATEWAY_URL:
        from app.models import Lead

        limits = effective_limits or {}
        leads = (
            db.query(Lead)
            .filter(
                Lead.campaign_id == campaign.id,
                Lead.linkedin_url.isnot(None),
                Lead.linkedin_url != "",
            )
            .all()
        )
        if not leads:
            raise _NoLeadsError("No valid leads with LinkedIn URL found for campaign")

        account_id = campaign.linkedin_account_id
        if not account_id:
            raise RuntimeError("Lead campaign requires linkedin_account_id")

        counters = {
            "connect": 0,
            "message": 0,
            "like": 0,
            "comment": 0,
        }
        cap_map = {
            "connect": limits.get("connection", campaign.connection_limit),
            "message": limits.get("message", campaign.message_limit),
            "like": limits.get("like", campaign.like_limit),
            "comment": limits.get("comment", campaign.comment_limit),
        }
        action_log_map = {
            "connect": "connection_sent",
            "message": "message_sent",
            "like": "post_liked",
            "comment": "post_commented",
        }

        for lead in leads:
            target = lead.linkedin_url
            for action in ["connect", "message", "like", "comment"]:
                limit_val = cap_map.get(action)
                if limit_val is not None and limit_val <= 0:
                    continue
                if limit_val is not None and counters[action] >= limit_val:
                    continue

                # REQUIREMENT 7: Check rate limit before executing action
                action_map = {
                    "connect": "connection_sent",
                    "message": "message_sent",
                    "like": "post_liked",
                    "comment": "post_commented",
                }
                action_key = action_map.get(action, action)
                is_allowed, reason = _check_rate_limit(db, account_id, action_key)
                if not is_allowed:
                    logger.warning(f"[CAMPAIGN] Skipping action: campaign_id={campaign.id}, account_id={account_id}, action={action}, target={target[:50]}..., reason={reason}")
                    _record_remote_action_log(db, campaign.id, action_key, "skipped", reason)
                    continue

                # NEW: Check campaign throttling
                from app.services.campaign_throttling import can_execute_campaign_action
                can_execute, throttle_reason = can_execute_campaign_action(account_id, campaign.id, action_key)
                if not can_execute:
                    logger.warning(f"[CAMPAIGN_THROTTLE] Campaign throttled: campaign_id={campaign.id}, account_id={account_id}, action={action_key}, reason={throttle_reason}")
                    _record_remote_action_log(db, campaign.id, action_key, "throttled", throttle_reason)
                    continue
                
                # NEW: Check safety score
                score = calculate_safety_score(linkedin_account)
                if should_degrade_limits(account_id):
                    # Reduce action frequency for degraded accounts
                    import random as rand_module
                    if rand_module.random() < 0.3:  # 30% chance to skip for degraded accounts
                        logger.info(f"[SAFETY_SCORE] Skipping action for degraded account: account_id={account_id}, action={action}, score={score}")
                        continue

                # NEW: Get proxy via rotation engine
                proxy = get_proxy_for_account(account_id)
                if not proxy:
                    logger.warning(f"[PROXY_ROTATION] No healthy proxy available: account_id={account_id}")
                    _record_remote_action_log(db, campaign.id, action_key, "skipped", "no_healthy_proxy")
                    continue

                # REQUIREMENT 4: Add human behavior delay before action execution
                delay_sec = human_delay_seconds(2, 8)  # 2-8 second randomized delay
                logger.debug(f"[HUMAN_BEHAVIOR] account_id={account_id}, action={action}, delay_sec={delay_sec:.2f}")
                time.sleep(delay_sec)

                result = _call_browser_gateway(account_id, action, target, campaign.id)
                if result.get("success"):
                    counters[action] += 1
                    _record_remote_action_log(db, campaign.id, action_log_map[action], "success")
                    safe_log(campaign, action_log_map[action], target or "", "success")
                    # NEW: Record proxy success
                    record_proxy_success(proxy["id"])
                else:
                    reason = result.get("reason", "execution_error")
                    _record_remote_action_log(db, campaign.id, action_log_map[action], "failed", reason)
                    safe_log(campaign, f"{action}_failed", reason, "failed")
                    # NEW: Record proxy failure and apply safety penalties
                    record_proxy_failure(proxy["id"], reason)
                    if reason == "checkpoint_detected":
                        from app.services.safety_score import record_checkpoint_detected
                        record_checkpoint_detected(account_id)
                    elif reason == "session_expired":
                        _mark_account_expired(db, campaign.linkedin_account_id)
                        raise _SessionExpiredError("LinkedIn session expired. Reconnect required.")
        return

    template = campaign.message_template or campaign.message or ""
    runner_path = os.path.normpath(os.path.join(_FRAMEWORK_DIR, "lead_campaign_runner.py"))
    limits = effective_limits or {}

    def _limit_arg(val, default):
        return str(val) if val is not None else str(default)

    command = [
        FRAMEWORK_PYTHON,
        runner_path,
        "--campaign-id",      str(campaign.id),
        "--message-template", template,
        "--connection-limit", _limit_arg(limits.get("connection", campaign.connection_limit), 50),
        "--message-limit",    _limit_arg(limits.get("message", campaign.message_limit), 50),
        "--like-limit",       _limit_arg(limits.get("like", campaign.like_limit), 15),
        "--comment-limit",    _limit_arg(limits.get("comment", campaign.comment_limit), 5),
    ]

    print(f"[rq] Starting lead runner: {' '.join(command)}")
    env = os.environ.copy()
    if runtime_env:
        env.update(runtime_env)
    result = subprocess.run(command, capture_output=True, text=True, cwd=_FRAMEWORK_DIR, env=env)

    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print("[runner stderr]", result.stderr[:500])

    if result.returncode == 2:
        raise _NoLeadsError("No valid leads with LinkedIn URL found for campaign")

    if result.returncode != 0:
        err = (result.stderr or result.stdout or "unknown error")[:300]
        # account_id is guaranteed to exist at this point (validated in run_campaign)
        safe_log(campaign, "lead_run_failed", err, "failed")
        raise RuntimeError(f"Lead campaign runner exited with code {result.returncode}: {err}")


def _run_warmup_campaign(db, campaign, runtime_env=None, effective_limits=None):
    if BROWSER_GATEWAY_URL:
        limits = effective_limits or {}
        account_id = campaign.linkedin_account_id
        if not account_id:
            raise RuntimeError("Warmup campaign requires linkedin_account_id")

        counts = {
            "visit": limits.get("profile_visit", campaign.profile_visit_limit),
            "like": limits.get("like", campaign.like_limit),
            "comment": limits.get("comment", campaign.comment_limit),
        }
        action_log_map = {
            "visit": "profile_visited",
            "like": "post_liked",
            "comment": "post_commented",
        }

        target = "https://www.linkedin.com/feed"
        for action in ["visit", "like", "comment"]:
            limit_val = counts.get(action)
            if limit_val is None:
                limit_val = 0
            for _ in range(max(0, int(limit_val))):
                # REQUIREMENT 7: Check rate limit before executing action
                action_map = {
                    "visit": "profile_visited",
                    "like": "post_liked",
                    "comment": "post_commented",
                }
                action_key = action_map.get(action, action)
                is_allowed, reason = _check_rate_limit(db, account_id, action_key)
                if not is_allowed:
                    logger.warning(f"[CAMPAIGN] Rate limit reached: campaign_id={campaign.id}, account_id={account_id}, action={action}, reason={reason}")
                    _record_remote_action_log(db, campaign.id, action_key, "skipped", reason)
                    break  # Stop this action for this campaign
                
                # NEW: Check campaign throttling
                from app.services.campaign_throttling import can_execute_campaign_action
                can_execute, throttle_reason = can_execute_campaign_action(account_id, campaign.id, action_key)
                if not can_execute:
                    logger.warning(f"[CAMPAIGN_THROTTLE] Campaign throttled: campaign_id={campaign.id}, account_id={account_id}, action={action}, reason={throttle_reason}")
                    break  # Stop this action for this campaign
                
                # NEW: Check safety score
                linkedin_account = db.query(LinkedInAccount).filter(LinkedInAccount.id == account_id).first()
                score = calculate_safety_score(linkedin_account)
                if should_degrade_limits(account_id):
                    import random as rand_module
                    if rand_module.random() < 0.3:  # 30% chance to skip for degraded accounts
                        logger.info(f"[SAFETY_SCORE] Skipping action for degraded account: account_id={account_id}, action={action}, score={score}")
                        continue
                
                # NEW: Get proxy via rotation engine
                proxy = get_proxy_for_account(account_id)
                if not proxy:
                    logger.warning(f"[PROXY_ROTATION] No healthy proxy available: account_id={account_id}")
                    break  # Stop this action due to no proxy
                
                # REQUIREMENT 4: Add human behavior delay before action execution
                delay_sec = human_delay_seconds(3, 10)  # 3-10 second randomized delay for warmup
                logger.debug(f"[HUMAN_BEHAVIOR] account_id={account_id}, action={action}, delay_sec={delay_sec:.2f}")
                time.sleep(delay_sec)
                
                result = _call_browser_gateway(account_id, action, target, campaign.id)
                if result.get("success"):
                    _record_remote_action_log(db, campaign.id, action_log_map[action], "success")
                    safe_log(campaign, action_log_map[action], target, "success")
                    # NEW: Record proxy success
                    record_proxy_success(proxy["id"])
                else:
                    reason = result.get("reason", "execution_error")
                    _record_remote_action_log(db, campaign.id, action_log_map[action], "failed", reason)
                    safe_log(campaign, f"{action}_failed", reason, "failed")
                    # NEW: Record proxy failure
                    record_proxy_failure(proxy["id"], reason)
                    if reason == "session_expired":
                        _mark_account_expired(db, campaign.linkedin_account_id)
                        raise _SessionExpiredError("LinkedIn session expired. Reconnect required.")
        return

    limits = effective_limits or {}
    visit_limit = limits.get("profile_visit", campaign.profile_visit_limit)
    like_limit = limits.get("like", campaign.like_limit)
    comment_limit = limits.get("comment", campaign.comment_limit)

    visit_limit = visit_limit if visit_limit is not None else 5
    like_limit = like_limit if like_limit is not None else 5
    comment_limit = comment_limit if comment_limit is not None else 2

    runner_path = os.path.join(_FRAMEWORK_DIR, "test_all_features.py")

    command = [
        FRAMEWORK_PYTHON,
        runner_path,
        "--campaign-id",   str(campaign.id),
        "--campaign",      campaign.name,
        "--visit-limit",   str(visit_limit),
        "--like-limit",    str(like_limit),
        "--comment-limit", str(comment_limit),
    ]

    print("[rq] Running warmup campaign:", command)
    env = os.environ.copy()
    if runtime_env:
        env.update(runtime_env)
    result = subprocess.run(command, cwd=_FRAMEWORK_DIR, env=env)

    if result.returncode != 0:
        err = "Warmup automation failed"
        # account_id is guaranteed to exist at this point (validated in run_campaign)
        safe_log(campaign, "warmup_failed", err, "failed")
        raise RuntimeError(err)


def _run_standard_campaign(db, campaign, runtime_env=None):
    if BROWSER_GATEWAY_URL:
        account_id = campaign.linkedin_account_id
        if not account_id:
            raise RuntimeError("Standard campaign requires linkedin_account_id")
        # Standard campaign executes one feed pass; scheduler will enqueue next cycles.
        action_map = {
            "visit": "profile_visited",
            "like": "post_liked",
            "comment": "post_commented",
        }
        for action in ["visit", "like", "comment"]:
            # REQUIREMENT 7: Check rate limit before executing action
            action_key = action_map.get(action, action)
            is_allowed, reason = _check_rate_limit(db, account_id, action_key)
            if not is_allowed:
                logger.warning(f"[CAMPAIGN] Rate limit reached: campaign_id={campaign.id}, account_id={account_id}, action={action}, reason={reason}")
                safe_log(campaign, f"standard_{action}_skipped", reason, "skipped")
                continue
            
            # NEW: Check campaign throttling
            from app.services.campaign_throttling import can_execute_campaign_action
            can_execute, throttle_reason = can_execute_campaign_action(account_id, campaign.id, action_key)
            if not can_execute:
                logger.warning(f"[CAMPAIGN_THROTTLE] Campaign throttled: campaign_id={campaign.id}, account_id={account_id}, action={action}, reason={throttle_reason}")
                continue
            
            # NEW: Check safety score
            linkedin_account = db.query(LinkedInAccount).filter(LinkedInAccount.id == account_id).first()
            score = calculate_safety_score(linkedin_account)
            if should_degrade_limits(account_id):
                import random as rand_module
                if rand_module.random() < 0.3:  # 30% chance to skip for degraded accounts
                    logger.info(f"[SAFETY_SCORE] Skipping action for degraded account: account_id={account_id}, action={action}, score={score}")
                    continue
            
            # NEW: Get proxy via rotation engine
            proxy = get_proxy_for_account(account_id)
            if not proxy:
                logger.warning(f"[PROXY_ROTATION] No healthy proxy available: account_id={account_id}")
                continue
            
            # REQUIREMENT 4: Add human behavior delay before action execution
            delay_sec = human_delay_seconds(2, 8)  # 2-8 second randomized delay
            logger.debug(f"[HUMAN_BEHAVIOR] account_id={account_id}, action={action}, delay_sec={delay_sec:.2f}")
            time.sleep(delay_sec)
            
            result = _call_browser_gateway(account_id, action, "https://www.linkedin.com/feed", campaign.id)
            if result.get("success"):
                safe_log(campaign, f"standard_{action}", "feed", "success")
                # NEW: Record proxy success
                record_proxy_success(proxy["id"])
            else:
                reason = result.get("reason", "execution_error")
                safe_log(campaign, f"standard_{action}_failed", reason, "failed")
                # NEW: Record proxy failure
                record_proxy_failure(proxy["id"], reason)
                if reason == "session_expired":
                    _mark_account_expired(db, campaign.linkedin_account_id)
                    raise _SessionExpiredError("LinkedIn session expired. Reconnect required.")
        # account_id is guaranteed to exist at this point (validated in run_campaign)
        safe_log(campaign, "standard_campaign_started", campaign.name, "running")
        return

    scheduler_path = os.path.normpath(os.path.join(_FRAMEWORK_DIR, "scheduler.py"))

    command = [
        FRAMEWORK_PYTHON,
        scheduler_path,
        "--campaign-id", str(campaign.id),
        "--campaign",    campaign.name,
    ]

    env = os.environ.copy()
    if runtime_env:
        env.update(runtime_env)
    proc = subprocess.Popen(command, cwd=_FRAMEWORK_DIR, env=env)
    campaign.task_id = str(proc.pid)
    db.commit()
    # account_id is guaranteed to exist at this point (validated in run_campaign)
    safe_log(campaign, "standard_campaign_started", campaign.name, "running")


# ── Main job entry point ──────────────────────────────────────────────────────

def run_campaign(campaign_id: int):
    """
    Execute a campaign asynchronously.  Called by the RQ worker.
    Handles all campaign types: lead, warmup, standard.
    
    REQUIREMENT 4: Human behavior integration for realistic automation.
    REQUIREMENT 5: Session validation before campaign execution.
    """
    from fastapi import HTTPException
    from app.services.linkedin_safety import check_daily_limits
    from app.services.account_warmup import get_warmup_limits, apply_warmup_caps
    from app.services.safety_score import calculate_safety_score, should_pause_automation, should_degrade_limits
    from app.services.proxy_rotation import get_proxy_for_account, record_proxy_success, record_proxy_failure
    from app.database import SessionLocal
    from app.models import Campaign, LinkedInAccount, Proxy
    from app.services.linkedin_service import validate_linkedin_session
    from app.services.linkedin_service import random_user_agent, random_locale, random_timezone

    db = SessionLocal()
    try:
        campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
        if not campaign:
            return f"Campaign {campaign_id} not found"

        campaign_name = campaign.name
        campaign_type = campaign.type or "lead"
        effective_limits = {
            "connection": campaign.connection_limit,
            "message": campaign.message_limit,
            "profile_visit": campaign.profile_visit_limit,
            "like": campaign.like_limit,
            "comment": campaign.comment_limit,
        }

        runtime_env = {}
        
        # SAFETY: Ensure campaign has a linked LinkedIn account BEFORE running automation
        account_id = campaign.linkedin_account_id
        if not account_id:
            logger.error(f"[ACCOUNT_VALIDATION] Campaign {campaign_id} has no linked LinkedIn account. Cannot run automation.")
            campaign.status = "stopped"
            try:
                db.commit()
            except Exception:
                pass
            return f"Campaign {campaign_name} stopped: No linked LinkedIn account. Please link an account and retry."
        
        print(f"[LOGGING] campaign_id={campaign_id}, account_id={account_id}")

        if campaign.linkedin_account_id:
            linkedin_account = db.query(LinkedInAccount).filter(
                LinkedInAccount.id == campaign.linkedin_account_id
            ).first()

            if not linkedin_account or not linkedin_account.session_path:
                if linkedin_account:
                    linkedin_account.status = "expired"
                    db.commit()
                logger.warning("LinkedIn reconnect required for campaign_id=%s: missing account/session", campaign_id)
                raise _SessionExpiredError("LinkedIn session expired. Reconnect required.")

            if not validate_linkedin_session(linkedin_account.session_path):
                linkedin_account.status = "expired"
                db.commit()
                logger.warning("LinkedIn session expired for campaign_id=%s account_id=%s", campaign_id, linkedin_account.id)
                raise _SessionExpiredError("LinkedIn session expired. Reconnect required.")

            linkedin_account.status = "connected"
            db.commit()
            logger.info("LinkedIn session valid for campaign_id=%s account_id=%s", campaign_id, linkedin_account.id)

            # Per-account browser/session/fingerprint isolation passed to automation process.
            runtime_env["LINKEDIN_SESSION_PATH"] = linkedin_account.session_path or ""
            runtime_env["RANDOM_USER_AGENT"] = random_user_agent()
            runtime_env["RANDOM_LOCALE"] = random_locale()
            runtime_env["RANDOM_TIMEZONE"] = random_timezone()

            if linkedin_account.proxy_id:
                proxy_obj = db.query(Proxy).filter(Proxy.id == linkedin_account.proxy_id).first()
                if proxy_obj and (proxy_obj.status or "").lower() == "active":
                    runtime_env["AUTOMATION_PROXY_SERVER"] = f"http://{proxy_obj.host}:{proxy_obj.port}"
                    runtime_env["AUTOMATION_PROXY_USERNAME"] = proxy_obj.username or ""
                    runtime_env["AUTOMATION_PROXY_PASSWORD"] = proxy_obj.password or ""
                    logger.info(
                        "Launching browser with proxy host=%s account_id=%s campaign_id=%s",
                        proxy_obj.host,
                        linkedin_account.id,
                        campaign_id,
                    )

            warmup_limits = get_warmup_limits(linkedin_account)
            if warmup_limits:
                logger.info("[ACCOUNT_WARMUP] Warmup mode active account_id=%s", linkedin_account.id)
                effective_limits = apply_warmup_caps(effective_limits, warmup_limits)

        conn_limit = effective_limits.get("connection")
        msg_limit = effective_limits.get("message")
        conn_limit = conn_limit if conn_limit is not None else _get_setting(db, "daily_connection_limit", 100)
        msg_limit = msg_limit if msg_limit is not None else _get_setting(db, "daily_message_limit", 150)
        delay_sec  = campaign.delay_seconds    if campaign.delay_seconds    is not None else _get_setting(db, "action_delay_seconds",  20)

        # ── Global daily safety limits (per LinkedIn account) ──────────────────
        if campaign.linkedin_account_id:
            _safety_action_map = [
                ("profile_visit", effective_limits.get("profile_visit")),
                ("like", effective_limits.get("like")),
                ("comment", effective_limits.get("comment")),
                ("connection", effective_limits.get("connection")),
                ("message", effective_limits.get("message")),
            ]
            for _action_type, _campaign_limit in _safety_action_map:
                # Only enforce for actions that are enabled in this campaign
                if _campaign_limit is None or _campaign_limit > 0:
                    try:
                        check_daily_limits(campaign.linkedin_account_id, _action_type, db)
                    except HTTPException as _safety_ex:
                        if _safety_ex.status_code == 429:
                            safe_log(campaign, "safety_limit_reached", _action_type, "stopped")
                            logger.warning(
                                "Campaign %s halted by safety limit: account=%s action=%s",
                                campaign_id, campaign.linkedin_account_id, _action_type,
                            )
                            campaign.status = "stopped"
                            db.commit()
                            return (
                                f"Campaign {campaign.name} stopped: "
                                f"daily safety limit for '{_action_type}' reached"
                            )
                        raise  # unexpected HTTP error — bubble up
        # ── End safety check ───────────────────────────────────────────────────

        if conn_limit > 0:
            conn_count = _today_action_count(db, campaign_id, "connection_sent")
            if conn_count >= conn_limit:
                safe_log(campaign, "campaign_stopped", campaign_name, "limit_reached")
                campaign.status = "stopped"
                db.commit()
                return f"Campaign {campaign_name} stopped: connection limit reached"

        if msg_limit > 0:
            msg_count = _today_action_count(db, campaign_id, "message_sent")
            if msg_count >= msg_limit:
                safe_log(campaign, "campaign_stopped", campaign_name, "limit_reached")
                campaign.status = "stopped"
                db.commit()
                return f"Campaign {campaign_name} stopped: message limit reached"

        # REQUIREMENT 5: Validate session before starting automation
        if campaign.linkedin_account_id:
            linkedin_account = db.query(LinkedInAccount).filter(
                LinkedInAccount.id == campaign.linkedin_account_id
            ).first()
            if not _validate_session_before_automation(db, linkedin_account, campaign_id):
                safe_log(campaign, "campaign_session_invalid", campaign_name, "failed")
                campaign.status = "stopped"
                db.commit()
                return f"Campaign {campaign_name} stopped: LinkedIn session is invalid. Please reconnect."
            
            # NEW: Check safety score before automation
            if should_pause_automation(campaign.linkedin_account_id):
                score = calculate_safety_score(linkedin_account)
                logger.error(f"[SAFETY_SCORE] Campaign paused due to low safety score: campaign_id={campaign_id}, account_id={campaign.linkedin_account_id}, score={score}")
                safe_log(campaign, "campaign_safety_paused", campaign_name, "paused")
                campaign.status = "paused"
                db.commit()
                return f"Campaign {campaign_name} paused: Account safety score is critically low ({score}/100). Manual review required."

        safe_log(campaign, "campaign_started", campaign_name, "running")

        if delay_sec > 0:
            # Humanized startup delay instead of a fixed deterministic wait.
            low = max(1, min(delay_sec, 20))
            high = max(low, min(delay_sec + 20, 120))
            time.sleep(human_delay_seconds(low, high))

        if campaign_type not in ("warmup", "standard"):
            from app.models import Lead as _Lead
            has_valid_lead = (
                db.query(_Lead)
                .filter(
                    _Lead.campaign_id == campaign_id,
                    _Lead.linkedin_url.isnot(None),
                    _Lead.linkedin_url != "",
                )
                .first()
            )
            if not has_valid_lead:
                safe_log(campaign, "campaign_no_leads", campaign_name, "warning")
                campaign.status = "stopped"
                db.commit()
                return f"Campaign {campaign_name}: no valid leads — add leads and restart"

        if campaign_type == "warmup":
            _run_warmup_campaign(
                db,
                campaign,
                runtime_env=runtime_env,
                effective_limits=effective_limits,
            )
            safe_log(campaign, "campaign_completed", campaign_name, "completed")
            campaign.status = "completed"
            db.commit()
        elif campaign_type == "standard":
            _run_standard_campaign(db, campaign, runtime_env=runtime_env)
        else:
            _run_lead_campaign(
                db,
                campaign,
                runtime_env=runtime_env,
                effective_limits=effective_limits,
            )
            safe_log(campaign, "campaign_completed", campaign_name, "completed")
            campaign.status = "completed"
            db.commit()

    except _NoLeadsError as e:
        safe_log(campaign, "campaign_no_leads", str(e)[:200], "warning")
        try:
            campaign.status = "stopped"
            db.commit()
        except Exception:
            pass

    except _SessionExpiredError as e:
        safe_log(campaign, "campaign_stopped", str(e)[:200], "expired")
        logger.error("Campaign %s skipped: %s", campaign_id, str(e))
        try:
            campaign.status = "stopped"
            db.commit()
        except Exception:
            pass

    except Exception as e:
        # Use safe_log for campaign_failed logging
        safe_log(campaign, "campaign_failed", str(e)[:200], "failed")
        logger.error("Campaign %s skipped/failed: %s", campaign_id, str(e))
        try:
            campaign.status = "failed"
            db.commit()
        except Exception:
            pass
    finally:
        db.close()

    return f"Campaign {campaign_id} completed"
