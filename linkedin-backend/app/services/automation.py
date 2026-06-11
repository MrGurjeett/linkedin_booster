import os
import subprocess
import logging
from fastapi import HTTPException, status

from app.database import SessionLocal
from app.models import Campaign, LinkedInAccount
from app.services.linkedin_service import validate_linkedin_session

logger = logging.getLogger(__name__)

_EXPIRED_RECONNECT_MSG = "LinkedIn session expired. Reconnect required."


def start_campaign(campaign_id, campaign_name):

    db = SessionLocal()
    try:
        campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
        if campaign and campaign.linkedin_account_id:
            linkedin_account = db.query(LinkedInAccount).filter(
                LinkedInAccount.id == campaign.linkedin_account_id
            ).first()

            if not linkedin_account or not linkedin_account.session_path:
                if linkedin_account:
                    linkedin_account.status = "expired"
                    db.commit()
                logger.warning("LinkedIn reconnect required for campaign_id=%s", campaign_id)
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="LinkedIn session expired. Please reconnect your account.",
                )

            if not validate_linkedin_session(linkedin_account.session_path):
                linkedin_account.status = "expired"
                db.commit()
                logger.warning("LinkedIn session expired for campaign_id=%s account_id=%s", campaign_id, linkedin_account.id)
                raise RuntimeError(_EXPIRED_RECONNECT_MSG)

            logger.info("LinkedIn session valid for campaign_id=%s account_id=%s", campaign_id, linkedin_account.id)
            linkedin_account.status = "connected"
            db.commit()
    finally:
        db.close()

    command = [
        "python",
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "automation", "scheduler.py"),
        "--campaign-id",
        str(campaign_id),
        "--campaign",
        campaign_name
    ]

    subprocess.Popen(command)

    return {"message": f"Campaign {campaign_name} started"}