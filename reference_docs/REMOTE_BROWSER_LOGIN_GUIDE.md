# Remote Browser Login System - Implementation Guide

## Overview

The Remote Browser Login system allows users to log into LinkedIn accounts securely through a web-based remote browser interface (VNC streaming). This system enables:

1. **Zero-knowledge authentication** - Backend never stores passwords
2. **VNC streaming** - Real-time browser display to the user
3. **Session persistence** - Capture and store LinkedIn session files
4. **Multi-account support** - Manage multiple LinkedIn accounts
5. **Rate-safe automation** - Login securely before automation starts

## Architecture

### Components

```
┌─────────────────────────────────────────────────────────────────┐
│                         Frontend (Next.js)                      │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ Accounts Page                                              │ │
│  │ - "Add Account" button → create account in DB             │ │
│  │ - "Log In" button → open RemoteBrowserLogin modal         │ │
│  └────────────────────────────────────────────────────────────┘ │
│                             ↓                                     │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ RemoteBrowserLogin Component                              │ │
│  │ - Calls: POST /api/browser/start-login                    │ │
│  │ - Receives: {session_token}                               │ │
│  │ - Opens: WebSocket ws://localhost:7000/ws/gateway/{token} │ │
│  │ - Displays: VNC iframe @ vnc_url from WebSocket messages  │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                             ↓
┌─────────────────────────────────────────────────────────────────┐
│                      Backend (FastAPI)                          │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ /api/browser/start-login (POST)                            │ │
│  │ - Verify account exists and belongs to user               │ │
│  │ - Create session token (UUID)                              │ │
│  │ - Store in-memory session metadata                         │ │
│  │ - Return {session_token, expires_in}                       │ │
│  └────────────────────────────────────────────────────────────┘ │
│                             ↓                                     │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ /ws/gateway/{session_token} (WebSocket)                   │ │
│  │ - Accept WebSocket connection                              │ │
│  │ - Call handle_browser_session()                            │ │
│  │ - Initialize browser with VNC display                      │ │
│  │ - Send status events (JSON) to client                      │ │
│  │ - Wait for login completion signal                         │ │
│  │ - Send final success/failure event                         │ │
│  └────────────────────────────────────────────────────────────┘ │
│                             ↓                                     │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ BrowserGateway (browser_gateway.py)                        │ │
│  │ - Manage browser instances                                 │ │
│  │ - Track session lifecycle                                  │ │
│  │ - Coordinate with automation agents                        │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                             ↓
┌─────────────────────────────────────────────────────────────────┐
│                   VNC Server & Browser                           │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ noVNC Server (TCP 6080)                                    │ │
│  │ - Streaming browser display via websockify                │ │
│  │ - VNC protocol → WebSocket → Frontend iframe              │ │
│  └────────────────────────────────────────────────────────────┘ │
│                             ↓                                     │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ Xvfb + Playwright Browser                                 │ │
│  │ - Virtual X display (e.g., :1)                            │ │
│  │ - Chromium browser instance                                │ │
│  │ - User controls via VNC/noVNC input                        │ │
│  │ - Automation monitoring for login completion              │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

## Flow Diagram

### User Initiates Login

```
User clicks "Log In" on account
    ↓
Frontend calls: POST /api/browser/start-login
    ↓
Backend creates session, returns {session_token}
    ↓
Frontend opens WebSocket: ws://localhost:7000/ws/gateway/{session_token}
    ↓
Backend initializes browser with Xvfb + Playwright
    ↓
Backend sends: {"event": "browser_ready", "vnc_url": "..."}
    ↓
Frontend renders: <iframe src={vnc_url} />
    ↓
User sees VNC browser display, logs into LinkedIn
    ↓
Automation detects login success, extracts session file
    ↓
Backend sends: {"event": "login_success", "session_path": "..."}
    ↓
Frontend closes modal, updates account status to "active"
```

## WebSocket Message Events

### Event: `init`
Sent when session is being initialized.
```json
{
  "event": "init",
  "message": "Initializing session..."
}
```

### Event: `browser_ready`
Sent when browser is ready for user interaction.
```json
{
  "event": "browser_ready",
  "message": "Browser ready at display :1. Please log in to LinkedIn.",
  "vnc_url": "http://localhost:6080/vnc.html?...",
  "display": ":1"
}
```

### Event: `status`
Optional progress updates during login process.
```json
{
  "event": "status",
  "message": "Waiting for LinkedIn login...",
  "status": "waiting"
}
```

### Event: `login_success`
Sent when LinkedIn login is confirmed.
```json
{
  "event": "login_success",
  "message": "LinkedIn login successful!",
  "status": "active",
  "session_path": "/sessions/123/linkedin_session.json"
}
```

### Event: `login_failed`
Sent when login fails or times out.
```json
{
  "event": "login_failed",
  "message": "Login timeout after 5 minutes",
  "status": "timeout"
}
```

### Event: `error`
Sent when an unexpected error occurs.
```json
{
  "event": "error",
  "message": "Failed to initialize browser: ..."
}
```

## Database Integration

### Account Model Fields

The `Account` model needs these fields (some may already exist):

```python
class Account(Base):
    __tablename__ = "accounts"
    
    id: int = Column(Integer, primary_key=True)
    user_id: int = Column(Integer, ForeignKey("users.id"))
    email: str = Column(String, unique=True)
    status: str = Column(String, default="pending")  # pending, active, inactive, error
    daily_limit: int = Column(Integer, default=20)
    created_at: datetime = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_used: Optional[datetime] = Column(DateTime, nullable=True)
    session_path: Optional[str] = Column(String, nullable=True)
```

### Session Storage

Session information is currently stored in-memory (`_sessions` dict in `browser.py`). For production:

1. **Option A: Redis** (recommended)
   - Fast access, automatic TTL expiration
   - Cluster-safe for multiple workers
   
   ```python
   import redis
   _redis = redis.Redis(host='localhost', port=6379, db=1)
   
   def create_session(token, account_id, email):
       session_data = {
           'account_id': account_id,
           'email': email,
           'created_at': datetime.now(tz=utc).isoformat(),
       }
       _redis.setex(token, 300, json.dumps(session_data))
   ```

2. **Option B: PostgreSQL**
   - Create `browser_sessions` table
   - Run cleanup job to remove expired sessions
   
3. **Option C: In-Memory (Current)**
   - Fine for development/testing
   - Single-instance only
   - Loses sessions on restart

## Playwright Integration

### Capturing Login Completion

The key challenge is detecting when the user has successfully logged in. Approaches:

#### 1. **Automation Monitoring (Recommended)**
```python
# In automation/session_manager.py
async def wait_for_linkedin_login(page, timeout=300):
    """Wait for successful LinkedIn login by monitoring page state."""
    try:
        # LinkedIn redirects to /feed after successful login
        await page.wait_for_url("**/feed", timeout=timeout*1000)
        return True
    except TimeoutError:
        return False
```

#### 2. **Cookie Detection**
```python
async def check_linkedin_session(page):
    """Check if LinkedIn session cookie exists."""
    cookies = await page.context.cookies()
    linkedin_cookies = {c['name']: c['value'] for c in cookies if 'linkedin' in c['domain'].lower()}
    return 'li_at' in linkedin_cookies  # LinkedIn auth token
```

#### 3. **API Integration**
```python
# Connect automation script to signal login completion
POST /api/browser/signal-login
{
  "session_token": "...",
  "success": true,
  "session_data": {...}
}
```

### Saving LinkedIn Session

```python
# In automation/session_manager.py
async def save_linkedin_session(page, account_id):
    """Extract and save LinkedIn session to file."""
    cookies = await page.context.cookies()
    storage_state = await page.context.storage_state()
    
    session_data = {
        'cookies': cookies,
        'storage_state': storage_state,
        'timestamp': datetime.now().isoformat(),
        'account_id': account_id,
    }
    
    session_path = f"sessions/{account_id}/linkedin_session.json"
    os.makedirs(os.path.dirname(session_path), exist_ok=True)
    
    with open(session_path, 'w') as f:
        json.dump(session_data, f, indent=2)
    
    return session_path
```

## Implementation Checklist

### Backend
- [x] Create `browser.py` with endpoints
- [x] Create `browser_gateway.py` with BrowserSession class
- [x] Add WebSocket endpoint at `/ws/gateway/{token}`
- [x] Register router in `main.py`
- [ ] Add `browser_sessions` table to models (if using DB storage)
- [ ] Integrate Playwright browser manager in `browser_gateway.py`
- [ ] Implement login detection mechanism
- [ ] Add session persistence (Redis or DB)
- [ ] Implement periodic session cleanup

### Frontend
- [x] Create `RemoteBrowserLogin.tsx` component
- [x] Create `services/browser.ts` API service
- [x] Update `accounts/page.tsx` to use component
- [ ] Add loading states and error handling
- [ ] Test VNC iframe rendering
- [ ] Add session timeout UI

### Infrastructure
- [ ] Configure Xvfb (virtual X display)
- [ ] Set up Playwright in Docker with headless mode disabled
- [ ] Configure noVNC server (port 6080)
- [ ] Set up VNC server (port 5900)
- [ ] Configure port forwarding for localhost

### Automation Integration
- [ ] Modify `session_manager.py` to detect login
- [ ] Implement session file capture
- [ ] Add API call to signal login completion
- [ ] Test full flow end-to-end

## Environment Variables

```bash
# Backend
VNC_DISPLAY=:1                          # Virtual display for browser
BROWSER_LOGIN_TIMEOUT=300               # Seconds
BROWSER_SESSION_TIMEOUT=300             # Seconds

# Frontend
NEXT_PUBLIC_VNC_URL=http://localhost:6080/vnc.html
NEXT_PUBLIC_WS_URL=ws://localhost:7000

# Infrastructure
XVF_SCREEN_SIZE=1280x1024x24
VNC_SERVER_PORT=5900
NOVNC_PORT=6080
```

## Testing

### Unit Tests
```python
# test_browser.py
async def test_start_login_creates_session():
    # Verify session is created with valid token
    pass

async def test_websocket_browser_ready():
    # Connect WebSocket, verify browser_ready event
    pass

async def test_login_success_updates_account():
    # Verify account status changes to "active"
    pass
```

### Integration Tests
```bash
# Start backend
cd linkedin-backend && uvicorn app.main:app --reload

# Start frontend
cd linkedin-ui && npm run dev

# Manual test:
# 1. Navigate to http://localhost:3000/accounts
# 2. Click "Add Account" → enter email
# 3. Click "Log In"
# 4. Wait for VNC iframe to appear
# 5. Navigate to LinkedIn.com and log in
# 6. Verify success message and account status update
```

## Troubleshooting

### VNC Not Displaying
- Check Xvfb is running: `ps aux | grep Xvfb`
- Check noVNC port: `lsof -i :6080`
- Check VNC server: `vncserver -list`

### WebSocket Connection Fails
- Check backend is running: `curl http://localhost:8000/health`
- Check CORS is configured for WebSocket
- Check firewall allows port 7000

### Login Not Detected
- Check browser automation is running
- Verify LinkedIn login detection logic
- Check session file is being saved

### Session Timeout
- Increase `SESSION_TIMEOUT_MINUTES` in `browser.py`
- Check network latency isn't causing delays

## Security Considerations

1. **No Password Storage** - Passwords are never transmitted to backend
2. **Session Isolation** - Each session is isolated and user-specific
3. **HTTPS/WSS** - Use secure WebSocket (wss://) in production
4. **Token Expiration** - Sessions expire after 5 minutes
5. **CORS Restrictions** - Database restricted to specific origins
6. **Rate Limiting** - Implement on `/start-login` endpoint
7. **Audit Logging** - Log all login attempts

## Future Enhancements

1. **Multi-user VNC** - Support multiple concurrent logins
2. **2FA Support** - Handle Two-Factor Authentication
3. **Browser Automation** - Auto-fill LinkedIn credentials if available
4. **Session Recording** - Optional recording for debugging
5. **Mobile Support** - Responsive VNC interface
6. **Linux Session** - Native Linux login instead of VNC
