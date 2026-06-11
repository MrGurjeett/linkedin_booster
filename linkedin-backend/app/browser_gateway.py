"""
WebSocket gateway for remote browser login automation.

This service:
1. Manages WebSocket connections from the frontend
2. Spawns/manages Playwright browser instances
3. Handles VNC/noVNC streaming
4. Coordinates LinkedIn login automation
5. Reports status back to frontend via WebSocket messages
"""

import asyncio
import json
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timezone
import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from app.services.browser_gateway import run_login_capture, decode_browser_session_token

logger = logging.getLogger(__name__)

app = FastAPI(title="Browser Gateway")

def _session_file_for_account(account_id: int) -> str:
    """
    Returns the path to the Playwright storage_state file
    for a LinkedIn account.
    """
    base_dir = "/sessions"
    account_dir = os.path.join(base_dir, f"account_{account_id}")
    os.makedirs(account_dir, exist_ok=True)

    return os.path.join(account_dir, "session.json")


class BrowserGateway:
    """Manages remote browser instances and WebSocket connections."""

    def __init__(self):
        self.sessions: Dict[str, "BrowserSession"] = {}
        self.browsers: Dict[str, Any] = {}

    def create_session(self, session_token: str, account_id: int, email: str) -> "BrowserSession":
        session = BrowserSession(
            token=session_token,
            account_id=account_id,
            email=email,
        )
        self.sessions[session_token] = session
        logger.info(f"[BrowserGateway] Created session {session_token} for {email}")
        return session

    def get_session(self, session_token: str) -> Optional["BrowserSession"]:
        return self.sessions.get(session_token)

    def cleanup_session(self, session_token: str):
        session = self.sessions.pop(session_token, None)
        if session:
            logger.info(f"[BrowserGateway] Cleaned up session {session_token}")


class BrowserSession:
    """Represents a single browser login session."""

    def __init__(self, token: str, account_id: int, email: str):
        self.token = token
        self.account_id = account_id
        self.email = email
        self.status = "initializing"
        self.browser = None
        self.page = None
        self.vnc_display = None
        self.vnc_url = None
        self.created_at = datetime.now(timezone.utc)
        self.linkedin_session_path = None
        self.logged_in = False
        self.error_message = None

    async def initialize_browser(self, vnc_url: Optional[str] = None) -> bool:
        """Initialize browser session."""
        try:
            self.status = "browser_ready"

            self.vnc_display = os.getenv("VNC_DISPLAY", ":99")

            if vnc_url:
                self.vnc_url = vnc_url
            else:
                server_ip = os.getenv("SERVER_IP", "localhost")
                self.vnc_url = f"http://{server_ip}:6080/vnc.html?autoconnect=1&resize=scale"

            logger.info(f"[BrowserSession] Browser initialized for {self.email}")

            return True

        except Exception as e:
            self.status = "error"
            self.error_message = str(e)
            logger.error(f"[BrowserSession] Failed to initialize browser: {e}")
            return False

    async def wait_for_login(self, timeout_seconds: int = 300) -> bool:

        try:
            start_time = datetime.now(timezone.utc)

            while True:

                elapsed = (datetime.now(timezone.utc) - start_time).total_seconds()

                if elapsed > timeout_seconds:
                    self.status = "timeout"
                    self.error_message = "Login timeout after 5 minutes"
                    return False

                if self.logged_in:
                    return True

                await asyncio.sleep(1)

        except Exception as e:
            self.status = "error"
            self.error_message = str(e)
            logger.error(f"[BrowserSession] Error waiting for login: {e}")
            return False

    def signal_login_success(self, session_path: str):
        self.logged_in = True
        self.status = "login_success"
        self.linkedin_session_path = session_path
        logger.info(f"[BrowserSession] Login successful for {self.email}")

    def signal_login_failure(self, error_message: str):
        self.logged_in = False
        self.status = "login_failed"
        self.error_message = error_message
        logger.error(f"[BrowserSession] Login failed for {self.email}: {error_message}")

    def to_dict(self) -> Dict[str, Any]:

        return {
            "token": self.token,
            "account_id": self.account_id,
            "email": self.email,
            "status": self.status,
            "vnc_url": self.vnc_url,
            "display": self.vnc_display,
            "logged_in": self.logged_in,
            "error_message": self.error_message,
        }


# Global gateway instance
_gateway = BrowserGateway()


def get_gateway() -> BrowserGateway:
    return _gateway


async def handle_browser_session(
    session_token: str,
    account_id: int,
    user_id: int,
    email: str,
    send_message: callable,
    vnc_url: Optional[str] = None,
) -> bool:

    gateway = get_gateway()
    session = gateway.create_session(session_token, account_id, email)

    try:

        await send_message({
            "event": "init",
            "message": "Initializing browser session...",
        })

        if not await session.initialize_browser(vnc_url=vnc_url):
            await send_message({
                "event": "error",
                "message": f"Failed to initialize browser: {session.error_message}",
            })
            return False

        await send_message({
            "event": "browser_ready",
            "message": "Browser ready. Please log in to LinkedIn.",
            "vnc_url": session.vnc_url,
            "display": session.vnc_display,
        })

        # Launch Playwright browser and capture login in background thread
        logger.info(f"Starting login capture thread for account_id={account_id}, user_id={user_id}")
        
        result = await asyncio.to_thread(
            run_login_capture,
            account_id,
            user_id,
        )

        # Handle result from login capture
        if result.get("ok"):
            session.signal_login_success(result.get("session_path", ""))
            await send_message({
                "event": "login_success",
                "message": "LinkedIn login successful!",
                "status": "active",
                "session_path": result.get("session_path"),
            })
            return True

        else:
            error_detail = result.get("detail", "Unknown error")
            session.signal_login_failure(error_detail)
            await send_message({
                "event": "login_failed",
                "message": error_detail,
                "status": result.get("status", "error"),
            })
            return False

    except Exception as e:
        logger.error(f"[handle_browser_session] Error: {e}", exc_info=True)
        await send_message({
            "event": "error",
            "message": str(e),
        })
        return False

    finally:
        gateway.cleanup_session(session_token)


@app.get("/")
def health():
    return {"status": "browser gateway running"}


@app.websocket("/ws/browser/{session_token}")
async def websocket_browser_login(websocket: WebSocket, session_token: str):

    await websocket.accept()

    try:
        # Decode session token to verify validity and extract account_id and user_id
        account_id, user_id = decode_browser_session_token(session_token)
        logger.info(f"WebSocket connection accepted: account_id={account_id}, user_id={user_id}")

        # Email is retrieved from JWT token via account lookup in run_login_capture()
        email = None

        logger.info(f"Browser login initiated: account_id={account_id}, user_id={user_id}")

        async def send_message(payload):
            await websocket.send_text(json.dumps(payload))

        # Prefer same-origin HTTPS URL to avoid mixed-content blocking in the UI.
        host = websocket.headers.get("host")
        ws_scheme = websocket.url.scheme
        http_scheme = "https" if ws_scheme == "wss" else "http"
        vnc_url = None
        if host:
            # Nginx proxies /novnc/ -> browser_gateway:6080/
            vnc_url = (
                f"{http_scheme}://{host}/novnc/vnc.html"
                f"?autoconnect=1&resize=scale&path=websockify"
            )
            logger.info(f"noVNC URL for session: {vnc_url}")

        success = await handle_browser_session(
            session_token=session_token,
            account_id=account_id,
            user_id=user_id,
            email=email,
            send_message=send_message,
            vnc_url=vnc_url,
        )

        if success:
            await websocket.send_text(json.dumps({"event": "complete"}))

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {session_token}")

    except Exception as e:
        logger.error(f"WebSocket error: {e}", exc_info=True)
        try:
            await websocket.send_text(json.dumps({
                "event": "error",
                "message": str(e),
            }))
        except Exception:
            pass  # WebSocket might already be closed