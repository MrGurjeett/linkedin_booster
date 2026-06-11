"""Session health checker job for LinkedIn accounts.

REQUIREMENT 6: Daily verification of LinkedIn sessions to detect expired accounts.
Runs periodically to validate all connected sessions.
"""

import logging
import os
from datetime import datetime, timezone

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

from app.database import SessionLocal
from app.models import LinkedInAccount

logger = logging.getLogger(__name__)


def validate_session_file(account_id: int, session_file: str) -> bool:
    """
    Validate a LinkedIn session by attempting to access the feed page.
    
    Returns True if session is valid, False if expired.
    """
    if not os.path.exists(session_file):
        logger.warning(f"Session file not found: {session_file}")
        return False
    
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(storage_state=session_file)
            page = context.new_page()
            
            logger.info(f"Session validation: navigating to feed for account_id={account_id}")
            
            try:
                page.goto("https://www.linkedin.com/feed", timeout=30000, wait_until="domcontentloaded")
            except PlaywrightTimeoutError:
                logger.warning(f"Session validation timeout for account_id={account_id}")
                context.close()
                browser.close()
                return False
            
            current_url = page.url
            logger.info(f"Session validation: current URL for account_id={account_id}: {current_url}")
            
            # If redirected back to login, session is invalid
            if "login" in current_url.lower():
                logger.warning(f"Session expired for account_id={account_id} - redirected to login")
                context.close()
                browser.close()
                return False
            
            context.close()
            browser.close()
            
            logger.info(f"Session validated for account_id={account_id}")
            return True
    
    except Exception as exc:
        logger.exception(f"Session validation error for account_id={account_id}: {str(exc)}")
        return False


def run_session_health_check() -> dict:
    """
    REQUIREMENT 6: Run health check on all connected LinkedIn sessions.
    
    Steps:
    1. Load all accounts where status="connected"
    2. Load and validate each session file
    3. Mark expired sessions
    4. Update database
    """
    db = SessionLocal()
    expiration_count = 0
    validation_count = 0
    
    try:
        logger.info("[HEALTH_CHECK] Starting session health check job")
        
        # Load all connected accounts
        connected_accounts = db.query(LinkedInAccount).filter(
            LinkedInAccount.status == "connected"
        ).all()
        
        logger.info(f"[HEALTH_CHECK] Found {len(connected_accounts)} connected accounts to validate")
        
        for account in connected_accounts:
            validation_count += 1
            logger.info(f"[SESSION_VALIDATION] Starting validation for account_id={account.id}, email={account.email}")
            
            if not account.session_path:
                logger.warning(f"[SESSION_VALIDATION] Account {account.id} has no session file path")
                account.status = "error"
                account.updated_at = datetime.now(timezone.utc)
                db.commit()
                expiration_count += 1
                logger.info(f"[SESSION_VALIDATION] Marked account_id={account.id} as expired (no session path)")
                continue
            
            # Validate the session
            if validate_session_file(account.id, account.session_path):
                logger.info(f"[SESSION_VALIDATION] account_id={account.id} session is valid")
            else:
                logger.warning(f"[SESSION_VALIDATION] account_id={account.id} session is expired or invalid")
                account.status = "expired"
                account.updated_at = datetime.now(timezone.utc)
                db.commit()
                expiration_count += 1
                logger.info(f"[SESSION_VALIDATION] Marked account_id={account.id} status=expired")
        
        db.close()
        
        logger.info(
            f"[HEALTH_CHECK] Session health check completed: "
            f"total_validated={validation_count}, expired={expiration_count}, "
            f"active={validation_count - expiration_count}"
        )
        
        return {
            "success": True,
            "total_validated": validation_count,
            "expired_count": expiration_count,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    
    except Exception as exc:
        logger.exception(f"[HEALTH_CHECK] Session health check failed with exception: {str(exc)}")
        db.close()
        return {
            "success": False,
            "error": str(exc),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
