import os
import time
import random
import logging
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from smart_locator import hybrid_click

load_dotenv(override=True)

logger = logging.getLogger(__name__)

SESSION_FILE = os.getenv("LINKEDIN_SESSION_PATH", "linkedin_session.json")
_PLAYWRIGHT = None
_BROWSER = None


def get_session_path_for_account(account_id: int) -> str:
    """
    Get the session file path for a specific account.
    
    Path: /sessions/account_{account_id}/storage_state.json
    Falls back to legacy LINKEDIN_SESSION_PATH env var if account_id is None.
    """
    if account_id:
        base = "/sessions" if os.path.exists("/sessions") else "./sessions"
        account_dir = os.path.join(base, f"account_{account_id}")
        return os.path.join(account_dir, "storage_state.json")
    return SESSION_FILE


def _get_shared_browser(launch_kwargs):
    global _PLAYWRIGHT, _BROWSER
    if _PLAYWRIGHT is None:
        _PLAYWRIGHT = sync_playwright().start()
    if _BROWSER is None:
        _BROWSER = _PLAYWRIGHT.chromium.launch(**launch_kwargs)
    return _BROWSER


def _route_filter(route):
    # Block heavy resources to reduce proxy bandwidth and improve throughput.
    if route.request.resource_type in ["image", "media", "font"]:
        route.abort()
    else:
        route.continue_()


def start_browser(account_id: int = None):
    """
    Start a Playwright browser context, optionally loading a saved session.
    
    Args:
        account_id: Optional LinkedIn account ID. If provided, loads saved session
                   from /sessions/account_{account_id}/storage_state.json
                   
    Returns:
        (browser, page) tuple
        
    Session Loading Logic:
    1. If account_id provided: try to load per-account session file
    2. If no account_id or file doesn't exist: try legacy LINKEDIN_SESSION_PATH
    3. If no session exists: start fresh login (will detect session expired and prompt)
    """
    proxy_server = os.getenv("AUTOMATION_PROXY_SERVER", "").strip()
    proxy_username = os.getenv("AUTOMATION_PROXY_USERNAME", "").strip()
    proxy_password = os.getenv("AUTOMATION_PROXY_PASSWORD", "").strip()

    launch_kwargs = {
        "headless": True,
        "args": [
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--disable-blink-features=AutomationControlled",
        ],
    }
    if proxy_server:
        launch_kwargs["proxy"] = {
            "server": proxy_server,
            "username": proxy_username or None,
            "password": proxy_password or None,
        }

    browser = _get_shared_browser(launch_kwargs)

    context_kwargs = {
        "user_agent": os.getenv("RANDOM_USER_AGENT") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)",
        "locale": os.getenv("RANDOM_LOCALE") or None,
        "timezone_id": os.getenv("RANDOM_TIMEZONE") or None,
    }
    # Remove unset values so Playwright gets valid kwargs only.
    context_kwargs = {k: v for k, v in context_kwargs.items() if v}

    # Determine which session file to use
    session_file = get_session_path_for_account(account_id)
    session_loaded = False
    
    # Try to load saved session
    if os.path.exists(session_file):
        try:
            print(f"[browser] Loading saved session for account {account_id or 'default'}: {session_file}")
            
            # Verify file is readable and not empty
            if not os.path.exists(session_file):
                raise FileNotFoundError(f"Session file not found: {session_file}")
            
            file_size = os.path.getsize(session_file)
            print(f"[browser] Session file size: {file_size} bytes")
            
            if file_size == 0:
                raise ValueError(f"Session file is empty: {session_file}")
            
            # Load the session
            context = browser.new_context(storage_state=session_file, **context_kwargs)
            session_loaded = True
            print(f"[browser] ✓ Session loaded successfully for account {account_id}")
            logger.info(f"Session loaded from {session_file} for account_id={account_id}, file_size={file_size}")
        except Exception as e:
            print(f"[browser] ⚠️  Failed to load session {session_file}: {e}")
            print(f"[browser] Starting fresh context...")
            context = browser.new_context(**context_kwargs)
            logger.warning(f"Failed to load session for account_id={account_id}: {e}", exc_info=True)
    else:
        print(f"[browser] No saved session found ({session_file}), starting fresh...")
        context = browser.new_context(**context_kwargs)
        logger.info(f"No session file found for account_id={account_id}, starting fresh")

    page = context.new_page()
    page.route("**/*", _route_filter)

    print(f"[browser] Opening LinkedIn feed...")
    page.goto("https://www.linkedin.com/feed", wait_until="domcontentloaded", timeout=60000)

    time.sleep(5)

    # Detect if session expired
    if "login" in page.url or "checkpoint" in page.url:
        print(f"[browser] Session expired (url: {page.url}). Logging in again...")
        logger.warning(f"Session expired for account_id={account_id}, URL redirected to {page.url}")

        linkedin_email = os.getenv("LINKEDIN_EMAIL")
        linkedin_password = os.getenv("LINKEDIN_PASSWORD")

        if linkedin_email and linkedin_password:
            try:
                page.goto("https://www.linkedin.com/login")

                page.fill("input#username", linkedin_email)
                page.fill("input#password", linkedin_password)

                page.click("button[type='submit']")

                # Wait for navigation away from /login (feed, checkpoint, or captcha)
                page.wait_for_url("**/feed**", timeout=20000)
                time.sleep(4)
                print(f"[browser] Login successful — feed loaded.")
                logger.info(f"Auto-login successful for account_id={account_id}")

                # Save login session to the correct path
                try:
                    # Create directory if needed
                    session_dir = os.path.dirname(session_file)
                    os.makedirs(session_dir, exist_ok=True)
                    
                    context.storage_state(path=session_file)
                    
                    # Verify file was written
                    if os.path.exists(session_file):
                        file_size = os.path.getsize(session_file)
                        print(f"[browser] ✓ Session saved to {session_file} ({file_size} bytes)")
                        logger.info(f"Session saved to {session_file} for account_id={account_id}, file_size={file_size}")
                    else:
                        print(f"[browser] ❌ Session file not created: {session_file}")
                        logger.error(f"Session file not created: {session_file}")
                except Exception as e:
                    print(f"[browser] ❌ Failed to save session to {session_file}: {e}")
                    logger.error(f"Failed to save session to {session_file}: {e}", exc_info=True)
                print(f"[browser] Session saved to {session_file}")
                logger.info(f"Session saved to {session_file} for account_id={account_id}")
            except Exception as e:
                print(f"[browser] Auto-login did not land on feed ({e}).")
                print("[browser] If there is a captcha or security check, please solve it in the browser.")
                logger.warning(f"Auto-login failed for account_id={account_id}: {e}")
                input("Press ENTER after login is complete...")
        else:
            print("[browser] No valid credentials found in .env.")
            print("[browser] Login to LinkedIn manually in the browser.")
            logger.error(f"No LinkedIn credentials in .env for account_id={account_id}")
            input("Press ENTER after login is complete...")

    # Keep compatibility with callers that close browser manually; browser stays process-shared.
    return browser, page


def publish_post(page, content):

    print("\nNavigating to LinkedIn feed...")
    page.goto("https://www.linkedin.com/feed/")

    try:
        page.wait_for_load_state("networkidle", timeout=20000)
    except:
        pass

    time.sleep(5)

    print("\n── STEP 1: Open post editor ──")

    clicked_start = hybrid_click(
        page,
        intent="Start a post button or text input to create a new LinkedIn post",
        primary_selectors=[
            'button:has-text("Start a post")',
            'div.share-box-feed-entry__trigger',
            'div.share-box-feed-entry__wrapper button',
            'span:has-text("Start a post")',
        ],
        heuristic_keywords=["Start a post", "Share", "What do you want to talk about"]
    )

    if not clicked_start:
        page.screenshot(path="debug_step1_fail.png")
        raise Exception("Could not open the post editor.")

    time.sleep(4)

    print("\n── STEP 2: Type content ──")

    try:

        editor = None

        editor_selectors = [
            'div.ql-editor[contenteditable="true"]',
            'div[role="textbox"][contenteditable="true"]',
            'div[aria-label*="editor"][contenteditable="true"]',
            'div[aria-label*="Text editor"]',
            'div[data-placeholder]',
        ]

        for sel in editor_selectors:
            try:
                loc = page.locator(sel).first
                if loc.is_visible(timeout=2000):
                    editor = loc
                    print(f"Editor found with: {sel}")
                    break
            except:
                pass

        if not editor:
            print("Standard selectors failed. Using Hybrid Locator...")
            hybrid_click(
                page,
                intent="Text editor for LinkedIn post",
                heuristic_keywords=["What do you want to talk about", "editor", "write"]
            )
            time.sleep(1)
        else:
            editor.click()
            time.sleep(1)

        page.keyboard.insert_text(content)

        print("Content typed successfully")

        time.sleep(2)

    except Exception as e:
        page.screenshot(path="debug_step2_fail.png")
        print(f"Typing failed: {e}")
        return False

    print("\n── STEP 3: Publish post ──")

    clicked_post = hybrid_click(
        page,
        intent="The Post button to publish the LinkedIn post",
        primary_selectors=[
            'button.share-actions__primary-action:enabled',
            'button[aria-label="Post"]:enabled',
            'button:has-text("Post"):enabled',
        ],
        heuristic_keywords=["Post"]
    )

    if not clicked_post:
        page.screenshot(path="debug_step3_fail.png")
        print("Failed to click Post button.")
        return False

    time.sleep(5)

    print("\nPost published successfully")

    return True
