"""Shared Playwright browser manager for worker-side browser/context reuse."""

import atexit
import logging
from typing import Optional

from playwright.sync_api import sync_playwright

logger = logging.getLogger(__name__)


class BrowserManager:
    """
    Keep one browser per proxy configuration inside the worker process.

    Backward compatibility: `_browser` remains for the default non-proxy browser.
    """

    _playwright = None
    _browser = None
    _browsers: dict[str, object] = {}

    @classmethod
    def _proxy_key(cls, proxy_settings: Optional[dict]) -> str:
        if not proxy_settings:
            return "default"
        server = proxy_settings.get("server") or "default"
        username = proxy_settings.get("username") or ""
        return f"{server}|{username}"

    @classmethod
    def get_browser(cls, proxy_settings: Optional[dict] = None):
        key = cls._proxy_key(proxy_settings)
        if key in cls._browsers:
            return cls._browsers[key]

        if cls._playwright is None:
            cls._playwright = sync_playwright().start()

        launch_kwargs = {
            "headless": True,
            "args": [
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-blink-features=AutomationControlled",
            ],
        }
        if proxy_settings:
            launch_kwargs["proxy"] = proxy_settings
            logger.info(
                "Launching browser with proxy host=%s",
                (proxy_settings.get("server") or "").replace("http://", ""),
            )

        browser = cls._playwright.chromium.launch(**launch_kwargs)
        cls._browsers[key] = browser
        if key == "default":
            cls._browser = browser
        return browser

    @classmethod
    def close_all(cls) -> None:
        for browser in cls._browsers.values():
            try:
                browser.close()
            except Exception:
                pass
        cls._browsers.clear()
        cls._browser = None
        if cls._playwright is not None:
            try:
                cls._playwright.stop()
            except Exception:
                pass
            cls._playwright = None


atexit.register(BrowserManager.close_all)
