"""Proxy rotation engine for automatic proxy failover and load balancing."""

import logging
from datetime import datetime, timezone, timedelta

from app.database import SessionLocal
from app.models import Proxy, ProxyHealth, LinkedInAccount

logger = logging.getLogger(__name__)


def _get_or_create_proxy_health(db, proxy_id: int) -> ProxyHealth:
    """Get or create proxy health tracking record."""
    health = db.query(ProxyHealth).filter(ProxyHealth.proxy_id == proxy_id).first()
    if not health:
        health = ProxyHealth(proxy_id=proxy_id)
        db.add(health)
        db.commit()
    return health


def record_proxy_success(proxy_id: int) -> None:
    """
    Record successful proxy usage.
    
    Increments success counter and may improve health status.
    """
    db = SessionLocal()
    try:
        health = _get_or_create_proxy_health(db, proxy_id)
        health.success_count += 1
        health.consecutive_failures = 0
        health.last_used = datetime.now(timezone.utc)
        
        # Improve health status
        if health.health_status == "unhealthy" and health.fail_count < 3:
            health.health_status = "degraded"
        elif health.health_status == "degraded" and health.consecutive_failures == 0:
            health.health_status = "healthy"
        
        db.commit()
        logger.debug(f"[PROXY_ROTATION] Recorded success for proxy_id={proxy_id}, success_count={health.success_count}")
    except Exception as exc:
        logger.exception(f"[PROXY_ROTATION] Failed to record proxy success: {str(exc)}")
    finally:
        db.close()


def record_proxy_failure(proxy_id: int, failure_reason: str = "") -> None:
    """
    Record proxy failure (checkpoint, blocked, timeout, etc.).
    
    Increments failure counter and may degrade health status.
    Marks proxy as unhealthy if failures exceed threshold.
    """
    db = SessionLocal()
    try:
        health = _get_or_create_proxy_health(db, proxy_id)
        health.fail_count += 1
        health.consecutive_failures += 1
        health.last_failure = datetime.now(timezone.utc)
        health.last_used = datetime.now(timezone.utc)
        
        logger.warning(
            f"[PROXY_ROTATION] Proxy failure: proxy_id={proxy_id}, "
            f"fail_count={health.fail_count}, reason={failure_reason}"
        )
        
        # Degrade or mark unhealthy
        if health.fail_count > 5:
            health.health_status = "unhealthy"
            # Mark proxy as blocked in Proxy table
            proxy = db.query(Proxy).filter(Proxy.id == proxy_id).first()
            if proxy:
                proxy.status = "blocked"
                logger.warning(f"[PROXY_ROTATION] Marked proxy as blocked: proxy_id={proxy_id}")
        elif health.fail_count > 2:
            health.health_status = "degraded"
        
        db.commit()
    except Exception as exc:
        logger.exception(f"[PROXY_ROTATION] Failed to record proxy failure: {str(exc)}")
    finally:
        db.close()


def get_proxy_for_account(account_id: int) -> dict | None:
    """
    Get best available proxy for account.
    
    Logic:
    1. Check if account has assigned proxy (and it's healthy)
    2. If assigned proxy is unhealthy → rotate to next healthy proxy
    3. Choose proxy with lowest recent usage
    
    Returns: {'id': int, 'host': str, 'port': int, 'username': str, 'password': str}
    """
    db = SessionLocal()
    try:
        account = db.query(LinkedInAccount).filter(LinkedInAccount.id == account_id).first()
        if not account:
            logger.error(f"[PROXY_ROTATION] Account not found: account_id={account_id}")
            return None
        
        # Check currently assigned proxy
        if account.proxy_id:
            health = db.query(ProxyHealth).filter(ProxyHealth.proxy_id == account.proxy_id).first()
            if health and health.health_status in ("healthy", "degraded"):
                proxy = db.query(Proxy).filter(Proxy.id == account.proxy_id).first()
                if proxy and proxy.status == "active":
                    logger.debug(f"[PROXY_ROTATION] Using assigned proxy: account_id={account_id}, proxy_id={proxy.id}")
                    return {
                        'id': proxy.id,
                        'host': proxy.host,
                        'port': proxy.port,
                        'username': proxy.username,
                        'password': proxy.password,
                    }
        
        # Find next healthy proxy with lowest usage
        healthy_proxies = (
            db.query(Proxy, ProxyHealth)
            .outerjoin(ProxyHealth, Proxy.id == ProxyHealth.proxy_id)
            .filter(Proxy.status == "active")
            .filter(
                (ProxyHealth.health_status.in_(["healthy", "degraded"])) |
                (ProxyHealth.id == None)  # New proxies with no health record
            )
            .order_by(ProxyHealth.last_used.asc())
            .all()
        )
        
        if not healthy_proxies:
            logger.warning(f"[PROXY_ROTATION] No healthy proxies available for account_id={account_id}")
            return None
        
        proxy, health = healthy_proxies[0]
        
        # Update account assignment
        account.proxy_id = proxy.id
        db.commit()
        
        logger.info(
            f"[PROXY_ROTATION] Assigned proxy to account: account_id={account_id}, "
            f"proxy_id={proxy.id}, host={proxy.host}:{proxy.port}, "
            f"health={health.health_status if health else 'new'}"
        )
        
        return {
            'id': proxy.id,
            'host': proxy.host,
            'port': proxy.port,
            'username': proxy.username,
            'password': proxy.password,
        }
    
    except Exception as exc:
        logger.exception(f"[PROXY_ROTATION] Error getting proxy for account: {str(exc)}")
        return None
    finally:
        db.close()


def rotate_proxy_for_account(account_id: int) -> dict | None:
    """
    Force proxy rotation for account (due to failure/checkpoint).
    
    Clears current assignment and gets next healthy proxy.
    """
    db = SessionLocal()
    try:
        account = db.query(LinkedInAccount).filter(LinkedInAccount.id == account_id).first()
        if account:
            old_proxy_id = account.proxy_id
            account.proxy_id = None  # Clear assignment
            db.commit()
            
            if old_proxy_id:
                logger.info(f"[PROXY_ROTATION] Rotating proxy for account: account_id={account_id}, old_proxy_id={old_proxy_id}")
        
        # Get next proxy
        return get_proxy_for_account(account_id)
    
    except Exception as exc:
        logger.exception(f"[PROXY_ROTATION] Error rotating proxy: {str(exc)}")
        return None
    finally:
        db.close()
