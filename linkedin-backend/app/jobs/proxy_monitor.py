"""Background proxy health monitor."""

import logging
import time

from app.database import SessionLocal
from app.models import Proxy
from app.services.proxy_health import test_proxy

logger = logging.getLogger(__name__)


def run_proxy_monitor_once() -> None:
    db = SessionLocal()
    try:
        proxies = db.query(Proxy).all()
        for proxy in proxies:
            is_ok = test_proxy(proxy)
            proxy.status = "active" if is_ok else "inactive"
            logger.info("Proxy health check proxy_id=%s status=%s", proxy.id, proxy.status)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Proxy monitor cycle failed")
    finally:
        db.close()


def run_proxy_monitor_loop() -> None:
    logger.info("Proxy monitor started")
    while True:
        run_proxy_monitor_once()
        time.sleep(600)  # every 10 minutes


if __name__ == "__main__":
    run_proxy_monitor_loop()
