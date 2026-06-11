"""Proxy health check utilities."""

import logging

import requests

logger = logging.getLogger(__name__)


def test_proxy(proxy) -> bool:
    """Return True when proxy can successfully reach api.ipify.org."""
    proxy_url = f"http://{proxy.host}:{proxy.port}"
    if proxy.username and proxy.password:
        proxy_url = f"http://{proxy.username}:{proxy.password}@{proxy.host}:{proxy.port}"

    try:
        response = requests.get(
            "https://api.ipify.org",
            proxies={
                "http": proxy_url,
                "https": proxy_url,
            },
            timeout=10,
        )
        ok = response.status_code == 200
        logger.info("Proxy health check proxy_id=%s status=%s", getattr(proxy, "id", "n/a"), "active" if ok else "inactive")
        return ok
    except Exception:
        logger.info("Proxy health check proxy_id=%s status=inactive", getattr(proxy, "id", "n/a"))
        return False
