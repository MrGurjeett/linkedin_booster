from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, cast, Date, text

from app.database import get_db
from app.models import ActivityLog, Campaign
from app.auth import get_current_user, verify_worker
from app.schemas import ActivityLogCreate

router = APIRouter()


def _check_and_complete_campaign(campaign_id: int, db: Session) -> None:
    """Set campaign status to 'completed' when all active action limits are reached."""
    if not campaign_id:
        return
    campaign = db.query(Campaign).filter(
        Campaign.id == campaign_id,
        Campaign.status == "running",
    ).first()
    if not campaign:
        return

    sql = text("""
        SELECT
            SUM(CASE WHEN action = 'connection_sent' THEN 1 ELSE 0 END) AS connections,
            SUM(CASE WHEN action = 'message_sent'    THEN 1 ELSE 0 END) AS messages,
            SUM(CASE WHEN action = 'profile_visited' THEN 1 ELSE 0 END) AS visits,
            SUM(CASE WHEN action = 'post_liked'      THEN 1 ELSE 0 END) AS likes,
            SUM(CASE WHEN action = 'post_commented'  THEN 1 ELSE 0 END) AS comments
        FROM activity_logs WHERE campaign_id = :cid
    """)
    row = db.execute(sql, {"cid": campaign_id}).fetchone()

    checks = [
        (int(row.connections or 0), campaign.connection_limit    or 0),
        (int(row.messages    or 0), campaign.message_limit       or 0),
        (int(row.visits      or 0), campaign.profile_visit_limit or 0),
        (int(row.likes       or 0), campaign.like_limit          or 0),
        (int(row.comments    or 0), campaign.comment_limit       or 0),
    ]

    # Only consider actions with a non-zero limit; at least one must be active
    active = [(done, lim) for done, lim in checks if lim > 0]
    if not active:
        return

    if all(done >= lim for done, lim in active):
        campaign.status = "completed"
        db.commit()


@router.post("/logs", status_code=201)
def create_log(entry: ActivityLogCreate, db: Session = Depends(get_db), _=Depends(verify_worker)):
    """
    Internal endpoint — called by automation scripts to log activity.
    
    AUTO-RESOLVES account_id from campaign to ensure data consistency.
    Raises 400 if campaign missing linkedin_account_id.
    """
    # Fetch campaign to resolve account_id
    campaign = db.query(Campaign).filter(Campaign.id == entry.campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=400, detail=f"Campaign {entry.campaign_id} not found")
    
    if not campaign.linkedin_account_id:
        raise HTTPException(
            status_code=400,
            detail=f"Campaign {entry.campaign_id} has no linked LinkedIn account",
        )
    
    account_id = campaign.linkedin_account_id
    
    # Create log with resolved account_id
    row = ActivityLog(
        campaign_id=entry.campaign_id,
        account_id=account_id,
        action=entry.action,
        target=entry.target,
        status=entry.status,
    )
    db.add(row)
    db.commit()
    _check_and_complete_campaign(entry.campaign_id, db)
    return {"ok": True}


@router.get("/logs")
def get_logs(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    rows = (
        db.query(ActivityLog, Campaign.name)
        .outerjoin(Campaign, ActivityLog.campaign_id == Campaign.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": log.id,
            "campaign_id": log.campaign_id,
            "campaign": campaign_name or f"Campaign #{log.campaign_id}",
            "action": log.action,
            "target": log.target,
            "status": log.status,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log, campaign_name in rows
    ]


@router.get("/logs/daily-count")
def get_daily_count(
    action_type: str = Query(...),
    date: str = Query(...),
    db: Session = Depends(get_db),
    _=Depends(verify_worker),
):
    """Return how many logs of action_type exist for a given date (YYYY-MM-DD).
    Requires worker API key — called internally by automation scripts."""
    count = (
        db.query(func.count(ActivityLog.id))
        .filter(
            ActivityLog.action == action_type,
            cast(ActivityLog.created_at, Date) == date,
        )
        .scalar()
    ) or 0
    return {"count": count}

