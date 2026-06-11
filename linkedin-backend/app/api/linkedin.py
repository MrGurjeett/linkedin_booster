"""LinkedIn account connection endpoints."""

import os

from fastapi import APIRouter, HTTPException, Depends, status, Request
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.auth import get_current_user
from app.models import LinkedInAccount, User, Proxy
from app.schemas import (
    LinkedInAccountConnect,
    LinkedInCookieConnect,
    LinkedInConnectSessionRequest,
    LinkedInConnectSessionResponse,
    RemoteLoginRequest,
    RemoteLoginResponse,
    LinkedInAssignProxy,
    LinkedInAccountOut,
    LinkedInAccountUpdate,
)
from app.services.linkedin_service import (
    connect_linkedin_account as service_connect,
    connect_linkedin_with_cookie,
    build_proxy_settings,
    delete_session_directory,
)
from app.services.browser_gateway import create_browser_session_token

router = APIRouter(prefix="/linkedin", tags=["linkedin"])


@router.post("/connect", response_model=dict)
def connect_linkedin(
    connect_data: LinkedInAccountConnect,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Connect a new LinkedIn account.
    
    Saves the browser session to disk and stores the path in the database.
    The password is NOT stored - only the session.
    """
    try:
        # Create new LinkedIn account record
        linkedin_account = LinkedInAccount(
            user_id=current_user.id,
            email=connect_data.email,
            linkedin_email=connect_data.email,
            proxy=connect_data.proxy,
            status="verification_required"
        )
        db.add(linkedin_account)
        db.flush()  # Get the ID without committing yet
        
        # Connect to LinkedIn and save session
        session_path = service_connect(
            email=connect_data.email,
            password=connect_data.password,
            user_id=current_user.id,
            account_id=linkedin_account.id,
            proxy=connect_data.proxy
        )
        
        # Update record with session path
        linkedin_account.session_path = session_path
        linkedin_account.status = "connected"
        db.commit()
        
        return {
            "message": "LinkedIn connected successfully",
            "account_id": linkedin_account.id,
            "email": linkedin_account.email,
            "status": linkedin_account.status
        }
        
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to connect LinkedIn account: {str(e)}"
        )


@router.post("/connect-session", response_model=LinkedInConnectSessionResponse)
def connect_linkedin_session(
    payload: LinkedInConnectSessionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    request: Request = None,
):
    """Create a temporary browser-gateway login session for an existing LinkedIn account."""
    account = db.query(LinkedInAccount).filter(
        LinkedInAccount.id == payload.account_id,
        LinkedInAccount.user_id == current_user.id,
    ).first()
    if not account:
        raise HTTPException(status_code=404, detail="LinkedIn account not found")

    account.status = "verification_required"
    db.commit()

    session_id = create_browser_session_token(account_id=account.id, user_id=current_user.id)

    # Prefer same-origin WS via nginx to avoid CSP/cross-origin issues.
    host = request.headers.get("host") if request else None
    scheme = request.url.scheme if request else "http"
    ws_scheme = "wss" if scheme == "https" else "ws"
    ws_base = f"{ws_scheme}://{host}/api/ws/browser" if host else os.getenv(
        "BROWSER_GATEWAY_WS_BASE", "wss://boostlink.live/ws/browser"
    )
    return {
        "session_id": session_id,
        "ws_url": f"{ws_base}/{session_id}",
    }


@router.post("/start-remote-login", response_model=RemoteLoginResponse)
def start_remote_login(
    payload: RemoteLoginRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    request: Request = None,
):
    """
    Start a remote LinkedIn login session.
    
    This endpoint creates a new linkedin_accounts record and returns a WebSocket URL
    for the frontend to use for browser-based login.
    
    REQUIREMENT 1: Prevents parallel login sessions for the same account.
    """
    try:
        # REQUIREMENT 1: Check for parallel login sessions
        existing_connecting = db.query(LinkedInAccount).filter(
            LinkedInAccount.user_id == current_user.id,
            LinkedInAccount.linkedin_email == payload.linkedin_email,
            LinkedInAccount.status == "connecting"
        ).first()
        
        if existing_connecting:
            raise HTTPException(
                status_code=409,
                detail="Login already in progress for this account"
            )
        
        # Create new LinkedIn account record
        linkedin_account = LinkedInAccount(
            user_id=current_user.id,
            email=payload.linkedin_email,
            linkedin_email=payload.linkedin_email,
            proxy_id=payload.proxy_id,
            status="connecting"
        )
        db.add(linkedin_account)
        db.commit()
        db.refresh(linkedin_account)
        
        # Create browser session token for WebSocket
        session_id = create_browser_session_token(
            account_id=linkedin_account.id,
            user_id=current_user.id
        )
        host = request.headers.get("host") if request else None
        scheme = request.url.scheme if request else "http"
        ws_scheme = "wss" if scheme == "https" else "ws"
        ws_base = f"{ws_scheme}://{host}/api/ws/browser" if host else os.getenv(
            "BROWSER_GATEWAY_WS_BASE", "wss://boostlink.live/ws/browser"
        )
        
        return {
            "account_id": linkedin_account.id,
            "ws_url": f"{ws_base}/{session_id}",
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start remote login: {str(e)}"
        )


@router.get("/accounts", response_model=List[LinkedInAccountOut])
def list_accounts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List all LinkedIn accounts for the current user.
    """
    accounts = db.query(LinkedInAccount).filter(
        LinkedInAccount.user_id == current_user.id
    ).all()
    return accounts


@router.post("/{account_id}/reconnect", response_model=dict)
def reconnect_linkedin(
    account_id: int,
    connect_data: LinkedInAccountConnect,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Reconnect an existing LinkedIn account via manual login and refresh session cookies."""
    account = db.query(LinkedInAccount).filter(
        LinkedInAccount.id == account_id,
        LinkedInAccount.user_id == current_user.id,
    ).first()

    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="LinkedIn account not found"
        )

    try:
        account.status = "verification_required"
        db.commit()

        session_path = service_connect(
            email=connect_data.email,
            password=connect_data.password,
            user_id=current_user.id,
            account_id=account.id,
            proxy=connect_data.proxy or account.proxy,
        )

        account.email = connect_data.email
        account.proxy = connect_data.proxy if connect_data.proxy is not None else account.proxy
        account.session_path = session_path
        account.status = "connected"
        db.commit()

        return {
            "message": "LinkedIn reconnected successfully",
            "account_id": account.id,
            "email": account.email,
            "status": account.status,
        }
    except HTTPException:
        db.rollback()
        account.status = "error"
        db.commit()
        raise
    except Exception as e:
        db.rollback()
        account.status = "error"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reconnect LinkedIn account: {str(e)}"
        )


@router.get("/accounts/{account_id}", response_model=LinkedInAccountOut)
def get_account(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get a specific LinkedIn account.
    """
    account = db.query(LinkedInAccount).filter(
        LinkedInAccount.id == account_id,
        LinkedInAccount.user_id == current_user.id
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="LinkedIn account not found"
        )
    
    return account


@router.patch("/accounts/{account_id}", response_model=LinkedInAccountOut)
def update_account(
    account_id: int,
    update_data: LinkedInAccountUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update a LinkedIn account (status, proxy).
    """
    account = db.query(LinkedInAccount).filter(
        LinkedInAccount.id == account_id,
        LinkedInAccount.user_id == current_user.id
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="LinkedIn account not found"
        )
    
    if update_data.status:
        account.status = update_data.status
    if update_data.proxy:
        account.proxy = update_data.proxy
    if update_data.proxy_id is not None:
        account.proxy_id = update_data.proxy_id
    
    db.commit()
    return account


@router.delete("/accounts/{account_id}")
def delete_account(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete a LinkedIn account and its session files.
    """
    account = db.query(LinkedInAccount).filter(
        LinkedInAccount.id == account_id,
        LinkedInAccount.user_id == current_user.id
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="LinkedIn account not found"
        )
    
    # Delete session files
    delete_session_directory(current_user.id, account_id)
    
    # Delete database record
    db.delete(account)
    db.commit()
    
    return {
        "message": "LinkedIn account deleted successfully",
        "account_id": account_id
    }


@router.post("/connect-cookie", response_model=dict)
def connect_linkedin_cookie(
    payload: LinkedInCookieConnect,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Connect a LinkedIn account by injecting the li_at cookie and saving storage state."""
    try:
        if payload.proxy_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="proxy_id is required for cookie-based LinkedIn connection",
            )

        proxy_obj = None
        if payload.proxy_id is not None:
            proxy_obj = db.query(Proxy).filter(Proxy.id == payload.proxy_id).first()
            if not proxy_obj:
                raise HTTPException(status_code=404, detail="Proxy not found")

        linkedin_email = payload.linkedin_email or "cookie-session@linkedin.local"
        account = LinkedInAccount(
            user_id=current_user.id,
            email=linkedin_email,
            linkedin_email=linkedin_email,
            proxy_id=payload.proxy_id,
            proxy=(f"{proxy_obj.host}:{proxy_obj.port}" if proxy_obj else None),
            status="verification_required",
        )
        db.add(account)
        db.flush()

        session_path = connect_linkedin_with_cookie(
            li_at=payload.li_at,
            account_id=account.id,
            proxy_settings=build_proxy_settings(proxy_obj),
        )

        account.session_path = session_path
        account.status = "connected"
        db.commit()

        return {
            "message": "LinkedIn connected successfully via cookie",
            "account_id": account.id,
            "email": account.email,
            "status": account.status,
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to connect LinkedIn account via cookie: {str(exc)}",
        )


@router.post("/{account_id}/reconnect-cookie", response_model=dict)
def reconnect_linkedin_cookie(
    account_id: int,
    payload: LinkedInCookieConnect,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Reconnect an existing LinkedIn account by replacing cookie-based session."""
    account = db.query(LinkedInAccount).filter(
        LinkedInAccount.id == account_id,
        LinkedInAccount.user_id == current_user.id,
    ).first()
    if not account:
        raise HTTPException(status_code=404, detail="LinkedIn account not found")

    try:
        proxy_obj = None
        target_proxy_id = payload.proxy_id if payload.proxy_id is not None else account.proxy_id
        if target_proxy_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="proxy_id is required for cookie-based reconnection",
            )
        if target_proxy_id is not None:
            proxy_obj = db.query(Proxy).filter(Proxy.id == target_proxy_id).first()
            if not proxy_obj:
                raise HTTPException(status_code=404, detail="Proxy not found")

        account.status = "verification_required"
        db.commit()

        session_path = connect_linkedin_with_cookie(
            li_at=payload.li_at,
            account_id=account.id,
            proxy_settings=build_proxy_settings(proxy_obj),
        )

        if payload.linkedin_email:
            account.email = payload.linkedin_email
            account.linkedin_email = payload.linkedin_email
        account.proxy_id = target_proxy_id
        account.proxy = (f"{proxy_obj.host}:{proxy_obj.port}" if proxy_obj else account.proxy)
        account.session_path = session_path
        account.status = "connected"
        db.commit()

        return {
            "message": "LinkedIn reconnected successfully via cookie",
            "account_id": account.id,
            "email": account.email,
            "status": account.status,
        }
    except HTTPException:
        db.rollback()
        account.status = "error"
        db.commit()
        raise
    except Exception as exc:
        db.rollback()
        account.status = "error"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reconnect LinkedIn via cookie: {str(exc)}",
        )


@router.patch("/{account_id}/assign-proxy", response_model=LinkedInAccountOut)
def assign_proxy_to_account(
    account_id: int,
    payload: LinkedInAssignProxy,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Assign an existing proxy to a LinkedIn account."""
    account = db.query(LinkedInAccount).filter(
        LinkedInAccount.id == account_id,
        LinkedInAccount.user_id == current_user.id,
    ).first()
    if not account:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LinkedIn account not found")

    proxy_obj = db.query(Proxy).filter(Proxy.id == payload.proxy_id).first()
    if not proxy_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proxy not found")

    account.proxy_id = proxy_obj.id
    account.proxy = f"{proxy_obj.host}:{proxy_obj.port}"
    db.commit()
    db.refresh(account)
    return account
