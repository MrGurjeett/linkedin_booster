"""Worker logging utility for campaign progress tracking."""

import requests
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class WorkerLogger:
    """Logs worker events to backend."""
    
    def __init__(self, backend_url: str = "http://linkedin_backend:8000", api_key: Optional[str] = None):
        """Initialize worker logger.
        
        Args:
            backend_url: Backend URL (defaults to Docker internal hostname)
            api_key: Worker API key for authentication
        """
        self.backend_url = backend_url
        self.api_key = api_key
        self.session = requests.Session()
        
    def log_event(
        self,
        campaign_id: int,
        action: str,
        status: str = "success",
        message: str = "",
        lead_id: Optional[int] = None,
        error_message: Optional[str] = None
    ) -> bool:
        """Log a worker event to the backend.
        
        Args:
            campaign_id: Campaign ID
            action: Action name (e.g., 'connection_sent', 'profile_visited')
            status: Event status ('success', 'failed', 'skipped')
            message: Human-readable message
            lead_id: Optional lead ID for this action
            error_message: Error message if status is 'failed'
            
        Returns:
            True if logged successfully, False otherwise
        """
        try:
            headers = {}
            if self.api_key:
                headers["X-API-Key"] = self.api_key
            
            payload = {
                "campaign_id": campaign_id,
                "action": action,
                "status": status,
                "message": message,
                "lead_id": lead_id,
                "error_message": error_message
            }
            
            response = self.session.post(
                f"{self.backend_url}/campaigns/{campaign_id}/progress",
                json=payload,
                headers=headers,
                timeout=5
            )
            
            if response.status_code == 200:
                logger.debug(f"Logged event: {action} for campaign {campaign_id}")
                return True
            else:
                logger.warning(f"Failed to log event: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.warning(f"Error logging event to backend: {str(e)}")
            # Don't fail automation on logging errors
            return False
    
    def close(self):
        """Close session."""
        self.session.close()


# Helper functions
def log_browser_started(campaign_id: int, api_key: Optional[str] = None) -> bool:
    """Log browser startup."""
    logger = WorkerLogger(api_key=api_key)
    result = logger.log_event(campaign_id, "browser_started", "success", "Browser launched")
    logger.close()
    return result


def log_profile_visited(campaign_id: int, profile_url: str, api_key: Optional[str] = None, lead_id: Optional[int] = None) -> bool:
    """Log profile visit."""
    logger = WorkerLogger(api_key=api_key)
    result = logger.log_event(campaign_id, "profile_visited", "success", f"Visited {profile_url}", lead_id=lead_id)
    logger.close()
    return result


def log_post_liked(campaign_id: int, api_key: Optional[str] = None, lead_id: Optional[int] = None) -> bool:
    """Log post like."""
    logger = WorkerLogger(api_key=api_key)
    result = logger.log_event(campaign_id, "post_liked", "success", "Liked post", lead_id=lead_id)
    logger.close()
    return result


def log_comment_posted(campaign_id: int, comment_text: str = "", api_key: Optional[str] = None, lead_id: Optional[int] = None) -> bool:
    """Log comment posting."""
    logger = WorkerLogger(api_key=api_key)
    result = logger.log_event(campaign_id, "post_commented", "success", f"Posted comment: {comment_text[:50]}", lead_id=lead_id)
    logger.close()
    return result


def log_connection_sent(campaign_id: int, profile_url: str = "", api_key: Optional[str] = None, lead_id: Optional[int] = None) -> bool:
    """Log connection request."""
    logger = WorkerLogger(api_key=api_key)
    result = logger.log_event(campaign_id, "connection_sent", "success", f"Sent connection to {profile_url}", lead_id=lead_id)
    logger.close()
    return result


def log_campaign_completed(campaign_id: int, summary: str = "", api_key: Optional[str] = None) -> bool:
    """Log campaign completion."""
    logger = WorkerLogger(api_key=api_key)
    result = logger.log_event(campaign_id, "campaign_completed", "success", f"Campaign completed. {summary}")
    logger.close()
    return result


def log_error(campaign_id: int, action: str, error: str, api_key: Optional[str] = None, lead_id: Optional[int] = None) -> bool:
    """Log error."""
    logger = WorkerLogger(api_key=api_key)
    result = logger.log_event(campaign_id, action, "failed", f"Error in {action}", error_message=error, lead_id=lead_id)
    logger.close()
    return result
