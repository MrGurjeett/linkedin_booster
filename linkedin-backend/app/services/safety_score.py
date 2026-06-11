"""LinkedIn account safety scoring system."""

import logging
from datetime import datetime, timezone, timedelta

from app.database import SessionLocal
from app.models import LinkedInAccount, ActivityLog

logger = logging.getLogger(__name__)

# Score change constants
CHECKPOINT_PENALTY = -20
MESSAGE_REJECTED_PENALTY = -5
CONNECTION_REJECTED_PENALTY = -5
CAPTCHA_PENALTY = -30
PROXY_FAILURE_PENALTY = -10
DAILY_RECOVERY = 2  # +2 points per day without issues

# Thresholds
SCORE_DEGRADED_THRESHOLD = 40
SCORE_PAUSED_THRESHOLD = 20


def calculate_safety_score(account: LinkedInAccount) -> int:
    """
    Calculate current safety score for account.
    
    Score starts at 100 and is reduced by various penalty events.
    Score increases slowly over time (2 points per day without issues).
    
    Args:
        account: LinkedInAccount object
    
    Returns:
        Safety score (0-100)
    """
    if not account:
        return 0
    
    current_score = account.safety_score or 100
    
    logger.debug(f"[SAFETY_SCORE] Current score: account_id={account.id}, score={current_score}")
    
    return current_score


def apply_safety_penalty(account_id: int, penalty: int, reason: str) -> None:
    """
    Apply a safety penalty to account.
    
    Args:
        account_id: LinkedIn account ID
        penalty: Negative score change (e.g., -20)
        reason: Reason for penalty (checkpoint, message_rejected, etc.)
    """
    db = SessionLocal()
    try:
        account = db.query(LinkedInAccount).filter(LinkedInAccount.id == account_id).first()
        if not account:
            logger.error(f"[SAFETY_SCORE] Account not found: account_id={account_id}")
            return
        
        old_score = account.safety_score or 100
        new_score = max(0, old_score + penalty)
        account.safety_score = new_score
        account.updated_at = datetime.now(timezone.utc)
        db.commit()
        
        logger.warning(
            f"[SAFETY_SCORE] Penalty applied: account_id={account_id}, "
            f"reason={reason}, penalty={penalty}, score={old_score}→{new_score}"
        )
        
        # Check if score transitioned to critical levels
        if new_score < SCORE_PAUSED_THRESHOLD and old_score >= SCORE_PAUSED_THRESHOLD:
            logger.critical(
                f"[SAFETY_SCORE] CRITICAL: Account automation paused: account_id={account_id}, "
                f"score={new_score} (below threshold {SCORE_PAUSED_THRESHOLD})"
            )
        elif new_score < SCORE_DEGRADED_THRESHOLD and old_score >= SCORE_DEGRADED_THRESHOLD:
            logger.error(
                f"[SAFETY_SCORE] Limits degraded: account_id={account_id}, "
                f"score={new_score} (below threshold {SCORE_DEGRADED_THRESHOLD})"
            )
    
    except Exception as exc:
        logger.exception(f"[SAFETY_SCORE] Error applying penalty: {str(exc)}")
    finally:
        db.close()


def record_checkpoint_detected(account_id: int) -> None:
    """Record checkpoint/challenge detection."""
    apply_safety_penalty(account_id, CHECKPOINT_PENALTY, "checkpoint_detected")


def record_message_rejected(account_id: int) -> None:
    """Record message rejection."""
    apply_safety_penalty(account_id, MESSAGE_REJECTED_PENALTY, "message_rejected")


def record_connection_rejected(account_id: int) -> None:
    """Record connection rejection."""
    apply_safety_penalty(account_id, CONNECTION_REJECTED_PENALTY, "connection_rejected")


def record_captcha_triggered(account_id: int) -> None:
    """Record CAPTCHA challenge."""
    apply_safety_penalty(account_id, CAPTCHA_PENALTY, "captcha_triggered")


def record_proxy_failure(account_id: int) -> None:
    """Record proxy failure."""
    apply_safety_penalty(account_id, PROXY_FAILURE_PENALTY, "proxy_failure")


def should_pause_automation(account_id: int) -> bool:
    """
    Check if account should be paused due to low safety score.
    
    Returns True if score < SCORE_PAUSED_THRESHOLD (20).
    """
    db = SessionLocal()
    try:
        account = db.query(LinkedInAccount).filter(LinkedInAccount.id == account_id).first()
        if not account:
            return False
        
        score = account.safety_score or 100
        should_pause = score < SCORE_PAUSED_THRESHOLD
        
        if should_pause:
            logger.warning(
                f"[SAFETY_SCORE] Automation paused for account: account_id={account_id}, "
                f"score={score} (threshold: {SCORE_PAUSED_THRESHOLD})"
            )
        
        return should_pause
    
    except Exception as exc:
        logger.exception(f"[SAFETY_SCORE] Error checking pause status: {str(exc)}")
        return False
    finally:
        db.close()


def should_degrade_limits(account_id: int) -> bool:
    """
    Check if account limits should be degraded due to medium safety score.
    
    Returns True if score < SCORE_DEGRADED_THRESHOLD (40).
    """
    db = SessionLocal()
    try:
        account = db.query(LinkedInAccount).filter(LinkedInAccount.id == account_id).first()
        if not account:
            return False
        
        score = account.safety_score or 100
        should_degrade = score < SCORE_DEGRADED_THRESHOLD
        
        if should_degrade:
            logger.info(
                f"[SAFETY_SCORE] Limits degraded for account: account_id={account_id}, "
                f"score={score} (threshold: {SCORE_DEGRADED_THRESHOLD})"
            )
        
        return should_degrade
    
    except Exception as exc:
        logger.exception(f"[SAFETY_SCORE] Error checking degradation: {str(exc)}")
        return False
    finally:
        db.close()


def apply_score_recovery(account_id: int) -> None:
    """
    Apply daily score recovery (+2 points if no issues in last 24h).
    
    Should be called by a daily job.
    """
    db = SessionLocal()
    try:
        account = db.query(LinkedInAccount).filter(LinkedInAccount.id == account_id).first()
        if not account:
            return
        
        # Check for issues in last 24 hours
        day_ago = datetime.now(timezone.utc) - timedelta(hours=24)
        recent_issues = (
            db.query(ActivityLog)
            .filter(
                ActivityLog.account_id == account_id,
                ActivityLog.status.in_(["failed", "skipped"]),
                ActivityLog.created_at >= day_ago,
            )
            .count()
        )
        
        if recent_issues == 0:
            old_score = account.safety_score or 100
            new_score = min(100, old_score + DAILY_RECOVERY)
            account.safety_score = new_score
            account.updated_at = datetime.now(timezone.utc)
            db.commit()
            
            logger.info(
                f"[SAFETY_SCORE] Daily recovery applied: account_id={account_id}, "
                f"score={old_score}→{new_score}"
            )
    
    except Exception as exc:
        logger.exception(f"[SAFETY_SCORE] Error applying recovery: {str(exc)}")
    finally:
        db.close()
