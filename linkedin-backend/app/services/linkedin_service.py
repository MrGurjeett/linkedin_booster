"""LinkedIn authentication and session management service."""

import os
import json
import logging
import subprocess
import random
from pathlib import Path
from playwright.sync_api import sync_playwright, BrowserContext, TimeoutError as PlaywrightTimeoutError
from fastapi import HTTPException, status
from app.services.browser_manager import BrowserManager

logger = logging.getLogger(__name__)

# Detect when running inside a Docker/headless environment so we can wrap
# headful Playwright launches with xvfb-run.
_DOCKER_ENV: bool = os.path.exists("/.dockerenv") or os.environ.get("ENV") == "production"


def _xvfb_available() -> bool:
    """Return True if xvfb-run is on PATH."""
    try:
        result = subprocess.run(["which", "xvfb-run"], capture_output=True)
        return result.returncode == 0
    except Exception:
        return False


def get_sessions_dir() -> Path:
    """Get or create the sessions directory."""
    sessions_dir = Path("/sessions") if os.path.exists("/") else Path("./sessions")
    sessions_dir.mkdir(exist_ok=True, parents=True)
    return sessions_dir


def get_account_session_dir(user_id: int, account_id: int) -> Path:
    """Get or create the session directory for a specific account."""
    sessions_dir = get_sessions_dir()
    account_dir = sessions_dir / f"user_{user_id}" / f"linkedin_{account_id}"
    account_dir.mkdir(exist_ok=True, parents=True)
    return account_dir


def get_cookie_session_dir(account_id: int) -> Path:
    """Canonical session directory for cookie-based auth (/sessions/account_<id>/)."""
    sessions_dir = get_sessions_dir()
    account_dir = sessions_dir / f"account_{account_id}"
    account_dir.mkdir(exist_ok=True, parents=True)
    return account_dir


def _resolve_storage_state_file(session_path: str) -> str:
    """Resolve the storage-state file path from either a directory or direct file path."""
    if session_path.endswith(".json"):
        return session_path
    # New cookie flow stores session.json directly under /sessions/account_<id>/
    session_json_path = os.path.join(session_path, "session.json")
    if os.path.exists(session_json_path):
        return session_json_path
    return os.path.join(session_path, "state.json")


def random_user_agent() -> str:
    """Return a realistic desktop user-agent string for account fingerprint isolation."""
    candidates = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_6_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
    ]
    return random.choice(candidates)


def random_locale() -> str:
    candidates = ["en-US", "en-GB", "en-CA", "en-AU"]
    return random.choice(candidates)


def random_timezone() -> str:
    candidates = [
        "America/New_York",
        "America/Chicago",
        "America/Los_Angeles",
        "Europe/London",
        "Europe/Berlin",
        "Asia/Singapore",
    ]
    return random.choice(candidates)


def build_proxy_settings(proxy) -> dict | None:
    """Build Playwright proxy settings from a Proxy model object or None."""
    if not proxy:
        return None

    server = f"http://{proxy.host}:{proxy.port}"
    proxy_settings = {"server": server}
    if proxy.username:
        proxy_settings["username"] = proxy.username
    if proxy.password:
        proxy_settings["password"] = proxy.password
    return proxy_settings


def connect_linkedin_with_cookie(
    li_at: str,
    account_id: int,
    proxy_settings: dict | None = None,
) -> str:
    """
    Authenticate LinkedIn via li_at cookie and persist storage state.

    Returns absolute path to the saved session.json file.
    """
    session_dir = get_cookie_session_dir(account_id)
    session_file = session_dir / "session.json"

    if not li_at or not li_at.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing li_at cookie value",
        )

    try:
        if proxy_settings:
            logger.info(
                "Launching browser with proxy host=%s",
                (proxy_settings.get("server") or "").replace("http://", ""),
            )

        browser = BrowserManager.get_browser(proxy_settings=proxy_settings)
        context = browser.new_context(
            ignore_https_errors=True,
            user_agent=random_user_agent(),
            viewport={"width": 1280, "height": 720},
            locale=random_locale(),
            timezone_id=random_timezone(),
        )

        context.add_cookies([
            {
                "name": "li_at",
                "value": li_at.strip(),
                "domain": ".linkedin.com",
                "path": "/",
                "httpOnly": True,
                "secure": True,
            }
        ])

        page = context.new_page()
        page.goto("https://www.linkedin.com/feed", wait_until="domcontentloaded", timeout=60000)

        current_url = page.url.lower()
        if "linkedin.com/login" in current_url or "checkpoint" in current_url:
            context.close()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="LinkedIn cookie session invalid or verification required",
            )

        try:
            page.wait_for_selector("nav.global-nav", timeout=15000)
        except PlaywrightTimeoutError as exc:
            context.close()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="LinkedIn session verification failed after cookie injection",
            ) from exc

        context.storage_state(path=str(session_file))
        context.close()
        logger.info("LinkedIn cookie session saved for account_id=%s path=%s", account_id, str(session_file))
        return str(session_file)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to connect LinkedIn with cookie: {str(exc)}",
        ) from exc


def _wait_for_manual_login_success(page, timeout_ms: int = 180000) -> None:
    """Wait for manual login by detecting the authenticated global navbar."""
    try:
        page.wait_for_selector("nav.global-nav", timeout=timeout_ms)
    except PlaywrightTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "LinkedIn manual login timed out. "
                "Please complete login/verification in the opened browser and retry."
            ),
        ) from exc


def connect_linkedin_account(
    email: str, 
    password: str, 
    user_id: int, 
    account_id: int,
    proxy: str = None
) -> str:
    """
    Connect to LinkedIn and save the browser session.
    
    Args:
        email: LinkedIn account email
        password: LinkedIn account password (not stored)
        user_id: User ID
        account_id: LinkedIn account ID
        proxy: Optional proxy server URL
        
    Returns:
        session_path: Path to stored session directory
        
    Raises:
        HTTPException: If login fails
    """
    session_dir = get_account_session_dir(user_id, account_id)
    session_path = str(session_dir)
    
    # When running headful inside a Docker/server environment, wrap the whole
    # browser session under Xvfb so Chromium has a virtual display to connect to.
    # In a local dev environment (no Xvfb / no Docker) we skip the wrapper.
    _use_xvfb = _DOCKER_ENV and _xvfb_available()

    if _use_xvfb:
        logger.info("Running LinkedIn manual login under xvfb-run (Docker/server env)")
        return _connect_via_xvfb_subprocess(
            email=email,
            password=password,
            user_id=user_id,
            account_id=account_id,
            proxy=proxy,
        )

    try:
        with sync_playwright() as p:
            # Launch headful browser; proxy optional
            launch_args: dict = {
                "headless": False,
                "args": ["--no-sandbox", "--disable-dev-shm-usage"],
            }
            if proxy:
                launch_args["proxy"] = {"server": proxy}

            browser = p.chromium.launch(**launch_args)

            # Create context without any existing session
            context = browser.new_context(
                storage_state=None,
                ignore_https_errors=True,
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            )

            page = context.new_page()

            # Navigate to LinkedIn login
            page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")
            print("Please log in manually to LinkedIn. Waiting for login...")
            logger.info("LinkedIn reconnect required for account_id=%s user_id=%s", account_id, user_id)

            # Manual-login: user completes login and optional verification in-browser.
            _wait_for_manual_login_success(page, timeout_ms=180000)
            
            # Save the session state
            storage_state_file = _resolve_storage_state_file(session_path)
            context.storage_state(path=storage_state_file)
            logger.info("LinkedIn session valid and saved for account_id=%s", account_id)
            
            # Save cookies explicitly
            cookies = context.cookies()
            cookies_file = os.path.join(session_path, "cookies.json")
            with open(cookies_file, "w") as f:
                json.dump(cookies, f, indent=2)
            
            # Close browser
            browser.close()
            
            return session_path
            
    except HTTPException:
        # Clean up on failure while preserving actionable error details.
        import shutil
        if os.path.exists(session_dir):
            shutil.rmtree(session_dir)
        raise
    except Exception as e:
        # Clean up on failure
        import shutil
        if os.path.exists(session_dir):
            shutil.rmtree(session_dir)

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to connect LinkedIn account: {str(e)}"
        )


def _connect_via_xvfb_subprocess(
    email: str,
    password: str,
    user_id: int,
    account_id: int,
    proxy: str | None,
) -> str:
    """
    Run connect_linkedin_account in a child process that is launched under
    xvfb-run, so Chromium has a virtual display inside Docker/server envs.
    We pass all args via env vars to avoid shell-injection risks.
    """
    import sys

    session_dir = get_account_session_dir(user_id, account_id)
    session_path = str(session_dir)

    # Small inline script executed under xvfb-run
    helper_code = (
        "import os, json\n"
        "from playwright.sync_api import sync_playwright\n"
        "email = os.environ['_LI_EMAIL']\n"
        "session_path = os.environ['_LI_SESSION']\n"
        "proxy = os.environ.get('_LI_PROXY') or None\n"
        "with sync_playwright() as p:\n"
        "    launch_args = {'headless': False, 'args': ['--no-sandbox', '--disable-dev-shm-usage']}\n"
        "    if proxy:\n"
        "        launch_args['proxy'] = {'server': proxy}\n"
        "    browser = p.chromium.launch(**launch_args)\n"
        "    ctx = browser.new_context(storage_state=None, ignore_https_errors=True)\n"
        "    page = ctx.new_page()\n"
        "    page.goto('https://www.linkedin.com/login', wait_until='domcontentloaded')\n"
        "    print('Please log in manually to LinkedIn. Waiting for login...')\n"
        "    page.wait_for_selector('nav.global-nav', timeout=180000)\n"
        "    state_file = os.path.join(session_path, 'state.json')\n"
        "    ctx.storage_state(path=state_file)\n"
        "    cookies = ctx.cookies()\n"
        "    with open(os.path.join(session_path, 'cookies.json'), 'w') as f:\n"
        "        json.dump(cookies, f, indent=2)\n"
        "    browser.close()\n"
    )

    env = os.environ.copy()
    env["_LI_EMAIL"]   = email
    env["_LI_SESSION"] = session_path
    if proxy:
        env["_LI_PROXY"] = proxy

    cmd = ["xvfb-run", "-a", sys.executable, "-c", helper_code]
    result = subprocess.run(cmd, env=env, capture_output=True, text=True)

    if result.stdout:
        logger.info("[xvfb-connect] %s", result.stdout[:500])
    if result.stderr:
        logger.warning("[xvfb-connect stderr] %s", result.stderr[:500])

    if result.returncode != 0:
        import shutil
        if os.path.exists(session_dir):
            shutil.rmtree(session_dir)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="LinkedIn manual login via xvfb failed. Check server display configuration.",
        )

    logger.info("LinkedIn session valid and saved (xvfb) for account_id=%s", account_id)
    return session_path


def validate_linkedin_session(session_path: str) -> bool:
    """Validate whether a saved LinkedIn session is still authenticated."""
    storage_state_file = _resolve_storage_state_file(session_path)
    if not os.path.exists(storage_state_file):
        logger.warning("LinkedIn session expired: storage state missing at %s", storage_state_file)
        return False

    try:
        browser = BrowserManager.get_browser()
        context = browser.new_context(storage_state=storage_state_file, ignore_https_errors=True)
        page = context.new_page()
        page.goto("https://www.linkedin.com/feed", wait_until="domcontentloaded")

        current_url = page.url.lower()
        if "linkedin.com/login" in current_url:
            logger.warning("LinkedIn session expired: redirected to login for %s", storage_state_file)
            context.close()
            return False

        try:
            page.wait_for_selector("nav.global-nav", timeout=15000)
            is_valid = True
        except PlaywrightTimeoutError:
            is_valid = False

        if is_valid:
            logger.info("LinkedIn session valid: %s", storage_state_file)
        else:
            logger.warning("LinkedIn session expired: nav.global-nav missing for %s", storage_state_file)

        context.close()
        return is_valid
    except Exception:
        logger.exception("LinkedIn session validation error for %s", storage_state_file)
        return False


def load_linkedin_session(session_path: str) -> tuple[BrowserContext, any]:
    """
    Load a saved LinkedIn session from disk.
    
    Args:
        session_path: Path to the saved session directory
        
    Returns:
        context: Playwright BrowserContext
        page: First page in the context
        
    Raises:
        HTTPException: If session is invalid
    """
    try:
        if not os.path.exists(session_path):
            raise FileNotFoundError(f"Session path not found: {session_path}")
        
        storage_state_file = os.path.join(session_path, "state.json")
        if not os.path.exists(storage_state_file):
            raise FileNotFoundError(f"Storage state file not found: {storage_state_file}")
        
        with open(storage_state_file, "r") as f:
            storage_state = json.load(f)
        
        # Create persistent context from saved session
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                session_path,
                headless=True,
                storage_state=storage_state,
                ignore_https_errors=True
            )
            
            page = context.new_page()
            return context, page
            
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to load LinkedIn session: {str(e)}"
        )


def delete_session_directory(user_id: int, account_id: int) -> bool:
    """
    Delete the session directory for an account.
    
    Args:
        user_id: User ID
        account_id: LinkedIn account ID
        
    Returns:
        success: Whether deletion was successful
    """
    try:
        session_dir = get_account_session_dir(user_id, account_id)
        cookie_session_dir = get_cookie_session_dir(account_id)
        import shutil
        if os.path.exists(session_dir):
            shutil.rmtree(session_dir)
        if os.path.exists(cookie_session_dir):
            shutil.rmtree(cookie_session_dir)
        return True
    except Exception as e:
        print(f"Error deleting session: {e}")
        return False
