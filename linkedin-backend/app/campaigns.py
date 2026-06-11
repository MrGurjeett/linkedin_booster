from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text, case, desc
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from typing import List, Optional

from app.database import get_db
from app.models import Campaign, ActivityLog, ActionLog, User, LinkedInAccount
from app.schemas import CampaignCreate
from app.auth import get_current_user, require_auth
from app.queue import queue
from app.services.linkedin_service import validate_linkedin_session

router = APIRouter()


@router.post("/campaigns")
def create_campaign(
    campaign: CampaignCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    db_campaign = Campaign(
        user_id=user.id,
        linkedin_account_id=campaign.linkedin_account_id,
        name=campaign.name,
        type=campaign.type,
        message=campaign.message,
        message_template=campaign.message_template or campaign.message,
        connection_limit=campaign.connection_limit,
        message_limit=campaign.message_limit,
        profile_visit_limit=campaign.profile_visit_limit,
        like_limit=campaign.like_limit,
        comment_limit=campaign.comment_limit,
        delay_seconds=campaign.delay_seconds,
    )
    db.add(db_campaign)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        msg = str(getattr(exc, "orig", exc))
        msg_l = msg.lower()

        if "foreign key" in msg_l and "linkedin_account" in msg_l:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid linkedin_account_id (account not found)",
            )
        if "duplicate key" in msg_l or "unique constraint" in msg_l:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Campaign name already exists",
            )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid campaign data",
        )

    db.refresh(db_campaign)
    return db_campaign


@router.get("/campaigns")
def get_campaigns(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Get campaigns for current user."""
    return (
        db.query(Campaign)
        .filter(Campaign.user_id == user.id)
        .order_by(
            case((Campaign.status == "running", 0), else_=1),
            Campaign.created_at.desc(),
        )
        .all()
    )


@router.get("/campaigns/{campaign_id}/progress")
def get_campaign_progress(
    campaign_id: int,
    db: Session = Depends(get_db),
    _auth=Depends(require_auth),
):
    """Return per-action completed counts vs campaign limits with progress %."""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    sql = text("""
        SELECT
            SUM(CASE WHEN action = 'connection_sent'  THEN 1 ELSE 0 END) AS connections,
            SUM(CASE WHEN action = 'message_sent'     THEN 1 ELSE 0 END) AS messages,
            SUM(CASE WHEN action = 'profile_visited'  THEN 1 ELSE 0 END) AS visits,
            SUM(CASE WHEN action = 'post_liked'       THEN 1 ELSE 0 END) AS likes,
            SUM(CASE WHEN action = 'post_commented'   THEN 1 ELSE 0 END) AS comments
        FROM activity_logs
        WHERE campaign_id = :cid
    """)
    row = db.execute(sql, {"cid": campaign_id}).fetchone()

    def _pct(done: int, limit: int) -> float:
        if not limit:
            return 0.0
        return round(min(done / limit * 100, 100), 1)

    done = {
        "connections": int(row.connections or 0),
        "messages":    int(row.messages    or 0),
        "visits":      int(row.visits      or 0),
        "likes":       int(row.likes       or 0),
        "comments":    int(row.comments    or 0),
    }
    limits = {
        "connections": campaign.connection_limit   or 0,
        "messages":    campaign.message_limit       or 0,
        "visits":      campaign.profile_visit_limit or 0,
        "likes":       campaign.like_limit          or 0,
        "comments":    campaign.comment_limit       or 0,
    }
    return {
        "campaign_id":   campaign_id,
        "campaign_name": campaign.name,
        "campaign_type": campaign.type,
        "progress": {
            k: {
                "completed": done[k],
                "limit":     limits[k],
                "pct":       _pct(done[k], limits[k]),
            }
            for k in done
        },
    }


@router.post("/campaigns/{campaign_id}/progress")
def log_campaign_progress(
    campaign_id: int,
    data: dict,
    db: Session = Depends(get_db),
    _auth=Depends(require_auth),
):
    """Log progress update from worker.
    
    Workers POST updates to this endpoint to log activity.
    """
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    
    action_log = ActionLog(
        campaign_id=campaign_id,
        lead_id=data.get("lead_id"),
        action=data.get("action", ""),
        status=data.get("status", "success"),
        error_message=data.get("error_message")
    )
    db.add(action_log)
    db.commit()
    db.refresh(action_log)
    
    return {
        "message": "Progress logged successfully",
        "log_id": action_log.id,
        "action": action_log.action,
        "status": action_log.status
    }


@router.get("/campaigns/{campaign_id}/logs")
def get_campaign_logs(
    campaign_id: int,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
    _auth=Depends(require_auth),
):
    """Get recent activity logs for a campaign."""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    
    logs = (
        db.query(ActionLog)
        .filter(ActionLog.campaign_id == campaign_id)
        .order_by(desc(ActionLog.created_at))
        .limit(limit)
        .offset(offset)
        .all()
    )
    
    return {
        "campaign_id": campaign_id,
        "total_logs": db.query(ActionLog).filter(ActionLog.campaign_id == campaign_id).count(),
        "limit": limit,
        "offset": offset,
        "logs": [
            {
                "id": log.id,
                "action": log.action,
                "status": log.status,
                "lead_id": log.lead_id,
                "error_message": log.error_message,
                "created_at": log.created_at.isoformat() if log.created_at else None
            }
            for log in logs
        ]
    }


@router.get("/campaigns/current-stats")
def get_current_campaign_stats(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    # Prefer a running campaign; fall back to most recent stopped/completed
    campaign = (
        db.query(Campaign)
        .filter(Campaign.status == "running")
        .order_by(Campaign.id.desc())
        .first()
    )
    if not campaign:
        # No running campaign — fall back to the most recent campaign regardless of status
        campaign = (
            db.query(Campaign)
            .order_by(Campaign.id.desc())
            .first()
        )
    if not campaign:
        return {
            "campaign_id": None, "campaign_name": None, "campaign_status": None,
            "campaign_type": None,
            "connections": 0, "messages": 0, "replies": 0,
            "visits": 0, "likes": 0, "comments": 0,
        }
    sql = text("""
        SELECT
            SUM(CASE WHEN action = 'connection_sent'  THEN 1 ELSE 0 END) AS connections,
            SUM(CASE WHEN action = 'message_sent'     THEN 1 ELSE 0 END) AS messages,
            SUM(CASE WHEN action = 'reply_received'   THEN 1 ELSE 0 END) AS replies,
            SUM(CASE WHEN action = 'profile_visited'  THEN 1 ELSE 0 END) AS visits,
            SUM(CASE WHEN action = 'post_liked'       THEN 1 ELSE 0 END) AS likes,
            SUM(CASE WHEN action = 'post_commented'   THEN 1 ELSE 0 END) AS comments
        FROM activity_logs
        WHERE campaign_id = :campaign_id
    """)
    row = db.execute(sql, {"campaign_id": campaign.id}).fetchone()
    return {
        "campaign_id":     campaign.id,
        "campaign_name":   campaign.name,
        "campaign_status": campaign.status,
        "campaign_type":   campaign.type,
        "connections": int(row.connections or 0),
        "messages":    int(row.messages    or 0),
        "replies":     int(row.replies     or 0),
        "visits":      int(row.visits      or 0),
        "likes":       int(row.likes       or 0),
        "comments":    int(row.comments    or 0),
    }


@router.get("/campaigns/type-stats")
def get_campaign_type_stats(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    sql = text("""
        SELECT
            c.type,
            SUM(CASE WHEN l.action = 'connection_sent'  THEN 1 ELSE 0 END) AS connections,
            SUM(CASE WHEN l.action = 'message_sent'     THEN 1 ELSE 0 END) AS messages,
            SUM(CASE WHEN l.action = 'reply_received'   THEN 1 ELSE 0 END) AS replies,
            SUM(CASE WHEN l.action = 'profile_visited'  THEN 1 ELSE 0 END) AS visits,
            SUM(CASE WHEN l.action = 'post_liked'       THEN 1 ELSE 0 END) AS likes,
            SUM(CASE WHEN l.action = 'post_commented'   THEN 1 ELSE 0 END) AS comments
        FROM activity_logs l
        JOIN campaigns c ON l.campaign_id = c.id
        GROUP BY c.type
    """)
    rows = db.execute(sql).fetchall()
    return [
        {
            "type":        row.type,
            "connections": int(row.connections or 0),
            "messages":    int(row.messages    or 0),
            "replies":     int(row.replies     or 0),
            "visits":      int(row.visits      or 0),
            "likes":       int(row.likes       or 0),
            "comments":    int(row.comments    or 0),
        }
        for row in rows
    ]


@router.post("/campaigns/{campaign_id}/start")
def start_campaign(
    campaign_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.status == "running":
        raise HTTPException(status_code=400, detail="Campaign is already running")

    if campaign.linkedin_account_id:
        linkedin_account = db.query(LinkedInAccount).filter(
            LinkedInAccount.id == campaign.linkedin_account_id,
            LinkedInAccount.user_id == user.id,
        ).first()
        if not linkedin_account:
            raise HTTPException(status_code=404, detail="LinkedIn account not found for campaign")

        if not linkedin_account.session_path or not validate_linkedin_session(linkedin_account.session_path):
            linkedin_account.status = "expired"
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="LinkedIn session expired. Please reconnect your account.",
            )

        linkedin_account.status = "connected"
        db.commit()

    campaign.status = "running"
    db.commit()

    from app.jobs.campaign_jobs import run_campaign
    job = queue.enqueue(run_campaign, campaign.id)

    campaign.task_id = job.id
    db.commit()

    return {
        "status": "queued",
        "campaign_id": campaign_id,
        "job_id": job.id,
        "message": f"Campaign '{campaign.name}' started",
    }


@router.post("/campaigns/{campaign_id}/stop")
def stop_campaign(
    campaign_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.status != "running":
        raise HTTPException(status_code=400, detail="Campaign is not running")

    if campaign.task_id:
        from rq.job import Job as RQJob
        try:
            rq_job = RQJob.fetch(campaign.task_id, connection=queue.connection)
            rq_job.cancel()
        except Exception:
            pass  # job may have already finished

    campaign.status = "stopped"
    db.commit()

    return {"message": f"Campaign '{campaign.name}' stopped"}


@router.post("/campaigns/{campaign_id}/resume")
def resume_campaign(
    campaign_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.status == "running":
        raise HTTPException(status_code=400, detail="Campaign is already running")

    campaign.status = "running"
    db.commit()

    from app.jobs.campaign_jobs import run_campaign
    job = queue.enqueue(run_campaign, campaign.id)

    campaign.task_id = job.id
    db.commit()

    return {"message": f"Campaign '{campaign.name}' resumed"}


@router.delete("/campaigns/{campaign_id}")
def delete_campaign(
    campaign_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.status == "running":
        raise HTTPException(status_code=400, detail="Cannot delete a running campaign")

    db.delete(campaign)
    db.commit()

    return {"message": f"Campaign '{campaign.name}' deleted"}


@router.get("/campaigns/{campaign_id}/stats")
def get_campaign_stats(
    campaign_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    def _count(action: str) -> int:
        return (
            db.query(ActivityLog)
            .filter(ActivityLog.campaign_id == campaign_id, ActivityLog.action == action)
            .count()
        )

    return {
        "connections": _count("connection_sent"),
        "messages":    _count("message_sent"),
        "replies":     _count("reply_received"),
        "visits":      _count("profile_visited"),
        "likes":       _count("post_liked"),
        "comments":    _count("post_commented"),
    }


