"""Remote browser gateway service for LinkedIn login sessions with VNC streaming."""

import asyncio
import json
import logging
import os
import random
import socket
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, HTTPException, WebSocket
from jose import jwt, JWTError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from app.database import SessionLocal
from app.models import LinkedInAccount, Proxy
from app.api.browser import router as browser_router
from app.api.browser_executor import router as browser_executor_router

logger = logging.getLogger(__name__)

SECRET_KEY = os.getenv("JWT_SECRET_KEY", "change-me-in-production")
ALGORITHM = "HS256"
BROWSER_SESSION_EXPIRE_MINUTES = 15
LOGIN_TIMEOUT = 300  # seconds (increased for manual login)

# VNC Configuration
VNC_DISPLAY = os.getenv("DISPLAY", ":99")
VNC_SERVER_IP = os.getenv("VNC_SERVER_IP", "localhost")
VNC_SERVER_PORT = int(os.getenv("VNC_SERVER_PORT", "6080"))
VNC_PATH = os.getenv("VNC_PATH", "vnc.html")

# Browser Configuration
HEADLESS_MODE = os.getenv("HEADLESS_MODE", "true").lower() == "true"

# Startup verification: log environment variable status
_headless_env = os.getenv("HEADLESS_MODE", "NOT_SET")
logger.info(f"Browser Configuration: HEADLESS_MODE env={_headless_env}, parsed={HEADLESS_MODE}")
logger.info(f"VNC Configuration: display={VNC_DISPLAY}, server={VNC_SERVER_IP}:{VNC_SERVER_PORT}")

# REQUIREMENT 2: Browser fingerprint randomization to reduce bot detection
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
]

VIEWPORT_WIDTHS = [1280, 1366, 1440, 1920]
VIEWPORT_HEIGHTS = [720, 768, 900, 1080]


def create_browser_session_token(account_id: int, user_id: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=BROWSER_SESSION_EXPIRE_MINUTES)
    payload = {
        "kind": "browser_login",
        "account_id": account_id,
        "user_id": user_id,
        "exp": expire,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_browser_session_token(session_id: str) -> tuple[int, int]:
    try:
        payload = jwt.decode(session_id, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid browser session") from exc

    if payload.get("kind") != "browser_login":
        raise HTTPException(status_code=401, detail="Invalid browser session type")

    account_id = int(payload.get("account_id"))
    user_id = int(payload.get("user_id"))
    return account_id, user_id


def get_server_ip() -> str:
    """
    Get the server IP address for VNC URL generation.
    Returns configured IP or attempts to detect it.
    """
    if VNC_SERVER_IP != "localhost":
        return VNC_SERVER_IP
    
    # Try to detect public IP
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Connect to a public DNS server (doesn't actually establish connection)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_vnc_url(server_ip: str = None) -> str:
    """
    Generate VNC URL for noVNC access with autoconnect enabled.
    
    Returns:
        str: Full URL to noVNC web interface with autoconnect=true
        Example: http://localhost:6080/vnc.html?autoconnect=true&resize=scale
    """
    ip = server_ip or get_server_ip()
    return f"http://{ip}:{VNC_SERVER_PORT}/{VNC_PATH}?autoconnect=true&resize=scale&reconnect=true"


def _session_file_for_account(account_id: int) -> str:
    """
    Returns the session storage path for a LinkedIn account.
    Creates the directory if it does not exist.
    
    Args:
        account_id: The LinkedIn account ID
        
    Returns:
        str: Path to the session.json file for this account
    """
    base = "/sessions" if os.path.exists("/sessions") else "./sessions"
    account_dir = os.path.join(base, f"account_{account_id}")
    os.makedirs(account_dir, exist_ok=True)
    return os.path.join(account_dir, "session.json")


def run_login_capture(account_id: int, user_id: int) -> dict:
    """
    Remote browser login capture with VNC streaming.
    
    User interacts with browser via noVNC web interface.
    System monitors for login completion and extracts session cookies.
    
    Returns dict with keys:
    - ok: bool
    - status: str (connected, checkpoint, cookie_missing, login_timeout, session_invalid, proxy_invalid, error)
    - detail: str (error message)
    - session_path: str (if successful)
    - vnc_url: str (browser streaming URL)
    - display: str (virtual display being used)
    """
    session_file = _session_file_for_account(account_id)

    db = SessionLocal()
    browser = None
    context = None

    try:
        # Load account from database
        account = db.query(LinkedInAccount).filter(
            LinkedInAccount.id == account_id,
            LinkedInAccount.user_id == user_id,
        ).first()
        if not account:
            db.close()
            logger.error(f"LinkedIn account not found: account_id={account_id}")
            raise HTTPException(status_code=404, detail="LinkedIn account not found")

        account.status = "verification_required"
        account.updated_at = datetime.now(timezone.utc)
        db.commit()
        logger.info(f"Starting remote login session: account_id={account_id}, user_id={account.user_id}, email={account.linkedin_email}")

        # REQUIREMENT 6: Proxy validation
        proxy_config = None
        proxy_info = "none"
        if account.proxy_id:
            logger.info(f"Loading proxy: account_id={account_id}, proxy_id={account.proxy_id}")
            proxy = db.query(Proxy).filter(Proxy.id == account.proxy_id).first()
            if not proxy:
                db.close()
                logger.error(f"Proxy not found: account_id={account_id}, proxy_id={account.proxy_id}")
                return {
                    "ok": False,
                    "status": "proxy_invalid",
                    "detail": "Proxy not found",
                    "vnc_url": get_vnc_url(),
                    "display": VNC_DISPLAY
                }
            
            # Validate proxy fields
            if not proxy.host or proxy.port <= 0 or proxy.port > 65535:
                db.close()
                logger.error(f"Invalid proxy configuration: account_id={account_id}, proxy_id={account.proxy_id}, host={proxy.host}, port={proxy.port}")
                return {
                    "ok": False,
                    "status": "proxy_invalid",
                    "detail": "Invalid proxy configuration",
                    "vnc_url": get_vnc_url(),
                    "display": VNC_DISPLAY
                }
            
            proxy_config = {
                "server": f"http://{proxy.host}:{proxy.port}",
            }
            if proxy.username and proxy.password:
                proxy_config["username"] = proxy.username
                proxy_config["password"] = proxy.password
            
            proxy_info = f"{proxy.host}:{proxy.port}"
            logger.info(f"Proxy validated: account_id={account_id}, host={proxy.host}, port={proxy.port}, auth={'yes' if proxy.username else 'no'}")

        # REQUIREMENT 7: Browser launch with cleanup pattern
        # Explicitly set DISPLAY to ensure Chromium attaches to Xvfb
        display_env = os.environ.get("DISPLAY", VNC_DISPLAY)
        os.environ["DISPLAY"] = display_env  # Ensure Chromium inherits correct display
        logger.info(f"DISPLAY environment for browser: {display_env}")
        
        launch_kwargs = {
            "headless": HEADLESS_MODE,  # Set to False for VNC streaming on DISPLAY=:99
            "args": [
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",  # Xvfb doesn't support GPU; disable for stability
                "--disable-blink-features=AutomationControlled",
                "--window-size=1280,800",
            ],
        }
        if proxy_config:
            launch_kwargs["proxy"] = proxy_config

        logger.info(f"Launching browser: account_id={account_id}, proxy={proxy_info}, display={display_env}, headless={HEADLESS_MODE}")
        
        with sync_playwright() as p:
            browser = p.chromium.launch(**launch_kwargs)
            
            # REQUIREMENT 2: Browser fingerprint randomization
            user_agent = random.choice(USER_AGENTS)
            viewport_width = random.choice(VIEWPORT_WIDTHS)
            viewport_height = random.choice(VIEWPORT_HEIGHTS)
            fingerprint_id = f"{account_id}_{datetime.now(timezone.utc).timestamp()}"
            
            logger.info(
                f"Browser fingerprint: account_id={account_id}, fingerprint_id={fingerprint_id}, "
                f"user_agent_prefix={user_agent[:40]}..., viewport={viewport_width}x{viewport_height}"
            )
            
            context = browser.new_context(
                user_agent=user_agent,
                viewport={"width": viewport_width, "height": viewport_height},
                locale="en-US",
                timezone_id="Asia/Kolkata",
                ignore_https_errors=True
            )
            page = context.new_page()
            
            logger.info(f"Browser context created: account_id={account_id}, fingerprint_id={fingerprint_id}")
            logger.info(f"VNC URL available at: {get_vnc_url()}")
            
            page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")
            logger.info(f"Navigated to LinkedIn login: account_id={account_id}")

            # REQUIREMENT 1: Robust login detection with URL and UI element checks
            # REQUIREMENT 3: Comprehensive wait strategy for full authentication completion
            logger.info(
                f"Waiting for manual login completion: account_id={account_id}, "
                f"timeout={LOGIN_TIMEOUT}s (300s max for OTP/captcha/checkpoint), "
                f"fingerprint_id={fingerprint_id}"
            )
            logger.info(f"User should access VNC browser at: {get_vnc_url()}")
            
            try:
                # STEP 1: Wait for URL change to authenticated page
                logger.info(f"[STEP 1] Waiting for URL change to authenticated page...")
                page.wait_for_function(
                    """
                    () => {
                      const url = window.location.href;
                      return (
                        url.includes("linkedin.com/feed") ||
                        url.includes("linkedin.com/mynetwork") ||
                        url.includes("linkedin.com/in/") ||
                        url.includes("linkedin.com/notifications") ||
                        url.includes("linkedin.com/checkpoint") ||
                        url.includes("linkedin.com/challenge")
                      );
                    }
                    """,
                    timeout=LOGIN_TIMEOUT * 1000  # 300 seconds = 300000ms
                )
                logger.info(f"[STEP 1] ✓ URL change detected: account_id={account_id}, url={page.url[:100]}...")
                
                # STEP 2: If not at feed yet, wait up to 30s more for feed load
                current_url = page.url
                if "/checkpoint" not in current_url and "/challenge" not in current_url:
                    try:
                        logger.info(f"[STEP 2] Waiting for feed page to fully load...")
                        page.wait_for_load_state("networkidle", timeout=30000)
                        logger.info(f"[STEP 2] ✓ Network idle state reached")
                    except PlaywrightTimeoutError:
                        logger.warning(f"[STEP 2] Network idle timeout (non-critical) - continuing anyway")
                
                # STEP 3: Wait for page stability
                # Note: Navigation bar selector removed - LinkedIn UI changes frequently, 
                # making DOM selector detection unreliable. Cookie detection is more reliable.
                logger.info(f"[STEP 3] Waiting for page stability (1 second)...")
                page.wait_for_timeout(1000)
                logger.info(f"[STEP 3] ✓ Page stability wait complete")
                
                # STEP 4: Additional wait for page stability
                logger.info(f"[STEP 4] Waiting additional 2 seconds for page stability...")
                page.wait_for_timeout(5000)
                logger.info(f"[STEP 4] ✓ Page stability wait complete")
                
                # Pre-cookie wait: Allow 5 seconds for cookies to be set by LinkedIn
                logger.info(f"[STEP 5-PRE] Waiting 5 seconds for LinkedIn to set cookies...")
                page.wait_for_timeout(5000)
                logger.info(f"[STEP 5-PRE] ✓ Cookie setup grace period complete")
                
                # STEP 5: Poll for LinkedIn authentication cookie (li_at) with domain validation
                # LinkedIn sets li_at as HTTP-only so we must read via Playwright API
                # Support all verification flows: 2FA, captcha, checkpoint, email verification
                # Timeout: 10 minutes (600 attempts × 1 second interval)

                logger.info("[LOGIN] Polling for LinkedIn authentication cookie (li_at)")
                logger.info("[LOGIN] Poll interval: 1s | Max wait: 600s (10 minutes)")

                li_at_cookie = None

                for attempt in range(600):

                    cookies = context.cookies()

                    # Domain validation: ensure cookie is from linkedin.com domain
                    # Handle None domains gracefully and do case-insensitive check
                    li_at_cookie = next(
                        (c for c in cookies if c["name"] == "li_at" and c.get("domain") and "linkedin" in c.get("domain", "").lower()),
                        None
                    )

                    if li_at_cookie:
                        logger.info(
                            f"[LOGIN] ✓ li_at cookie detected (domain: {li_at_cookie['domain']}) on attempt {attempt + 1}"
                        )
                        break

                    if attempt % 30 == 0:
                        logger.info(
                            f"[LOGIN] Poll {attempt + 1}/600 | elapsed: {attempt}s | cookies found: "
                            f"{[c['name'] for c in cookies]}"
                        )

                    page.wait_for_timeout(1000)

                if not li_at_cookie:

                    logger.error(
                        "[LOGIN] FAILED - li_at cookie not detected after 600 attempts (10 minutes)"
                    )

                    cookies = context.cookies()

                    logger.error(
                        f"[LOGIN] DEBUG: cookies present: {[c['name'] for c in cookies]}"
                    )
                    
                    for cookie in cookies:
                        if cookie["name"] == "li_at":
                            logger.error(
                                f"[LOGIN] DEBUG: li_at found but domain check failed. Domain: {cookie.get('domain')}"
                            )

                    account.status = "login_failed"
                    account.updated_at = datetime.now(timezone.utc)
                    db.commit()
                    db.close()

                    return {
                        "ok": False,
                        "status": "cookie_missing",
                        "detail": "LinkedIn authentication cookie not detected",
                        "vnc_url": get_vnc_url(),
                        "display": VNC_DISPLAY
                    }
                
                logger.info(
                    f"[LOGIN DETECTION COMPLETE] account_id={account_id}, "
                    f"url={page.url[:100]}..., fingerprint_id={fingerprint_id}"
                )
                
            except PlaywrightTimeoutError:
                logger.warning(f"[LOGIN TIMEOUT] account_id={account_id}, timeout={LOGIN_TIMEOUT}s, fingerprint_id={fingerprint_id}")
                account.status = "login_failed"
                account.updated_at = datetime.now(timezone.utc)
                db.commit()
                db.close()
                return {
                    "ok": False,
                    "status": "login_timeout",
                    "detail": "Login timeout. Please try again.",
                    "vnc_url": get_vnc_url(),
                    "display": VNC_DISPLAY
                }

            # Check for checkpoint/challenge pages (these are valid authentication states)
            current_url = page.url
            logger.info(f"[POST-LOGIN URL CHECK] account_id={account_id}, url={current_url[:100]}...")
            
            if "/checkpoint" in current_url or "/challenge" in current_url:
                logger.info(
                    f"[CHECKPOINT/CHALLENGE DETECTED] account_id={account_id} - "
                    f"User completed initial auth but LinkedIn requires additional verification. "
                    f"This is NORMAL. Proceeding to save session. url={current_url}"
                )
                # Don't fail here - checkpoint is a valid intermediate state
                # Continue to cookie validation and session saving

            logger.info(f"[LOGIN FLOW PROGRESS] Login flow completed, now validating session for account_id={account_id}")

            # REQUIREMENT 2: Verify authentication cookie exists (should already be present from STEP 5)
            logger.info(f"[COOKIE VALIDATION] Extracting and validating cookies for account_id={account_id}...")
            cookies = context.cookies()
            logger.info(f"[COOKIE VALIDATION] Total cookies found: {len(cookies)}")
            
            # Log all cookie names for debugging
            cookie_names = [c["name"] for c in cookies]
            logger.info(f"[COOKIE VALIDATION] Cookie names: {cookie_names}")
            
            # Find li_at cookie with safe domain validation
            li_at_cookie = next(
                (c for c in cookies if c["name"] == "li_at" and c.get("domain") and "linkedin" in c.get("domain", "").lower()),
                None
            )
            
            if not li_at_cookie:
                logger.error(
                    f"[COOKIE VALIDATION FAILED] li_at cookie not found in cookie list for account_id={account_id}. "
                    f"This is unexpected because STEP 5 already confirmed li_at presence. "
                    f"Current URL: {page.url}"
                )
                
                # Log all cookies with their details for debugging
                logger.error(f"[COOKIE DEBUG] Total cookies: {len(cookies)}")
                for c in cookies:
                    domain = c.get("domain", "N/A")
                    name = c.get("name", "N/A")
                    logger.error(f"[COOKIE DEBUG] {name}: domain={domain}, httpOnly={c.get('httpOnly')}")
                
                account.status = "error"
                account.updated_at = datetime.now(timezone.utc)
                db.commit()
                db.close()
                return {
                    "ok": False,
                    "status": "cookie_missing",
                    "detail": "LinkedIn authentication cookie (li_at) was detected but not found during extraction. Please try login again.",
                    "vnc_url": get_vnc_url(),
                    "display": VNC_DISPLAY
                }

            logger.info(
                f"[COOKIE VALIDATION SUCCESS] li_at cookie verified for account_id={account_id}. "
                f"Cookie value length: {len(li_at_cookie.get('value', ''))} chars. "
                f"Authentication confirmed. Proceeding to session save."
            )

            # REQUIREMENT 4: Session validation - verify feed access (only for non-checkpoint URLs)
            if "/checkpoint" not in page.url and "/challenge" not in page.url:
                logger.info(f"[SESSION VALIDATION] Starting session validation for account_id={account_id}...")
                try:
                    page.goto("https://www.linkedin.com/feed", wait_until="domcontentloaded", timeout=30000)
                    # Check if redirected back to login (session invalid)
                    if "login" in page.url.lower():
                        logger.error(
                            f"[SESSION VALIDATION FAILED] account_id={account_id} - "
                            f"Redirected back to login page after feed navigation. "
                            f"Current URL: {page.url}"
                        )
                        account.status = "error"
                        account.updated_at = datetime.now(timezone.utc)
                        db.commit()
                        db.close()
                        return {
                            "ok": False,
                            "status": "session_invalid",
                            "detail": "Session validation failed. Please try login again.",
                            "vnc_url": get_vnc_url(),
                            "display": VNC_DISPLAY
                        }
                    logger.info(f"[SESSION VALIDATION SUCCESS] account_id={account_id}, url={page.url[:100]}...")
                except Exception as exc:
                    logger.warning(f"[SESSION VALIDATION WARNING] account_id={account_id}: {str(exc)} - Continuing with cookie save")
            else:
                logger.info(
                    f"[SESSION VALIDATION SKIPPED] account_id={account_id} - "
                    f"Skipping feed validation because user is on checkpoint/challenge page. "
                    f"Current URL: {page.url}"
                )

            # REQUIREMENT 5: Safe session storage with detailed logging
            logger.info(f"[SESSION SAVE STARTING] account_id={account_id}, session_file={session_file}")
            
            try:
                session_dir = os.path.dirname(session_file)
                logger.info(f"[SESSION DIRECTORY] Attempting to create: {session_dir}")
                
                # Create directory with proper error handling
                os.makedirs(session_dir, exist_ok=True)
                logger.info(f"[SESSION DIRECTORY] ✓ Created/verified: {session_dir}")
                
                # Verify directory is writable
                if not os.access(session_dir, os.W_OK):
                    logger.error(f"[SESSION ERROR] Directory not writable: {session_dir}")
                    raise PermissionError(f"Session directory not writable: {session_dir}")

                # Extract and build cookies data with safe field access
                cookies_data = []
                for cookie in cookies:
                    try:
                        cookie_obj = {
                            "name": cookie.get("name", ""),
                            "value": cookie.get("value", ""),
                            "domain": cookie.get("domain", ""),
                            "path": cookie.get("path", "/"),
                            "expires": cookie.get("expires"),
                            "httpOnly": cookie.get("httpOnly", False),
                            "secure": cookie.get("secure", False),
                            "sameSite": cookie.get("sameSite"),
                        }
                        cookies_data.append(cookie_obj)
                    except Exception as e:
                        logger.warning(f"[COOKIE EXTRACTION WARNING] Failed to extract {cookie.get('name')}: {e}")
                
                logger.info(f"[COOKIES PREPARED] account_id={account_id}, count={len(cookies_data)}")
                
                # Log critical cookies for debugging
                critical_cookies = ["li_at", "JSESSIONID", "li_a", "li_adsrk"]
                found_critical = [c["name"] for c in cookies_data if c["name"] in critical_cookies]
                logger.info(f"[CRITICAL COOKIES FOUND] account_id={account_id}, cookies={found_critical}")
                
                # Save cookies and storage state
                storage_state = {
                    "cookies": cookies_data,
                    "origins": []
                }
                
                # Write file with detailed logging
                logger.info(f"[SESSION WRITE] account_id={account_id}, writing {len(cookies_data)} cookies")
                with open(session_file, "w") as f:
                    json.dump(storage_state, f, indent=2)
                
                # Verify file was written
                if not os.path.exists(session_file):
                    logger.error(f"[SESSION ERROR] File not found after write: {session_file}")
                    raise FileNotFoundError(f"Session file not created: {session_file}")
                
                file_size = os.path.getsize(session_file)
                if file_size == 0:
                    logger.error(f"[SESSION ERROR] Empty file written: {session_file}")
                    raise ValueError(f"Session file is empty: {session_file}")
                
                logger.info(f"[SESSION SAVED TO DISK] account_id={account_id}, file={session_file}, size={file_size} bytes")
            except Exception as e:
                logger.error(f"[SESSION SAVE ERROR] account_id={account_id}: {str(e)}", exc_info=True)
                if context:
                    context.close()
                if browser:
                    browser.close()
                db.close()
                return {
                    "ok": False,
                    "status": "session_save_failed",
                    "detail": f"Failed to save session: {str(e)}",
                    "vnc_url": get_vnc_url(),
                    "display": VNC_DISPLAY
                }

            # REQUIREMENT 7: Safe browser cleanup
            if context:
                context.close()
            if browser:
                browser.close()
            logger.info(f"[BROWSER CLEANUP] Browser and context closed for account_id={account_id}")

            # REQUIREMENT 8: Update database status with final success confirmation
            account.session_path = session_file
            account.status = "connected"
            account.connected_at = datetime.now(timezone.utc)
            account.updated_at = datetime.now(timezone.utc)
            
            # Save account attributes to local variables BEFORE closing session
            # This prevents SQLAlchemy DetachedInstanceError when accessing account properties later
            account_email = account.linkedin_email
            account_id_val = account.id
            
            db.commit()
            db.close()

            logger.info(
                f"[LOGIN SUCCESSFUL - COMPLETE] account_id={account_id}, "
                f"email={account_email}, session_path={session_file}, "
                f"status=connected, fingerprint_id={fingerprint_id}"
            )
            
            return {
                "ok": True,
                "status": "connected",
                "session_path": session_file,
                "vnc_url": get_vnc_url(),
                "display": VNC_DISPLAY
            }

    except PlaywrightTimeoutError as exc:
        logger.error(
            f"[TIMEOUT EXCEPTION] account_id={account_id}: {str(exc)} - "
            f"Browser automation timed out waiting for login completion. "
            f"User may not have completed LinkedIn verification (OTP, captcha, checkpoint). "
            f"Last URL: {page.url if 'page' in locals() else 'unknown'}"
        )
        try:
            account.status = "login_failed"
            account.updated_at = datetime.now(timezone.utc)
            db.commit()
        except Exception as db_exc:
            logger.exception(f"DB error during timeout handling: {str(db_exc)}")
        finally:
            db.close()
        
        if context:
            try:
                context.close()
            except Exception:
                pass
        if browser:
            try:
                browser.close()
            except Exception:
                pass
        
        return {
            "ok": False,
            "status": "login_timeout",
            "detail": "Login timeout. LinkedIn verification may still be pending. Please try again.",
            "vnc_url": get_vnc_url(),
            "display": VNC_DISPLAY
        }
    
    except Exception as exc:
        logger.exception(
            f"[EXCEPTION] Unexpected error during login for account_id={account_id}: {str(exc)} - "
            f"Last URL: {page.url if 'page' in locals() else 'unknown'}"
        )
        try:
            account.status = "error"
            account.updated_at = datetime.now(timezone.utc)
            db.commit()
        except Exception as db_exc:
            logger.exception(f"DB error during exception handling: {str(db_exc)}")
        finally:
            db.close()
        
        if context:
            try:
                context.close()
            except Exception:
                pass
        if browser:
            try:
                browser.close()
            except Exception:
                pass
        
        return {
            "ok": False,
            "status": "error",
            "detail": "Login failed",
            "vnc_url": get_vnc_url(),
            "display": VNC_DISPLAY
        }


def check_session_validity(account_id: int, user_id: int) -> dict:
    """
    Check if a saved session is still valid (not expired).
    
    Opens a headless browser, loads the saved session, navigates to /feed,
    and checks if the user is still logged in.
    
    Args:
        account_id: LinkedIn account ID
        user_id: User ID (for auth verification)
        
    Returns:
        {
            "ok": bool,
            "valid": bool,  # Session is valid and user authenticated
            "expired": bool,  # Session expired (redirected to /login)
            "detail": str
        }
    """
    session_file = _session_file_for_account(account_id)
    db = SessionLocal()
    browser = None
    context = None

    try:
        # Verify account exists
        account = db.query(LinkedInAccount).filter(
            LinkedInAccount.id == account_id,
            LinkedInAccount.user_id == user_id,
        ).first()
        
        if not account:
            db.close()
            logger.error(f"Account not found for check_session: account_id={account_id}")
            return {
                "ok": False,
                "valid": False,
                "expired": False,
                "detail": "Account not found"
            }

        # Check if session file exists
        if not account.session_path or not os.path.exists(account.session_path):
            logger.info(f"No session file for account_id={account_id}")
            db.close()
            return {
                "ok": False,
                "valid": False,
                "expired": True,
                "detail": "No saved session found"
            }

        logger.info(f"Checking session validity for account_id={account_id}")

        # Launch headless browser to check session
        launch_kwargs = {
            "headless": True,
            "args": [
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--disable-blink-features=AutomationControlled",
            ],
        }

        with sync_playwright() as p:
            browser = p.chromium.launch(**launch_kwargs)
            
            try:
                # Load saved session
                context = browser.new_context(storage_state=account.session_path)
                page = context.new_page()
                
                logger.info(f"Navigating to feed with saved session: account_id={account_id}")
                page.goto("https://www.linkedin.com/feed", wait_until="domcontentloaded", timeout=30000)
                
                current_url = page.url
                logger.info(f"Session check navigation complete: account_id={account_id}, url={current_url[:80]}...")
                
                # Check if redirected to login (session expired)
                if "login" in current_url.lower() or "checkpoint" in current_url.lower():
                    logger.warning(f"Session expired for account_id={account_id}, redirected to {current_url}")
                    account.status = "session_expired"
                    account.updated_at = datetime.now(timezone.utc)
                    db.commit()
                    return {
                        "ok": True,
                        "valid": False,
                        "expired": True,
                        "detail": "Session expired - please reconnect"
                    }
                
                # Session is still valid
                logger.info(f"Session valid for account_id={account_id}")
                account.updated_at = datetime.now(timezone.utc)
                db.commit()
                return {
                    "ok": True,
                    "valid": True,
                    "expired": False,
                    "detail": "Session is valid"
                }
                
            except Exception as check_exc:
                logger.error(f"Error checking session for account_id={account_id}: {str(check_exc)}")
                return {
                    "ok": False,
                    "valid": False,
                    "expired": True,
                    "detail": f"Error checking session: {str(check_exc)}"
                }
            finally:
                if context:
                    try:
                        context.close()
                    except Exception:
                        pass
                if browser:
                    try:
                        browser.close()
                    except Exception:
                        pass
    
    except Exception as exc:
        logger.exception(f"Session check failed for account_id={account_id}: {str(exc)}")
        return {
            "ok": False,
            "valid": False,
            "expired": False,
            "detail": str(exc)
        }
    finally:
        db.close()


async def handle_gateway_websocket(websocket: WebSocket, session_id: str) -> None:
    """
    WebSocket handler for remote browser login sessions with VNC streaming.
    
    REQUIREMENT 9: Structured WebSocket events for login flow
    
    Events sent:
    - init: Initialization with account_id
    - browser_ready: Browser launched and VNC available
    - status: Status updates
    - success: Login successful, cookies saved
    - error: Login failed or error occurred
    """
    await websocket.accept()
    try:
        account_id, user_id = decode_browser_session_token(session_id)
        
        # Send initialization events
        await websocket.send_json({"event": "init", "account_id": account_id})
        logger.info(f"WebSocket init: account_id={account_id}")
        
        # Build an external, same-origin noVNC URL.
        # When the dashboard is served over HTTPS, the iframe MUST also be HTTPS
        # (otherwise the browser blocks it as mixed content).
        headers = websocket.headers or {}
        host = headers.get("x-forwarded-host") or headers.get("host") or "localhost"
        forwarded_proto = headers.get("x-forwarded-proto")
        ws_scheme = websocket.url.scheme
        http_scheme = (
            forwarded_proto
            if forwarded_proto in {"http", "https"}
            else ("https" if ws_scheme == "wss" else "http")
        )

        # Nginx proxies /novnc/ -> browser_gateway:6080/
        vnc_url = (
            f"{http_scheme}://{host}/novnc/vnc.html"
            f"?path=websockify&autoconnect=true&resize=scale&reconnect=true"
        )
        logger.info(f"WebSocket noVNC URL: {vnc_url}")
        await websocket.send_json({
            "event": "browser_ready",
            "message": "Browser is ready. Use the VNC window to log in to LinkedIn.",
            "vnc_url": vnc_url,
            "display": VNC_DISPLAY
        })
        logger.info(f"WebSocket browser_ready: account_id={account_id}, vnc_url={vnc_url}")
        
        await websocket.send_json({
            "event": "status",
            "message": "Waiting for LinkedIn login via VNC browser..."
        })
        logger.info(f"WebSocket status: waiting for login: account_id={account_id}")

        # Run login capture in thread
        result = await asyncio.to_thread(run_login_capture, account_id, user_id)

        if result.get("ok"):
            await websocket.send_json({
                "event": "login_success",
                "message": "LinkedIn connected successfully",
                "status": result.get("status"),
                "session_path": result.get("session_path"),
                "vnc_url": result.get("vnc_url")
            })
            logger.info(f"WebSocket login_success: account_id={account_id}, session_path={result.get('session_path')}")
        else:
            # Handle specific error cases with structured messages
            status = result.get("status", "error")
            detail = result.get("detail", "Login failed")
            
            # REQUIREMENT 9: Structured error messages
            if status == "login_timeout":
                error_msg = "Login timeout. Browser was open for 5 minutes without completing login."
            elif status == "cookie_missing":
                error_msg = "LinkedIn authentication cookie not found. Login may not have completed."
            elif status == "checkpoint":
                error_msg = "LinkedIn requires additional verification (checkpoint). Please complete verification and try again."
            elif status == "session_invalid":
                error_msg = "Session validation failed. Login state was not recognized."
            elif status == "proxy_invalid":
                error_msg = "Proxy configuration error. Please check your proxy settings."
            else:
                error_msg = detail
            
            await websocket.send_json({
                "event": "login_failed",
                "status": status,
                "message": error_msg,
                "detail": detail,
                "vnc_url": result.get("vnc_url"),
                "display": result.get("display")
            })
            logger.warning(f"WebSocket login_failed: account_id={account_id}, status={status}, detail={detail}")
    
    except HTTPException as exc:
        await websocket.send_json({
            "event": "error",
            "message": exc.detail
        })
        logger.error(f"WebSocket HTTPException: {exc.detail}")
    except Exception as exc:
        await websocket.send_json({
            "event": "error",
            "message": "An unexpected error occurred"
        })
        logger.exception(f"WebSocket exception: {str(exc)}")
    finally:
        await websocket.close()


app = FastAPI(title="Browser Gateway")
app.include_router(browser_router)
app.include_router(browser_executor_router)


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.services.browser_gateway:app", host="0.0.0.0", port=7000, reload=False)
