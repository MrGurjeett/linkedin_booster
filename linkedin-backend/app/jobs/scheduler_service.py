"""Campaign scheduler service.

Runs continuously and enqueues running campaigns onto the Redis queue.
Designed for deployment as a dedicated container process.
"""

import logging
import time

from rq.job import Job

from app.database import SessionLocal
from app.models import Campaign
from app.queue import queue
from app.jobs.campaign_jobs import run_campaign
from app.utils.randomization import human_delay_seconds

logger = logging.getLogger(__name__)


def _next_action_label(campaign: Campaign) -> str:
    campaign_type = (campaign.type or "").lower()
    if campaign_type == "warmup":
        return "visit"
    if campaign_type == "lead":
        return "connect"
    return "message"


def _has_active_job(task_id: str) -> bool:
    if not task_id:
        return False
    try:
        job = Job.fetch(task_id, connection=queue.connection)
        return job.get_status(refresh=True) in {"queued", "started", "deferred", "scheduled"}
    except Exception:
        return False


def run_scheduler_loop() -> None:
    logger.info("Campaign scheduler started")
    while True:
        db = SessionLocal()
        try:
            campaigns = (
                db.query(Campaign)
                .filter(Campaign.status == "running")
                .order_by(Campaign.id.asc())
                .all()
            )

            for campaign in campaigns:
                if _has_active_job(campaign.task_id):
                    continue

                action_label = _next_action_label(campaign)
                job = queue.enqueue(
                    run_campaign,
                    campaign.id,
                    description=f"campaign:{campaign.id}:{action_label}",
                )
                campaign.task_id = job.id
                db.commit()
                logger.info(
                    "Scheduled campaign job: campaign_id=%s job_id=%s label=campaign:%s:%s",
                    campaign.id,
                    job.id,
                    campaign.id,
                    action_label,
                )
        except Exception:
            logger.exception("Scheduler cycle failed")
            db.rollback()
        finally:
            db.close()

        # Every minute with light jitter to avoid synchronized bursts.
        sleep_seconds = 60 + human_delay_seconds(1, 12)
        time.sleep(sleep_seconds)


if __name__ == "__main__":
    run_scheduler_loop()
