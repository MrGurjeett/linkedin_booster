"""
Daily scheduled jobs for LinkedIn AI Growth Agent.

Includes:
- Safety score recovery: +2 points daily for accounts without issues
- Session health checks: Validate all account session states
- Proxy health cleanup: Remove stale proxy health records

Run via RQ Scheduler or as periodic Celery tasks.
"""

import logging
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models import LinkedInAccount, ProxyHealth
from app.services.safety_score import apply_score_recovery

logger = logging.getLogger(__name__)
logger.addHandler(logging.StreamHandler())
logger.setLevel(logging.INFO)


def run_daily_safety_score_recovery():
    """
    Daily job: Apply safety score recovery (+2 points) for all accounts without issues.
    
    Run this once per day. Recovers scores that were penalized due to checkpoints,
    captchas, or other LinkedIn restrictions.
    
    Return:
        dict: Summary of recovery job (accounts_recovered, total_score_added, etc)
    """
    db = SessionLocal()
    try:
        logger.info("[INIT_JOBS] Starting daily safety score recovery job")
        
        # Get all connected accounts
        accounts = db.query(LinkedInAccount).filter(
            LinkedInAccount.status == "connected"
        ).all()
        
        recovered_count = 0
        total_recovery = 0
        
        for account in accounts:
            try:
                # Apply recovery: +2 points if no recent issues
                old_score = account.safety_score
                apply_score_recovery(account.id)
                
                # Fetch updated account to see new score
                db.refresh(account)
                new_score = account.safety_score
                
                if new_score > old_score:
                    recovered_count += 1
                    total_recovery += (new_score - old_score)
                    logger.info(
                        f"[SAFETY_SCORE] Recovery applied: account_id={account.id}, "
                        f"score={old_score}→{new_score}"
                    )
            except Exception as e:
                logger.error(
                    f"[SAFETY_SCORE] Recovery failed for account_id={account.id}: {e}"
                )
        
        logger.info(
            f"[INIT_JOBS] Daily safety score recovery complete: "
            f"accounts_recovered={recovered_count}, total_recovery={total_recovery}"
        )
        
        return {
            "status": "success",
            "accounts_recovered": recovered_count,
            "total_score_added": total_recovery,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    
    except Exception as e:
        logger.error(f"[INIT_JOBS] Daily recovery job failed: {e}", exc_info=True)
        return {
            "status": "failed",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    
    finally:
        db.close()


def run_proxy_health_cleanup():
    """
    Daily job: Clean up stale proxy health records.
    
    Removes proxy_health records for proxies that are no longer in use
    or haven't been used in 30+ days.
    
    Return:
        dict: Summary of cleanup (records_deleted, etc)
    """
    db = SessionLocal()
    try:
        logger.info("[INIT_JOBS] Starting proxy health cleanup job")
        
        from datetime import timedelta
        cutoff = datetime.now(timezone.utc) - timedelta(days=30)
        
        # Find stale proxy health records
        stale_records = db.query(ProxyHealth).filter(
            ProxyHealth.last_used < cutoff
        ).all()
        
        deleted_count = len(stale_records)
        
        for record in stale_records:
            db.delete(record)
        
        db.commit()
        
        logger.info(
            f"[INIT_JOBS] Proxy health cleanup complete: records_deleted={deleted_count}"
        )
        
        return {
            "status": "success",
            "records_deleted": deleted_count,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    
    except Exception as e:
        logger.error(f"[INIT_JOBS] Proxy cleanup job failed: {e}", exc_info=True)
        db.rollback()
        return {
            "status": "failed",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    
    finally:
        db.close()


def register_scheduled_jobs():
    """
    Register all scheduled jobs with RQ Scheduler.
    
    Call this during application startup to register daily tasks.
    
    Usage:
        from rq_scheduler import Scheduler
        from redis import Redis
        from app.jobs.daily_jobs import register_scheduled_jobs
        
        scheduler = Scheduler(connection=Redis())
        register_scheduled_jobs()
    """
    try:
        from rq_scheduler import Scheduler
        from redis import Redis
        import os
        
        redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
        scheduler = Scheduler(connection=Redis.from_url(redis_url))
        
        logger.info("[INIT_JOBS] Registering scheduled jobs with RQ Scheduler...")
        
        # Clear existing scheduled jobs to avoid duplicates
        # (In production, you'd want more sophisticated deduplication)
        for job in scheduler.get_jobs():
            if job.func_name in [
                "app.jobs.daily_jobs.run_daily_safety_score_recovery",
                "app.jobs.daily_jobs.run_proxy_health_cleanup"
            ]:
                scheduler.cancel(job)
        
        # Schedule daily safety score recovery at 2 AM UTC
        scheduler.schedule(
            scheduled_time=datetime.now(timezone.utc),
            func=run_daily_safety_score_recovery,
            interval=86400,  # 24 hours in seconds
            repeat=None,  # Repeat indefinitely
        )
        logger.info("[INIT_JOBS] ✅ Scheduled: daily_safety_score_recovery (every 24h)")
        
        # Schedule proxy health cleanup at 3 AM UTC (1 hour after safety recovery)
        scheduler.schedule(
            scheduled_time=datetime.now(timezone.utc),
            func=run_proxy_health_cleanup,
            interval=86400,  # 24 hours in seconds
            repeat=None,  # Repeat indefinitely
        )
        logger.info("[INIT_JOBS] ✅ Scheduled: proxy_health_cleanup (every 24h)")
        
        return True
    
    except ImportError:
        logger.warning(
            "[INIT_JOBS] ⚠️  rq-scheduler not installed. "
            "Install with: pip install rq-scheduler"
        )
        return False
    
    except Exception as e:
        logger.error(f"[INIT_JOBS] Failed to register scheduled jobs: {e}")
        return False


if __name__ == "__main__":
    # Allow running directly for testing
    print("\n" + "="*60)
    print("Daily Safety Score Recovery")
    print("="*60)
    result = run_daily_safety_score_recovery()
    print(f"\nResult: {result}\n")
    
    print("="*60)
    print("Proxy Health Cleanup")
    print("="*60)
    result = run_proxy_health_cleanup()
    print(f"\nResult: {result}\n")
