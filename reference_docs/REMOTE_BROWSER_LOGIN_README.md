# Remote Browser Login - Feature Overview

## What Is This?

A secure, user-friendly system that allows users to log into their LinkedIn accounts through a web-based browser interface. The system:

✅ **Never stores passwords** - User enters credentials directly in the browser  
✅ **Uses VNC streaming** - Real-time display of the browser for perfect UX  
✅ **Captures sessions** - Extracts and saves LinkedIn cookies/tokens for automation  
✅ **Supports multiple accounts** - Manage many LinkedIn accounts independently  
✅ **Handles 2FA** - User can complete Two-Factor Authentication manually  

## How It Works (User Perspective)

1. User navigates to Accounts page
2. Clicks "Add Account" → enters LinkedIn email
3. Clicks "Log In" button
4. A modal opens with a live browser display
5. User logs into LinkedIn normally (username/password/2FA)
6. System detects successful login
7. Modal closes, account shows as "Active"
8. Automation can now use this account

## How It Works (Technical)

```
User clicks "Log In"
    ↓
POST /api/browser/start-login → returns session_token (UUID)
    ↓
WebSocket connection: ws://localhost:7000/ws/gateway/{token}
    ↓
Backend initializes Playwright browser with virtual display
    ↓
Backend sends: {"event": "browser_ready", "vnc_url": "..."}
    ↓
Frontend renders: <iframe src={vnc_url} /> → User sees live browser
    ↓
User types credentials, completes login in the iframe
    ↓
Backend monitors for LinkedIn /feed URL (successful login indicator)
    ↓
Backend extracts cookies + session data → saves to disk
    ↓
Backend sends: {"event": "login_success"}
    ↓
Frontend: closes modal, updates account status="active"
```

## Code Structure

### Frontend (React/Next.js)

**Component**: `linkedin-ui/src/components/RemoteBrowserLogin.tsx`
- Modal with VNC iframe
- WebSocket event listener
- Status display (loading → success/error)
- Automatic close on success

**Service**: `linkedin-ui/src/services/browser.ts`
- `startBrowserLogin(accountId)` - Begin login flow
- `getBrowserLoginStatus(token)` - Check session status
- Helper functions for VNC/browser management

**Integration**: `linkedin-ui/src/app/accounts/page.tsx`
- "Log In" button opens RemoteBrowserLogin modal
- Updates account status after successful login
- Displays list of accounts with status badges

### Backend (FastAPI/Python)

**Endpoints**: `linkedin-backend/app/browser.py`
```
POST   /api/browser/start-login      → Create session, return token
GET    /api/browser/status/{token}   → Check session status
POST   /api/browser/complete-login   → Finalize login
POST   /api/browser/cancel/{token}   → Cancel session
GET    /api/browser/available        → List available browsers
POST   /api/browser/vnc-url          → Get VNC URL
WS     /ws/gateway/{token}           → Real-time status updates
```

**Gateway**: `linkedin-backend/app/browser_gateway.py`
```python
BrowserGateway          # Central session manager
BrowserSession          # Individual login session
handle_browser_session  # Main flow orchestrator
```

**Registration**: `linkedin-backend/app/main.py`
- Router imported and registered at app level

## WebSocket Events (JSON)

The frontend receives these events via WebSocket:

```json
// Phase 1: Initialization
{"event": "init", "message": "Initializing session..."}

// Phase 2: Ready for user input
{
  "event": "browser_ready",
  "message": "Browser ready at display :1. Please log in to LinkedIn.",
  "vnc_url": "http://localhost:6080/vnc.html?...",
  "display": ":1"
}

// Phase 3a: Success
{
  "event": "login_success",
  "message": "LinkedIn login successful!",
  "status": "active",
  "session_path": "/sessions/123/linkedin_session.json"
}

// Phase 3b: Failure
{
  "event": "login_failed",
  "message": "Login timeout after 5 minutes",
  "status": "timeout"
}

// Error
{"event": "error", "message": "Failed to initialize browser: ..."}
```

## Current Status

### ✅ Implemented
- [ ] Frontend components and services
- [ ] Backend REST endpoints
- [ ] Browser session management (in-memory)
- [ ] WebSocket gateway with message flow
- [ ] Integration with accounts page
- [ ] Error handling and timeouts

### 🚧 Needs Work
- [ ] Playwright browser integration (real browser launch)
- [ ] Login detection (wait for LinkedIn /feed page)
- [ ] Session file capture and persistence
- [ ] Infrastructure (Xvfb, noVNC/VNC server)
- [ ] Database storage for sessions (currently in-memory)
- [ ] Security hardening (rate limits, CSRF, etc.)

See `REMOTE_BROWSER_LOGIN_NEXT_STEPS.md` for detailed implementation roadmap.

## Configuration

### Environment Variables
```bash
# Browser
DISPLAY=:1                              # Virtual X display
PLAYWRIGHT_HEADLESS=false               # Don't use headless mode
BROWSER_LOGIN_TIMEOUT=300               # Timeout in seconds

# VNC/noVNC
VNC_DISPLAY=:1
VNC_URL=http://localhost:6080/vnc.html
NOVNC_PORT=6080
```

### Backend Session Storage
- **Current**: In-memory (`app/browser.py`, `_sessions` dict)
- **Recommended for production**: Redis or PostgreSQL
- **TTL**: 300 seconds (5 minutes)

## Testing

### Quick Test
```bash
# 1. Terminal 1: Start backend
cd linkedin-backend
source venv/bin/activate
uvicorn app.main:app --reload

# 2. Terminal 2: Start frontend
cd linkedin-ui
npm run dev

# 3. Browser: Navigate to http://localhost:3000/accounts
# 4. Click "Add Account" → enter email
# 5. Click "Log In" → see RemoteBrowserLogin modal
# 6. Check browser console for WebSocket messages
```

### Automated Test
```python
# tests/test_browser_login.py
async def test_start_login():
    response = client.post(
        "/api/browser/start-login",
        json={"account_id": 1},
        headers={"Authorization": "Bearer " + token}
    )
    assert response.status_code == 200
    assert "session_token" in response.json()

async def test_websocket_connection():
    async with client.websocket_connect(
        f"/ws/gateway/{session_token}"
    ) as ws:
        data = await ws.receive_json()
        assert data["event"] == "init"
```

## Security Notes

1. **No passwords stored** - Credentials entered only in browser
2. **Session isolation** - Each login is independent with unique token
3. **Automatic expiration** - Sessions timeout after 5 minutes
4. **User verification** - Backend confirms account belongs to logged-in user
5. **HTTPS required** - Use WSS (secure WebSocket) in production
6. **CORS restricted** - Only specific origins allowed (localhost:3000, etc.)

## Troubleshooting

### WebSocket won't connect
- Check backend is running: `curl http://localhost:8000/health`
- Check firewall allows port 7000
- Check token is valid

### VNC iframe is blank
- Check noVNC server is running on port 6080
- Check Xvfb is running: `ps aux | grep Xvfb`
- Check DISPLAY env var is set correctly

### Login not detected
- Check browser console for WebSocket messages
- Verify Playwright is properly detecting LinkedIn /feed URL
- Check browser automation logic in `browser_gateway.py`

## Next Steps

1. **Short term**: Implement Playwright browser launch in `BrowserSession.initialize_browser()`
2. **Short term**: Implement login detection in `BrowserSession.wait_for_login()`
3. **Medium term**: Set up Xvfb + noVNC infrastructure
4. **Medium term**: Switch session storage from in-memory to Redis
5. **Long term**: Add security hardening and optimizations

See `REMOTE_BROWSER_LOGIN_GUIDE.md` for comprehensive architecture docs.
