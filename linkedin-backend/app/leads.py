from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Lead, ActivityLog, Campaign
from app.schemas import LeadCreate
from app.auth import get_current_user

router = APIRouter()


@router.post("/leads")
def create_lead(
    lead: LeadCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    db_lead = Lead(
        name=lead.name,
        company=lead.company,
        linkedin_url=lead.linkedin_url,
        campaign=lead.campaign,
        campaign_id=lead.campaign_id,
    )
    db.add(db_lead)
    db.commit()
    db.refresh(db_lead)
    return db_lead


@router.get("/leads/activity")
def get_lead_activity(
    lead_name: Optional[str] = Query(default=None),
    linkedin_url: Optional[str] = Query(default=None),
    limit: int = Query(default=5),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    query = db.query(ActivityLog)
    if lead_name:
        query = query.filter(ActivityLog.target.ilike(f"%{lead_name}%"))
    if linkedin_url:
        query = query.filter(ActivityLog.target == linkedin_url)
    logs = query.order_by(ActivityLog.created_at.desc()).limit(limit).all()
    return [
        {
            "action":     log.action,
            "target":     log.target,
            "status":     log.status,
            "created_at": log.created_at,
        }
        for log in logs
    ]


@router.get("/leads")
def get_leads(
    campaign_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    # Build a set of running campaign IDs for sort priority
    running_ids = {
        row.id
        for row in db.query(Campaign.id).filter(Campaign.status == "running").all()
    }

    query = db.query(Lead)
    if campaign_id is not None:
        query = query.filter(Lead.campaign_id == campaign_id)
    leads = sorted(
        query.all(),
        key=lambda l: (
            0 if l.campaign_id in running_ids else 1,
            -(l.created_at.timestamp() if l.created_at else 0),
        ),
    )
    result = []
    for lead in leads:
        last_action = lead.last_action
        last_activity = None
        if lead.linkedin_url:
            last_log = (
                db.query(ActivityLog)
                .filter(ActivityLog.target == lead.linkedin_url)
                .order_by(ActivityLog.created_at.desc())
                .first()
            )
            if last_log:
                if not last_action:
                    last_action = last_log.action
                last_activity = last_log.created_at
        result.append({
            "id":            lead.id,
            "name":          lead.name,
            "company":       lead.company,
            "campaign":      lead.campaign,
            "campaign_id":   lead.campaign_id,
            "linkedin_url":  lead.linkedin_url,
            "status":        lead.status,
            "last_action":   last_action,
            "last_activity": last_activity,
        })
    return result


@router.get("/leads/engagement")
def get_lead_engagement(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Top-5 leads ranked by most recent activity, with per-action counts."""
    sql = text("""
        SELECT
            target,
            SUM(CASE WHEN action = 'connection_sent' THEN 1 ELSE 0 END) AS connections,
            SUM(CASE WHEN action = 'message_sent'    THEN 1 ELSE 0 END) AS messages,
            SUM(CASE WHEN action = 'profile_visited' THEN 1 ELSE 0 END) AS visits,
            SUM(CASE WHEN action = 'post_liked'      THEN 1 ELSE 0 END) AS likes,
            SUM(CASE WHEN action = 'post_commented'  THEN 1 ELSE 0 END) AS comments,
            MAX(created_at) AS last_activity,
            (
                SELECT action FROM activity_logs al2
                WHERE al2.target = al.target
                ORDER BY al2.created_at DESC
                LIMIT 1
            ) AS last_action
        FROM activity_logs al
        GROUP BY target
        ORDER BY MAX(created_at) DESC
        LIMIT 5
    """)
    rows = db.execute(sql).fetchall()
    return [
        {
            "target":        row.target,
            "connections":   int(row.connections or 0),
            "messages":      int(row.messages    or 0),
            "visits":        int(row.visits      or 0),
            "likes":         int(row.likes       or 0),
            "comments":      int(row.comments    or 0),
            "last_activity": row.last_activity.isoformat() if row.last_activity else None,
            "last_action":   row.last_action,
        }
        for row in rows
    ]


@router.get("/leads/latest")
def get_latest_lead_activity(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    sql = text("""
        SELECT
            target,
            SUM(CASE WHEN action = 'connection_sent' THEN 1 ELSE 0 END) AS connected,
            SUM(CASE WHEN action = 'message_sent'    THEN 1 ELSE 0 END) AS messages,
            SUM(CASE WHEN action = 'profile_visited' THEN 1 ELSE 0 END) AS visits,
            SUM(CASE WHEN action = 'post_liked'      THEN 1 ELSE 0 END) AS likes,
            SUM(CASE WHEN action = 'post_commented'  THEN 1 ELSE 0 END) AS comments,
            MAX(created_at) AS last_activity,
            (
                SELECT action FROM activity_logs al2
                WHERE al2.target = al.target
                ORDER BY al2.created_at DESC
                LIMIT 1
            ) AS last_action
        FROM activity_logs al
        GROUP BY target
        ORDER BY MAX(created_at) DESC
        LIMIT 5
    """)
    rows = db.execute(sql).fetchall()
    return [
        {
            "target":        row.target,
            "connected":     int(row.connected or 0),
            "messages":      int(row.messages  or 0),
            "visits":        int(row.visits    or 0),
            "likes":         int(row.likes     or 0),
            "comments":      int(row.comments  or 0),
            "last_activity": row.last_activity.isoformat() if row.last_activity else None,
            "last_action":   row.last_action,
        }
        for row in rows
    ]


@router.get("/leads/search")
def search_lead_activity(
    q: str = Query(default=""),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    sql = text("""
        SELECT
            target,
            SUM(CASE WHEN action = 'connection_sent' THEN 1 ELSE 0 END) AS connected,
            SUM(CASE WHEN action = 'message_sent'    THEN 1 ELSE 0 END) AS messages,
            SUM(CASE WHEN action = 'profile_visited' THEN 1 ELSE 0 END) AS visits,
            SUM(CASE WHEN action = 'post_liked'      THEN 1 ELSE 0 END) AS likes,
            SUM(CASE WHEN action = 'post_commented'  THEN 1 ELSE 0 END) AS comments,
            MAX(created_at) AS last_activity,
            (
                SELECT action FROM activity_logs al2
                WHERE al2.target = al.target
                ORDER BY al2.created_at DESC
                LIMIT 1
            ) AS last_action
        FROM activity_logs al
        WHERE target ILIKE :pattern
        GROUP BY target
        ORDER BY MAX(created_at) DESC
    """)
    rows = db.execute(sql, {"pattern": f"%{q}%"}).fetchall()
    return [
        {
            "target":        row.target,
            "connected":     int(row.connected or 0),
            "messages":      int(row.messages  or 0),
            "visits":        int(row.visits    or 0),
            "likes":         int(row.likes     or 0),
            "comments":      int(row.comments  or 0),
            "last_activity": row.last_activity.isoformat() if row.last_activity else None,
            "last_action":   row.last_action,
        }
        for row in rows
    ]


@router.get("/leads/{lead_id}/activity")
def get_lead_timeline(
    lead_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    logs = (
        db.query(ActivityLog)
        .filter(ActivityLog.target == lead.linkedin_url)
        .order_by(ActivityLog.created_at.asc())
        .all()
    )
    return [
        {
            "action":     log.action,
            "target":     log.target,
            "status":     log.status,
            "created_at": log.created_at,
        }
        for log in logs
    ]


@router.put("/leads/{lead_id}")
def update_lead(
    lead_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if "status" in payload:
        lead.status = payload["status"]
    if "last_action" in payload:
        lead.last_action = payload["last_action"]
    db.commit()
    return {"ok": True}


@router.delete("/leads/{lead_id}")
def delete_lead(
    lead_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    db.delete(lead)
    db.commit()
    return {"message": f"Lead '{lead.name}' deleted"}