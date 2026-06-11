"""
Remote browser login session management

This module provides session management for the remote browser login flow:
1. Start a new session → returns session_token
2. Connect via WebSocket with session_token
3. WebSocket handler communicates with VNC/browser
4. On success, session is stored in DB and associated with account
"""

from fastapi import APIRouter, Depends, HTTPException, status, WebSocket
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
import logging
import asyncio

from app.database import get_db
from app.core.permissions import get_current_user
from app.services.browser_gateway import check_session_validity, create_browser_session_token
from app.models.user import User
from app.models.account import Account
from app.models.linkedin_account import LinkedInAccount

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/browser", tags=["browser"])

# In-memory session storage (in production, use Redis)
_sessions: dict[str, dict] = {}

# Session timeout: 5 minutes
SESSION_TIMEOUT_MINUTES = 5


def _resolve_linkedin_account(
    *,
    db: Session,
    current_user: User,
    account_id: int,
) -> LinkedInAccount:
    """Resolve an incoming account_id to a LinkedInAccount.

    Backward compatibility:
    - If account_id is already a LinkedInAccount ID, use it.
    - Else treat it as a legacy Account ID (from `/accounts`), and map by email.
      If no LinkedInAccount exists for the user+email, create one.
    """

    linkedin_account = (
        db.query(LinkedInAccount)
        .filter(
            LinkedInAccount.id == account_id,
            LinkedInAccount.user_id == current_user.id,
        )
        .first()
    )
    if linkedin_account:
        return linkedin_account

    legacy = db.query(Account).filter(Account.id == account_id).first()
    if not legacy:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")

    linkedin_account = (
        db.query(LinkedInAccount)
        .filter(
            LinkedInAccount.user_id == current_user.id,
            LinkedInAccount.email == legacy.email,
        )
        .first()
    )
    if linkedin_account:
        return linkedin_account

    linkedin_account = LinkedInAccount(
        user_id=current_user.id,
        email=legacy.email,
        linkedin_email=legacy.email,
        status="verification_required",
    )
    db.add(linkedin_account)
    db.commit()
    db.refresh(linkedin_account)
    return linkedin_account


@router.post("/start-login")
async def start_browser_login(
    payload: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Start a remote browser login session.

    This endpoint returns a signed session token for the browser-gateway WebSocket.
    The frontend should connect to the gateway via nginx at `/api/ws/browser/{token}`.
    """

    account_id = payload.get("account_id")
    if not account_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="account_id is required",
        )

    account = _resolve_linkedin_account(
        db=db,
        current_user=current_user,
        account_id=int(account_id),
    )

    session_token = create_browser_session_token(account_id=account.id, user_id=current_user.id)

    # Optional in-memory status tracking for polling endpoints.
    _sessions[session_token] = {
        "account_id": account.id,
        "user_id": current_user.id,
        "email": account.linkedin_email or account.email,
        "created_at": datetime.now(timezone.utc),
        "expires_at": datetime.now(timezone.utc) + timedelta(minutes=SESSION_TIMEOUT_MINUTES),
        "status": "initialized",
        "vnc_url": None,
        "display": None,
    }

    logger.info(f"[start_browser_login] Created gateway token for linkedin_account_id={account.id}")

    return {
        "session_token": session_token,
        "account_id": account.id,
        "expires_in": SESSION_TIMEOUT_MINUTES * 60,
    }


@router.post("/check-session")
async def check_session(
    payload: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Check if a saved LinkedIn session is still valid.
    
    Opens a headless browser, loads the saved session, and navigates to the feed
    to verify authentication status.
    
    Request:
        {
            "account_id": 123
        }
        
    Response:
        {
            "ok": bool,
            "valid": bool,          # Session is valid (user still logged in)
            "expired": bool,        # Session has expired
            "detail": str,
            "status": str,          # "connected", "session_expired", or "error"
            "last_checked": str     # ISO timestamp
        }
    """
    account_id = payload.get("account_id")
    
    if not account_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="account_id is required"
        )
    
    account = _resolve_linkedin_account(
        db=db,
        current_user=current_user,
        account_id=int(account_id),
    )

    resolved_account_id = account.id
    
    # Check session validity
    result = await asyncio.to_thread(
        check_session_validity,
        resolved_account_id,
        current_user.id
    )
    
    # Determine status based on result
    if result.get("valid"):
        status_value = "connected"
    elif result.get("expired"):
        status_value = "session_expired"
    else:
        status_value = "error"
    
    logger.info(f"[check-session] account_id={account_id}, valid={result.get('valid')}, expired={result.get('expired')}")
    
    return {
        "ok": result.get("ok"),
        "valid": result.get("valid"),
        "expired": result.get("expired"),
        "detail": result.get("detail"),
        "status": status_value,
        "last_checked": datetime.now(timezone.utc).isoformat()
    }


@router.get("/status/{session_token}")
async def get_login_status(
    session_token: str,
    current_user: User = Depends(get_current_user),
):
    """Get the status of an ongoing login session."""
    session = _sessions.get(session_token)
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found or expired"
        )
    
    # Check expiration
    if datetime.now(timezone.utc) > session["expires_at"]:
        del _sessions[session_token]
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired"
        )
    
    return {
        "status": session["status"],
        "message": f"Session status: {session['status']}",
        "logged_in": session["status"] == "login_success",
    }


@router.post("/complete-login")
async def complete_browser_login(
    payload: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Complete a browser login session and store the session file.
    
    Called by the automation gateway after successful LinkedIn login.
    """
    session_token = payload.get("session_token")
    account_id = payload.get("account_id")
    
    if not session_token or not account_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="session_token and account_id are required"
        )
    
    session = _sessions.get(session_token)
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    
    # Verify session belongs to current user and account
    if session["user_id"] != current_user.id or session["account_id"] != account_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Session does not belong to current user"
        )
    
    # Mark as connected (gateway writes session to disk and may update status separately).
    account = db.query(LinkedInAccount).filter(
        LinkedInAccount.id == account_id,
        LinkedInAccount.user_id == current_user.id,
    ).first()
    if account:
        account.status = "connected"
        account.updated_at = datetime.now(timezone.utc)
        db.commit()
    
    # Clean up session
    del _sessions[session_token]
    
    logger.info(f"[complete_browser_login] Completed login for account {account_id}")
    
    return {
        "success": True,
        "message": "Login completed successfully",
        "session_path": f"/sessions/{account_id}/linkedin_session.json",
    }


@router.post("/cancel/{session_token}")
async def cancel_browser_login(
    session_token: str,
    current_user: User = Depends(get_current_user),
):
    """Cancel an ongoing browser login session."""
    session = _sessions.get(session_token)
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    
    if session["user_id"] != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot cancel session created by another user"
        )
    
    del _sessions[session_token]
    
    logger.info(f"[cancel_browser_login] Cancelled session {session_token}")
    
    return {
        "success": True,
        "message": "Session cancelled"
    }


@router.get("/available")
async def get_available_browsers(
    current_user: User = Depends(get_current_user),
):
    """Get list of available remote browser instances."""
    # This would connect to the automation gateway to get available browsers
    # For now, return a simple response
    return {
        "browsers": [
            {
                "id": "browser-1",
                "status": "ready",
                "display": ":1",
                "vnc_url": "http://localhost:6080/vnc.html?path=?encrypt&autoconnect=1",
            }
        ]
    }


@router.post("/vnc-url")
async def get_vnc_url(
    payload: dict,
    current_user: User = Depends(get_current_user),
):
    """Get the VNC URL for a display."""
    display = payload.get("display")
    
    if not display:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="display is required"
        )
    
    # Return VNC URL for the display
    # In production, construct this based on your VNC server configuration
    vnc_url = f"http://localhost:6080/vnc.html?display={display}&autoconnect=1"
    
    return {
        "vnc_url": vnc_url,
        "display": display,
    }


def cleanup_expired_sessions():
    """Remove expired sessions (call periodically)."""
    now = datetime.now(timezone.utc)
    expired = [
        token for token, session in _sessions.items()
        if now > session["expires_at"]
    ]
    for token in expired:
        del _sessions[token]
        logger.info(f"[cleanup_expired_sessions] Cleaned up expired session {token}")


@router.websocket("/ws/gateway/{session_token}")
async def websocket_browser_gateway(websocket: WebSocket, session_token: str):
    """Deprecated WebSocket endpoint.

    Use the dedicated browser-gateway service via nginx:
    `/api/ws/browser/{session_token}`.

    This endpoint is kept only for backward compatibility and will return an error.
    """

    await websocket.accept()
    try:
        await websocket.send_json(
            {
                "event": "error",
                "message": "Deprecated WebSocket endpoint. Use /api/ws/browser/{token}.",
            }
        )
    finally:
        try:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        except Exception:
            pass
