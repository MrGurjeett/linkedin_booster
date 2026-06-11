"""
Fail-safe logging wrapper for campaign automation.

Ensures that logging failures NEVER crash the campaign execution.
All logging errors are caught, logged, and the campaign continues.

Usage in campaign_jobs.py:
    safe_log_activity(campaign_id, "connection_sent", target_url, account_id)
"""

import logging

logger = logging.getLogger(__name__)


def safe_log_activity(campaign_id, action, target, status="success", account_id=None):
    """
    Safely log an activity without crashing the campaign.
    
    Args:
        campaign_id: Campaign ID (required)
        action: Action type (required)
        target: Target URL or identifier (required)
        status: Success status (default: "success")
        account_id: LinkedIn account ID (optional, auto-resolved if None)
    
    Returns:
        True if logging succeeded, False otherwise
    
    Does NOT raise exceptions. All errors are logged and suppressed.
    """
    try:
        # Import here to avoid circular imports
        from app.services.logger import log_activity
        
        log_activity(
            campaign_id=campaign_id,
            action=action,
            target=target,
            status=status,
            account_id=account_id,
        )
        return True
        
    except Exception as e:
        # CRITICAL: Log the error but do NOT crash
        logger.error(
            f"❌ Failed to log activity: "
            f"campaign={campaign_id}, action={action}, error={str(e)}",
            exc_info=True
        )
        return False


def safe_log_http(campaign_id, action, target, status="success"):
    """
    Log via HTTP to POST /logs endpoint (called from automation scripts).
    
    This is used when logging from outside the backend context.
    
    Args:
        campaign_id: Campaign ID (required)
        action: Action type (required)
        target: Target URL or identifier (required)
        status: Success status (default: "success")
    
    Returns:
        True if logging succeeded, False otherwise
    
    Does NOT raise exceptions. All errors are logged and suppressed.
    """
    try:
        import json
        import os
        import urllib.request
        
        backend_url = os.getenv("BACKEND_URL", "http://localhost:8000")
        worker_api_key = os.getenv("WORKER_API_KEY", "")
        
        if not campaign_id:
            return False
        
        payload = json.dumps({
            "campaign_id": int(campaign_id),
            "action": action,
            "target": str(target)[:500],
            "status": status,
        }).encode()
        
        req = urllib.request.Request(
            f"{backend_url}/logs",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "X-API-KEY": worker_api_key,
            },
            method="POST",
        )
        
        with urllib.request.urlopen(req, timeout=5) as response:
            if response.status == 201:
                return True
            else:
                logger.error(f"Logging returned {response.status}: POST /logs")
                return False
    
    except Exception as e:
        # CRITICAL: Do not crash automation due to logging failures
        logger.error(
            f"❌ HTTP logging failed: campaign={campaign_id}, action={action}, error={str(e)}",
            exc_info=True
        )
        return False
