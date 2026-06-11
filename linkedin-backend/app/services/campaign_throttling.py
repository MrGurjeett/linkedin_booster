"""Campaign throttling engine to prevent excessive actions."""

import logging
from datetime import datetime, timezone, timedelta
from sqlalchemy import func

from app.database import SessionLocal
from app.models import ActivityLog, Campaign

logger = logging.getLogger(__name__)


def can_execute_campaign_action(account_id: int, campaign_id: int, action_type: str) -> tuple[bool, str]:
    """
    Check if campaign can execute action before hitting daily limits.
    
    Args:
        account_id: LinkedIn account ID
        campaign_id: Campaign ID
        action_type: 'connection_sent', 'message_sent', 'profile_visited', 'post_liked', 'post_commented'
    
    Returns:
        (can_execute, reason)
    """
    db = SessionLocal()
    try:
        # Get campaign limits
        campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
        if not campaign:
            logger.error(f"[CAMPAIGN_THROTTLE] Campaign not found: campaign_id={campaign_id}")
            return False, "Campaign not found"
        
        # Map action to campaign limit field
        action_to_limit_field = {
            "connection_sent": "connection_limit",
            "message_sent": "message_limit",
            "profile_visited": "profile_visit_limit",
            "post_liked": "like_limit",
            "post_commented": "comment_limit",
        }
        
        limit_field = action_to_limit_field.get(action_type)
        if not limit_field:
            logger.error(f"[CAMPAIGN_THROTTLE] Unknown action type: {action_type}")
            return False, f"Unknown action type: {action_type}"
        
        campaign_limit = getattr(campaign, limit_field, None)
        
        # If campaign limit is 0 or None, action is disabled
        if campaign_limit is None or campaign_limit <= 0:
            logger.debug(f"[CAMPAIGN_THROTTLE] Action disabled: campaign_id={campaign_id}, action={action_type}")
            return False, f"Action {action_type} is disabled for this campaign"
        
        # Count actions executed in last 24 hours for this campaign
        twenty_four_hours_ago = datetime.now(timezone.utc) - timedelta(hours=24)
        
        count = (
            db.query(func.count())
            .select_from(ActivityLog)
            .filter(
                ActivityLog.campaign_id == campaign_id,
                ActivityLog.action == action_type,
                ActivityLog.created_at >= twenty_four_hours_ago,
            )
            .scalar()
        ) or 0
        
        if count >= campaign_limit:
            reason = f"Campaign daily limit reached: {count}/{campaign_limit} {action_type} actions"
            logger.warning(
                f"[CAMPAIGN_THROTTLE] Campaign limit reached: campaign_id={campaign_id}, "
                f"action={action_type}, count={count}, limit={campaign_limit}"
            )
            return False, reason
        
        logger.debug(
            f"[CAMPAIGN_THROTTLE] Action allowed: campaign_id={campaign_id}, "
            f"action={action_type}, count={count}, limit={campaign_limit}"
        )
        return True, ""
    
    except Exception as exc:
        logger.exception(f"[CAMPAIGN_THROTTLE] Error checking campaign action: {str(exc)}")
        return False, f"Error checking limits: {str(exc)}"
    finally:
        db.close()


def get_campaign_action_count(campaign_id: int, action_type: str, hours: int = 24) -> int:
    """
    Get count of actions executed for campaign in last N hours.
    """
    db = SessionLocal()
    try:
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=hours)
        
        count = (
            db.query(func.count())
            .select_from(ActivityLog)
            .filter(
                ActivityLog.campaign_id == campaign_id,
                ActivityLog.action == action_type,
                ActivityLog.created_at >= cutoff_time,
            )
            .scalar()
        ) or 0
        
        return count
    except Exception as exc:
        logger.exception(f"[CAMPAIGN_THROTTLE] Error getting action count: {str(exc)}")
        return 0
    finally:
        db.close()
