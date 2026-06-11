"""Admin safety and limit-management API routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth import get_admin_user, get_current_user
from app.models.user import User
from app.models.automation_limits import AutomationLimits
from app.models.limit_request import LimitRequest
from app.schemas import (
    AutomationLimitsOut,
    AutomationLimitsUpdate,
    LimitRequestCreate,
    LimitRequestOut,
    LimitRequestDecision,
)
from app.services.linkedin_safety import get_usage_24h

router = APIRouter(tags=["admin"])

_DEFAULTS = {
    "profile_visit_limit": 80,
    "like_limit":          30,
    "comment_limit":       10,
    "connection_limit":    15,
    "message_limit":       20,
}


def _get_or_create_limits(db: Session) -> AutomationLimits:
    row = db.query(AutomationLimits).filter(AutomationLimits.id == 1).first()
    if row is None:
        row = AutomationLimits(id=1, **_DEFAULTS)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


@router.get("/limits", response_model=AutomationLimitsOut)
def get_limits(
    db: Session = Depends(get_db),
    _admin: User = Depends(get_admin_user),
):
    """Return the current global daily LinkedIn action limits."""
    return _get_or_create_limits(db)


@router.put("/limits", response_model=AutomationLimitsOut)
def update_limits(
    payload: AutomationLimitsUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(get_admin_user),
):
    """Update the global daily LinkedIn action limits (admin only)."""
    row = _get_or_create_limits(db)
    row.profile_visit_limit = payload.profile_visit_limit
    row.like_limit          = payload.like_limit
    row.comment_limit       = payload.comment_limit
    row.connection_limit    = payload.connection_limit
    row.message_limit       = payload.message_limit
    db.commit()
    db.refresh(row)
    return row


@router.get("/limits/usage/{account_id}")
def get_limits_usage_for_account(
    account_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(get_admin_user),
):
    """Return rolling 24h safety usage for one LinkedIn account."""
    return get_usage_24h(db=db, account_id=account_id)


@router.get("/limits/usage")
def get_limits_usage_global(
    db: Session = Depends(get_db),
    _admin: User = Depends(get_admin_user),
):
    """Return rolling 24h safety usage aggregated across all LinkedIn accounts."""
    return get_usage_24h(db=db, account_id=None)


@router.post("/limits/request", response_model=LimitRequestOut)
def create_limit_request(
    payload: LimitRequestCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Allow users to request a daily limit increase."""
    req = LimitRequest(
        user_id=user.id,
        profile_visit_limit=payload.profile_visit_limit,
        like_limit=payload.like_limit,
        comment_limit=payload.comment_limit,
        connection_limit=payload.connection_limit,
        message_limit=payload.message_limit,
        status="pending",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


@router.get("/limits/requests", response_model=list[LimitRequestOut])
def list_limit_requests(
    db: Session = Depends(get_db),
    _admin: User = Depends(get_admin_user),
):
    """List all user limit increase requests (admin only)."""
    return db.query(LimitRequest).order_by(LimitRequest.created_at.desc()).all()


@router.patch("/limits/requests/{request_id}", response_model=LimitRequestOut)
def decide_limit_request(
    request_id: int,
    payload: LimitRequestDecision,
    db: Session = Depends(get_db),
    _admin: User = Depends(get_admin_user),
):
    """Approve or reject a limit request with optional response message."""
    req = db.query(LimitRequest).filter(LimitRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Limit request not found")

    req.status = "approved" if payload.approve else "rejected"
    if payload.admin_response is not None:
        req.admin_response = payload.admin_response

    db.commit()
    db.refresh(req)
    return req
