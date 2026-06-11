"""Browser execution manager used by the remote browser gateway service."""

import logging
import os

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright
from sqlalchemy.orm import Session

from app.models import LinkedInAccount, Proxy
from app.services.linkedin_service import random_locale, random_timezone, random_user_agent

logger = logging.getLogger(__name__)


class BrowserGatewayManager:
    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _session_path(account_id: int) -> str:
        base = "/sessions" if os.path.exists("/sessions") else "./sessions"
        session_dir = os.path.join(base, f"account_{account_id}")
        os.makedirs(session_dir, exist_ok=True)
        return os.path.join(session_dir, "session.json")

    @staticmethod
    def _proxy_config(proxy: Proxy | None) -> dict | None:
        if not proxy:
            return None
        cfg = {"server": f"http://{proxy.host}:{proxy.port}"}
        if proxy.username:
            cfg["username"] = proxy.username
        if proxy.password:
            cfg["password"] = proxy.password
        return cfg

    @staticmethod
    def _is_expired(page) -> bool:
        url = (page.url or "").lower()
        return "linkedin.com/login" in url or "checkpoint" in url

    def execute_action(self, account_id: int, action: str, target: str | None, campaign_id: int | None) -> dict:
        account = self.db.query(LinkedInAccount).filter(LinkedInAccount.id == account_id).first()
        if not account:
            return {"success": False, "reason": "account_not_found", "account_id": account_id, "action": action}

        session_path = account.session_path or self._session_path(account_id)
        if not os.path.exists(session_path):
            account.status = "expired"
            self.db.commit()
            return {"success": False, "reason": "session_expired", "account_id": account_id, "action": action}

        proxy = None
        if account.proxy_id:
            proxy = self.db.query(Proxy).filter(Proxy.id == account.proxy_id).first()
            if proxy and (proxy.status or "").lower() != "active":
                return {"success": False, "reason": "proxy_inactive", "account_id": account_id, "action": action}

        proxy_cfg = self._proxy_config(proxy)

        logger.info(
            "browser_launch account_id=%s campaign_id=%s action=%s",
            account_id,
            campaign_id,
            action,
        )
        logger.info(
            "proxy_used account_id=%s proxy_id=%s proxy_host=%s",
            account_id,
            getattr(proxy, "id", None),
            getattr(proxy, "host", None),
        )
        logger.info("session_loaded account_id=%s session_path=%s", account_id, session_path)

        try:
            with sync_playwright() as p:
                launch_kwargs = {
                    "headless": True,
                    "args": [
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                        "--disable-blink-features=AutomationControlled",
                    ],
                }
                if proxy_cfg:
                    launch_kwargs["proxy"] = proxy_cfg

                browser = p.chromium.launch(**launch_kwargs)
                context = browser.new_context(
                    storage_state=session_path,
                    user_agent=random_user_agent(),
                    locale=random_locale(),
                    timezone_id=random_timezone(),
                    ignore_https_errors=True,
                )
                page = context.new_page()
                page.route(
                    "**/*",
                    lambda route: route.abort()
                    if route.request.resource_type in ["image", "media", "font"]
                    else route.continue_(),
                )

                goto_target = target or "https://www.linkedin.com/feed"
                page.goto(goto_target, wait_until="domcontentloaded", timeout=60000)

                if self._is_expired(page):
                    context.close()
                    browser.close()
                    account.status = "expired"
                    self.db.commit()
                    return {
                        "success": False,
                        "reason": "session_expired",
                        "account_id": account_id,
                        "action": action,
                    }

                # Minimal, safe action execution primitives.
                if action == "visit":
                    page.wait_for_timeout(1200)
                elif action == "connect":
                    try:
                        page.locator('button:has-text("Connect")').first.click(timeout=6000)
                    except Exception:
                        pass
                elif action == "message":
                    try:
                        page.locator('button:has-text("Message")').first.click(timeout=6000)
                    except Exception:
                        pass
                elif action == "like":
                    try:
                        page.locator('button[aria-label*="Like"]').first.click(timeout=6000)
                    except Exception:
                        pass
                elif action == "comment":
                    try:
                        page.locator('button[aria-label*="Comment"]').first.click(timeout=6000)
                    except Exception:
                        pass

                context.storage_state(path=session_path)
                context.close()
                browser.close()

                logger.info(
                    "action_executed account_id=%s campaign_id=%s action=%s success=true",
                    account_id,
                    campaign_id,
                    action,
                )
                return {
                    "success": True,
                    "reason": "ok",
                    "action": action,
                    "account_id": account_id,
                    "campaign_id": campaign_id,
                }
        except PlaywrightTimeoutError:
            logger.warning("action_executed account_id=%s action=%s success=false reason=timeout", account_id, action)
            return {"success": False, "reason": "timeout", "action": action, "account_id": account_id}
        except Exception as exc:
            logger.exception("action_executed account_id=%s action=%s success=false", account_id, action)
            return {
                "success": False,
                "reason": "execution_error",
                "detail": str(exc),
                "action": action,
                "account_id": account_id,
            }
