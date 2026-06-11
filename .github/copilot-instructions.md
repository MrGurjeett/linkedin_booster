# Copilot Instructions — LinkedIn AI Growth Dashboard

> This file is the permanent memory and context guide for GitHub Copilot in this repository.
> Read it before every interaction. Never contradict rules stated here unless explicitly asked to change them.

---

## 1. Project Overview

A full-stack LinkedIn automation dashboard composed of three sub-projects:

| Sub-project | Path | Purpose |
|---|---|---|
| **Backend API** | `linkedin-backend/` | FastAPI + PostgreSQL REST API |
| **Frontend UI** | `linkedin-ui/` | Next.js 16 (App Router) + Tailwind dashboard |
| **Automation Agent** | `automation/` | Python + Playwright bots |

All three communicate at runtime via HTTP to `http://127.0.0.1:8000`.

---

## 2. Tech Stack

### Backend (`linkedin-backend/`)
- **Runtime:** Python 3.11+, virtual environment at `linkedin-backend/venv/`
- **Framework:** FastAPI
- **ORM:** SQLAlchemy (synchronous, `Session`)
- **Database:** PostgreSQL, database name `linkedin_automation`, local socket connection
  - `DATABASE_URL = "postgresql://localhost/linkedin_automation"`
  - No username/password (local peer auth)
- **Task queue:** Celery + Redis (`redis://localhost:6379/0`)
- **Auth:** JWT via `python-jose`, bcrypt via `passlib`
- **Run command:** `uvicorn app.main:app --reload` from `linkedin-backend/`
- **Python for scripts:** `linkedin-backend/venv/bin/python`

### Frontend (`linkedin-ui/`)
- **Framework:** Next.js 16.1.6 (App Router, `"use client"` pages)
- **Language:** TypeScript (strict)
- **Styling:** Tailwind CSS v4
- **UI primitives:** lucide-react icons, shadcn/ui components, radix-ui
- **Charts:** recharts (AreaChart, BarChart)
- **Run command:** `npm run dev` from `linkedin-ui/`
- **Dev server:** `http://localhost:3000`

### Automation Agent (`automation/`)
- **Runtime:** Python, venv at `automation/.venv/`
- **Browser automation:** Playwright
- **AI comments:** Azure OpenAI (env vars: `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_VERSION`, `AZURE_OPENAI_CHAT_DEPLOYMENT`)
- **Config file:** `config.yaml` (keywords, delays, schedule — NOT daily limits, those come from DB)

---

## 3. Database Schema

### Tables

**`users`** — Authentication
- `id`, `email` (unique), `password` (bcrypt hash)

**`campaigns`** — Outreach campaigns
- `id`, `name` (unique), `type` (`"lead"` | `"warmup"` | `"standard"`)
- `message`, `message_template`
- `connection_limit` (default 50), `message_limit` (default 50)
- `profile_visit_limit` (default 20), `like_limit` (default 15), `comment_limit` (default 5)
- `delay_seconds` (default 10), `status`, `task_id`
- `created_at` — `TIMESTAMP WITHOUT TIME ZONE`, stored as **naive UTC**

**`leads`** — Lead profiles
- `id`, `name`, `company`, `linkedin_url`
- `campaign` (legacy string), `campaign_id` (FK int)
- `status` (`"pending"` | `"connection_sent"` | `"contacted"` | `"replied"`), `last_action`, `created_at`

**`activity_logs`** — Automation event log
- `id`, `campaign_id`, `action`, `target`, `status`
- `created_at` — `TIMESTAMP WITHOUT TIME ZONE`, stored as **naive UTC**

**`accounts`** — LinkedIn accounts
- `id`, `email` (unique), `status`, `daily_limit`, `created_at`

**`settings`** — Key-value config store
- `id`, `key` (unique), `value`
- Known keys: `openai_api_key`, `daily_connection_limit`, `daily_message_limit`, `daily_profile_visit_limit`, `daily_like_limit`, `daily_comment_limit`, `action_delay_seconds`, `proxy_server`

### Critical DB Rules
1. **All `DateTime` columns are naive UTC** — `Column(DateTime)` with `default=lambda: datetime.now(timezone.utc)`. No timezone info stored.
2. **Always cast dates as `created_at::date`** — never use `DATE(created_at AT TIME ZONE 'UTC')`. The PostgreSQL session timezone may be IST (`Asia/Kolkata`), so AT TIME ZONE conversion shifts dates incorrectly.
3. **Raw SQL via `sqlalchemy.text()`** for aggregate/analytics queries; ORM for simple CRUD.
4. **No Alembic** — schema is managed by `models.Base.metadata.create_all(bind=engine)` on startup.

### Canonical `activity_logs` Action Strings
| Event | `action` string |
|---|---|
| Connection request sent | `connection_sent` |
| Message sent | `message_sent` |
| Reply received | `reply_received` |
| Profile visited | `profile_visited` |
| Post liked | `post_liked` |
| Post commented | `post_commented` |

---

## 4. Backend Architecture

### File Layout
```
linkedin-backend/app/
  main.py          # FastAPI app, CORS, router registration
  database.py      # SQLAlchemy engine, SessionLocal, get_db()
  models.py        # ORM models (source of truth for schema)
  schemas.py       # Pydantic request/response models
  auth.py          # JWT auth, /register, /login, get_current_user()
  campaigns.py     # /campaigns CRUD + /campaigns/{id}/progress
  leads.py         # /leads CRUD
  accounts.py      # /accounts CRUD
  settings.py      # /settings GET+POST (key-value store)
  logs.py          # /logs POST (internal), GET (UI), /logs/daily-count
  dashboard.py     # /dashboard/stats, /dashboard/analytics
  celery_worker.py # Celery app instance
  tasks.py         # Celery task definitions
```

### API Conventions
- **Auth:** All endpoints except `POST /register`, `POST /login`, `POST /logs`, `GET /logs/daily-count` require `Authorization: Bearer <token>`.
- **Router prefix:** None — all routes are at root level (e.g. `/campaigns`, not `/api/campaigns`).
- **Error responses:** `HTTPException` with appropriate status codes.
- **Settings pattern:** `GET /settings` returns all keys as a flat dict; `POST /settings` accepts `SettingsUpdate` Pydantic model.

### Key Endpoints
| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/register` | No | Create user |
| POST | `/login` | No | Get JWT token |
| GET/POST | `/settings` | Yes | Global config key-value store |
| GET | `/campaigns` | Yes | List all campaigns |
| POST | `/campaigns` | Yes | Create campaign |
| GET | `/campaigns/{id}/progress` | Yes | Per-action progress vs limits |
| GET | `/dashboard/stats` | Yes | All-time KPI totals |
| GET | `/dashboard/analytics?range=7d\|30d\|90d` | Yes | Time-ranged KPIs + sparklines |
| POST | `/logs` | No | Log automation action |
| GET | `/logs/daily-count?action_type=&date=` | No | Count today's actions for safety layer |

### `dashboard/analytics` Response Shape
```json
{
  "connections": 368,
  "messages": 84,
  "replies": 35,
  "visits": 106,
  "likes": 171,
  "comments": 108,
  "trend": {
    "connections": -13.4,
    "messages": -12.5,
    "replies": -12.5,
    "visits": 35.9,
    "likes": 3.6,
    "comments": 44.0
  },
  "sparklines": {
    "connections": [{"day": "2026-03-04", "value": 9}, ...],
    "messages": [...],
    ...
  }
}
```
- Top-level keys (`connections`, `messages`, etc.) = count in current period
- `trend.<key>` = % change vs prior period (null if no prior data)
- `sparklines.<key>` = array of `{day, value}` objects, length = number of days in range (inclusive)

---

## 5. Frontend Architecture

### File Layout
```
linkedin-ui/src/
  app/                    # Next.js App Router pages ("use client" on all)
    layout.tsx
    page.tsx
    dashboard/page.tsx
    campaigns/page.tsx
    leads/page.tsx
    accounts/page.tsx
    settings/page.tsx
    logs/page.tsx
    login/page.tsx
    signup/page.tsx
    analytics/page.tsx
    lead-campaign/page.tsx
    messages/page.tsx
    scheduler/page.tsx
  components/
    sidebar/sidebar.tsx
    navbar/navbar.tsx
    ui/                   # shadcn primitives
  services/               # API client modules (one per domain)
    api.ts                # BASE_URL, apiFetch, authHeaders, jsonHeaders
    auth.ts
    campaigns.ts
    dashboard.ts
    leads.ts
    accounts.ts
    logs.ts
    settings.ts
  utils/
  lib/utils.ts
```

### Frontend Coding Rules
1. **All pages are `"use client"`** — add directive at top of every page file.
2. **Single `export default`** per file — never add a second `export default function`.
3. **API calls go through `src/services/*.ts`** — never call `fetch()` directly in a page.
4. **`apiFetch<T>()`** from `services/api.ts` handles base URL, error throwing, and JSON parsing.
5. **Auth token** stored in `localStorage.getItem("token")`. Check token in `useEffect` on mount; redirect to `/login` if missing.
6. **`Promise.allSettled`** (not `Promise.all`) for parallel fetches — prevents one failure wiping all data.
7. **`useRef`** for values used inside `useCallback` that should not trigger re-renders (avoids stale closures).
8. **Never shadow the `range` identifier** — use `time_range` as the variable name and pass `alias="range"` in backend Query params.

### Settings Interface (current)
```typescript
export interface Settings {
  openai_api_key?: string
  daily_connection_limit?: string | number
  daily_message_limit?: string | number
  daily_profile_visit_limit?: string | number
  daily_like_limit?: string | number
  daily_comment_limit?: string | number
  proxy_server?: string
  action_delay_seconds?: string | number
}
```

### Campaign Types → Visible Action Cards
| Campaign Type | Action cards shown in creation UI |
|---|---|
| `lead` | connection_limit, message_limit, like_limit, comment_limit |
| `warmup` | profile_visit_limit, like_limit, comment_limit |
| `standard` | all 5 |

### Campaign Progress Interface
```typescript
export interface ActionProgress { completed: number; limit: number; pct: number }
export interface CampaignProgress {
  campaign_id: number; campaign_name: string; campaign_type: string
  progress: {
    connections: ActionProgress; messages: ActionProgress; visits: ActionProgress
    likes: ActionProgress; comments: ActionProgress
  }
}
```

---

## 6. Automation Agent Architecture

### Key Modules
| File | Purpose |
|---|---|
| `safety_check.py` | **Central safety gate** — computes allowed action count |
| `activity_logger.py` | HTTP client posting to `POST /logs` |
| `config_loader.py` | Reads `config.yaml` for delays/keywords/schedule |
| `connect.py` | LinkedIn connection requests |
| `auto_like.py` | Feed post liking |
| `comment.py` | AI-generated post comments |
| `profile_visitor.py` | Profile visit automation |
| `session_manager.py` | Browser session / Playwright context |
| `smart_locator.py` | Hybrid AI element locator |

### `safety_check.py` — How It Works
```python
get_allowed_count(campaign_id, action_key, campaign_limit) -> int
```
1. GET `/campaigns/{id}/progress` → count campaign-level actions already done
2. GET `/settings` → fetch daily limit for this action type
3. GET `/logs/daily-count?action_type=&date=` → count today's actions (all campaigns)
4. Returns `min(campaign_remaining, daily_remaining)`
5. Falls back to hardcoded defaults if backend is unreachable

### Action Key Mapping in Safety Layer
| `action_key` | Settings key | Progress field |
|---|---|---|
| `connection_sent` | `daily_connection_limit` | `connections` |
| `message_sent` | `daily_message_limit` | `messages` |
| `profile_visit` | `daily_profile_visit_limit` | `visits` |
| `like` | `daily_like_limit` | `likes` |
| `comment` | `daily_comment_limit` | `comments` |

### Config Rules
- **Daily limits come from DB** (`/settings`), NOT `config.yaml`
- **Delays** come from `config_loader.get_delays()` → `config.yaml`
- **Keywords** come from `config_loader.get_keywords()` → `config.yaml`
- Every automation function signature: `(page, max_X=None, campaign_id=None)`
- Always call `_log_remote(campaign_id, action, target, status)` after each action
- `activity_logger.log_action` silently swallows all errors — automation is never interrupted

### Subprocess Execution Rules (tasks.py)
- **Always use `FRAMEWORK_PYTHON`** (the `.venv` inside `automation/`) for all automation subprocesses — never `sys.executable`
- **Always set `cwd=_FRAMEWORK_DIR`** so scripts resolve `.env` and `linkedin_session.json` correctly
- `_FRAMEWORK_DIR` is computed once at module load: `os.normpath(os.path.join(os.path.dirname(__file__), '..', '..', 'automation'))`
- `FRAMEWORK_PYTHON = os.path.join(_FRAMEWORK_DIR, '.venv', 'bin', 'python')`

### Lead Campaign Runner
- **Default message**: `"Hi {name}, I would love to connect."`  — used when `--message-template` is empty
- **Limit args passed via CLI**: `--connection-limit`, `--message-limit`, `--like-limit`, `--comment-limit`
- **`limit == 0`** → skip that action entirely for all leads
- **`limit > 0`** → enforce; stop processing more leads once count reached (for connections)
- `fetch_leads` fetches statuses `["pending", "connection_sent"]` — not just `"pending"`

---

## 7. Default Values Reference

### Campaign Limits (per-campaign)
| Field | Default | Min |
|---|---|---|
| `connection_limit` | 50 | 0 |
| `message_limit` | 50 | 0 |
| `profile_visit_limit` | 20 | 0 |
| `like_limit` | 15 | 0 |
| `comment_limit` | 5 | 0 |

**A value of `0` disables that action entirely.** The backend schema uses `Field(ge=0)` and the UI uses `min="0"`. Never treat `0` as a fallback trigger.

### Global Daily Limits (settings table)
| Key | Default |
|---|---|
| `daily_connection_limit` | 20 |
| `daily_message_limit` | 40 |
| `daily_profile_visit_limit` | 60 |
| `daily_like_limit` | 50 |
| `daily_comment_limit` | 20 |
| `action_delay_seconds` | 20 |

---

## 8. Known Issues & Fixed Bugs (do not reintroduce)

1. **`Promise.all` → `Promise.allSettled`** — `Promise.all` caused all dashboard data to silently disappear when any single fetch failed.
2. **`DATE(created_at AT TIME ZONE 'UTC')` is banned** — PostgreSQL session timezone is IST; this shifts naive UTC timestamps to wrong days. Always use `created_at::date`.
3. **`range` variable shadowing** — Python's `range` builtin must not be used as a Query parameter name. Use `time_range: str = Query(default="7d", alias="range")`.
4. **Stale `useCallback` closure** — Use `useRef` to hold the latest value of state variables read inside `useCallback` deps array.
5. **Duplicate `export default`** — A page file must have exactly one `export default`. The old `campaigns/page.tsx` had the full old component appended after the new one during a partial rewrite.
6. **Sparkline inclusive end date** — Range loop must use `(end_date - start_date).days + 1` to include today.
7. **Wrong Python for automation subprocesses** — `tasks.py` must use `FRAMEWORK_PYTHON` (the `.venv` inside `automation/`) when spawning `lead_campaign_runner.py`, `scheduler.py`, or `test_all_features.py`. Using `sys.executable` (backend venv) causes an immediate `ImportError` on Playwright and makes the campaign appear to complete in ~6 seconds with nothing done.
8. **`or` fallback breaks zero limits** — Never use `campaign.like_limit or 5` — this converts an intentional `0` back to `5`. Always use `campaign.like_limit if campaign.like_limit is not None else 5`.
9. **`limit == 0` must not be treated as limit-reached** — Pre-flight checks in `tasks.py` must guard with `if limit > 0:` before comparing count >= limit. A zero limit means the action is disabled, not exhausted.
10. **`fetch_leads` must include `connection_sent` status** — Only filtering `status == 'pending'` drops leads that had a connection sent in a previous partial run. Query must use `status.in_(['pending', 'connection_sent'])`.
11. **Campaign list must be sorted: running first, then `created_at DESC`** — `GET /campaigns` uses `ORDER BY CASE WHEN status='running' THEN 0 ELSE 1 END, created_at DESC`.
12. **Lead list must be sorted: running-campaign leads first, then `created_at DESC`** — `GET /leads` builds a set of running campaign IDs and Python-sorts leads by priority then timestamp.
13. **All subprocess calls must set `cwd=_FRAMEWORK_DIR`** — The framework scripts resolve `.env` and `linkedin_session.json` relative to their own directory; without `cwd` they look in the backend directory and silently fail to load credentials.
14. **`passlib` + `bcrypt>=4.1` incompatibility** — Newer `bcrypt` removed `__about__` attribute, breaking `passlib`. Pin `bcrypt==4.0.1` in requirements until `passlib` is updated.
15. **`searchLeadActivity` returns `LeadSummary` not `LeadEngagement`** — The field is `connected` (not `connections`). When mixing with `LeadEngagement` state, map `connected` → `connections`.
16. **Venv shebangs break on folder rename** — Python venvs hard-code absolute paths in shebang lines. After moving the project directory, recreate venvs with `python3 -m venv <path>` and reinstall requirements.
17. **WebSocket login blocking on receive_json()** — `app/browser_gateway.py` WebSocket handler must NOT call `await websocket.receive_json()` after accepting connection. Frontend does not send login message; blocking waits forever and never executes `run_login_capture()`. Set `email = None` and proceed immediately to `handle_browser_session()`.
18. **Playwright does not support `env` parameter** — `browser = p.chromium.launch(**launch_kwargs)` does NOT accept `"env"` field in `launch_kwargs`. Playwright Python uses standard child process inheritance. Instead, use `os.environ["DISPLAY"] = display_env` in parent process before launching Playwright.
19. **HEADLESS_MODE must default to false for VNC** — `docker-compose.yml` `browser_gateway` service must set `HEADLESS_MODE: ${HEADLESS_MODE:-false}` (not `true`). When headless=True, Chromium ignores DISPLAY and renders to memory; no window appears for VNC to capture.
20. **Browser gateway WebSocket must import and call run_login_capture()** — `app/browser_gateway.py` must import `run_login_capture` and `decode_browser_session_token` from `app.services.browser_gateway`. WebSocket handler accepts connection, decodes JWT, then calls `handle_browser_session()` which calls `await asyncio.to_thread(run_login_capture, account_id, user_id)`. Without this call, browser never launches and login never begins.
21. **DISPLAY inheritance requires explicit os.environ assignment** — Set `os.environ["DISPLAY"] = display_env` in `run_login_capture()` **before** entering `with sync_playwright() as p:` block. Child Chromium process then inherits DISPLAY from parent Python process environment. Verify in logs: if `Launching browser` appears without `DISPLAY environment for browser: :99`, the display will not be captured by VNC.
22. **Frontend noVNC not launching automatically** — `linkedin-ui/src/components/RemoteBrowserLogin.tsx` must: (a) Use `apiFetch()` instead of direct fetch to get session token, (b) Connect to correct WebSocket path `/api/ws/browser/{token}`, (c) Use proper BASE_URL configuration. Old code did direct fetch and wrong WebSocket path, preventing automatic window opening. Frontend iframe only displays after receiving `browser_ready` event with valid `vnc_url` from WebSocket.

---

## 9. Development Workflow

### Starting Services
```bash
# Backend
cd linkedin-backend
source venv/bin/activate
uvicorn app.main:app --reload

# Redis (required for Celery)
redis-server

# Celery worker (optional)
cd linkedin-backend
source venv/bin/activate
celery -A app.celery_worker worker --loglevel=info

# Frontend
cd linkedin-ui
npm run dev
```

### Running Backend Scripts
```bash
# Always use the backend venv
cd linkedin-backend && source venv/bin/activate && python <script.py>
```

### Running Automation Agent
```bash
cd automation && source .venv/bin/activate && python <script.py>
```

---

## 10. Browser Gateway Remote Login Architecture

### Overview
The Browser Gateway enables remote LinkedIn login via VNC (virtual display) streaming. It launches a Chromium browser inside a Docker container with an Xvfb virtual display, allowing users to see and interact with the login screen through a web browser (noVNC).

### VNC Stack Components
| Component | Port | Purpose |
|---|---|---|
| **Xvfb** | N/A | Virtual X display server on `:99` (1280x800x24) |
| **Fluxbox** | N/A | Window manager for `:99` |
| **x11vnc** | 5900 | VNC server streaming `:99` to RFB protocol |
| **websockify** | 6080 | WebSocket bridge: noVNC client (6080) ↔ x11vnc (5900) |
| **FastAPI** | 7000 | Browser Gateway API + WebSocket endpoint |

### Container Configuration
- **Build context**: `./linkedin-backend` (contains requirements.txt and start_browser_env.sh)
- **Startup script**: `/start_browser_env.sh` (315 lines — initializes VNC stack, then runs uvicorn)
- **Environment variables**:
  - `DISPLAY=:99` (explicitly set in docker-compose and startup script)
  - `HEADLESS_MODE=false` (or `${HEADLESS_MODE:-false}` — MUST default to false)
  - `DATABASE_URL`, `REDIS_URL`, `JWT_SECRET_KEY` (for authentication and backend access)

### Login Flow
```
1. Frontend initiates WebSocket to /ws/browser/{session_token}
   ↓
2. websocket_browser_login() in app/browser_gateway.py
   - Accepts connection
   - Decodes JWT token → account_id, user_id
   - Sets email = None (no JSON message received from frontend)
   ↓
3. Calls handle_browser_session(account_id, user_id, email, send_message)
   - Initializes session (sets VNC URL, display)
   - Sends "browser_ready" event to frontend with noVNC URL
   ↓
4. Calls run_login_capture(account_id, user_id) in thread
   - Sets os.environ["DISPLAY"] = ":99"
   - Launches Playwright: with sync_playwright() as p:
   - Chromium launches with headless=False, attached to DISPLAY=:99
   - Navigates to LinkedIn login page
   ↓
5. User sees Chromium window in noVNC web player
   - Enters LinkedIn credentials manually
   - Completes any 2FA challenges
   ↓
6. run_login_capture() detects successful login (cookie extraction)
   - Saves session cookies to /sessions/account_{id}/session.json
   - Returns success result
   ↓
7. WebSocket sends "login_success" event to frontend
```

### Key Files
| File | Purpose |
|---|---|
| `app/browser_gateway.py` | WebSocket handler + session management |
| `app/services/browser_gateway.py` | Playwright launch logic + login capture |
| `linkedin-backend/start_browser_env.sh` | Container startup (VNC + FastAPI) |
| `docker-compose.yml` | Service definition with DISPLAY=:99, HEADLESS_MODE=false |
| `linkedin-backend/Dockerfile` | Base image with VNC packages (Xvfb, x11vnc, websockify, noVNC) |

### Critical Code Sections

**1. WebSocket Handler (app/browser_gateway.py:243-272)**
```python
@app.websocket("/ws/browser/{session_token}")
async def websocket_browser_login(websocket: WebSocket, session_token: str):
    await websocket.accept()
    
    try:
        # Decode JWT to get account_id and user_id
        account_id, user_id = decode_browser_session_token(session_token)
        logger.info(f"WebSocket connection accepted: account_id={account_id}, user_id={user_id}")
        
        # CRITICAL: Do NOT call receive_json() — frontend does not send message
        email = None
        
        # Immediately proceed to browser launch
        async def send_message(payload):
            await websocket.send_text(json.dumps(payload))
        
        success = await handle_browser_session(
            account_id=account_id,
            user_id=user_id,
            email=email,
            send_message=send_message,
        )
```

**2. Browser Launch (app/services/browser_gateway.py:205-227)**
```python
# Set DISPLAY in current process — child Chromium will inherit
display_env = os.environ.get("DISPLAY", VNC_DISPLAY)
os.environ["DISPLAY"] = display_env

logger.info(f"DISPLAY environment for browser: {display_env}")

launch_kwargs = {
    "headless": HEADLESS_MODE,  # Must be False from docker-compose
    "args": [
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-gpu",
        "--disable-blink-features=AutomationControlled",
        "--window-size=1280,800",
    ],
}

with sync_playwright() as p:
    browser = p.chromium.launch(**launch_kwargs)  # Chromium inherits DISPLAY
```

**3. Configuration (docker-compose.yml)**
```yaml
browser_gateway:
  environment:
    DISPLAY: :99
    HEADLESS_MODE: ${HEADLESS_MODE:-false}  # CRITICAL: defaults to false
```

### Testing & Debugging

**Verify VNC stack is running:**
```bash
docker exec linkedin_browser_gateway ps aux | grep -E 'Xvfb|fluxbox|x11vnc|websockify'
```

**Verify Chromium launches when login is initiated:**
```bash
docker exec linkedin_browser_gateway ps aux | grep chromium
# Should show: root ... chromium --no-sandbox --disable-dev-shm-usage ...
```

**Check container logs:**
```bash
docker logs linkedin_browser_gateway | grep -E 'DISPLAY environment|Launching browser|WebSocket connection'
# Expected output:
#   WebSocket connection accepted: account_id=1, user_id=42
#   Browser login initiated: account_id=1, user_id=42
#   Starting login capture thread for account_id=1, user_id=42
#   DISPLAY environment for browser: :99
#   Launching browser: account_id=..., proxy=none, display=:99, headless=False
```

**Access noVNC:**
```
http://SERVER_IP:6080/vnc.html
```

---

## 11. Session-Based Login Architecture

**Overview:** LinkedIn sessions are captured once during manual login via VNC, then reused for all automation runs. This eliminates the need for VNC login every time and provides a professional automation experience.

### Session Lifecycle

```
FIRST LOGIN (User initiates)
  User clicks "Connect LinkedIn" 
  → Frontend calls POST /browser/start-login
  → WebSocket connects to /ws/browser/{token}
  → Backend launches VNC browser
  → User logs in manually via noVNC
  → run_login_capture() detects successful login
  → Playwright storage_state saved to /sessions/account_{id}/storage_state.json
  → Database updated: session_path, status="connected", connected_at
  → WebSocket sends login_success event
  → Frontend closes modal, shows "Connected"

RETURNING USER (Automation runs)
  Automation starts campaign
  → Campaign linked to account via linkedin_account_id
  → lead_campaign_runner calls start_browser(account_id=123)
  → Browser loads /sessions/account_123/storage_state.json
  → Playwright context created with saved session
  → Browser navigates to /feed
  → User already authenticated (cookies loaded)
  → Automation runs immediately without login prompt

SESSION EXPIRED (Detected automatically)
  Automation tries to navigate to /feed
  → Redirected to linkedin.com/login or /checkpoint
  → Session marked as expired
  → Frontend shows "Reconnect" button
  → User clicks "Reconnect"
  → Same VNC login flow repeats
```

### Session File Structure

```
/sessions/
  /account_1/
    storage_state.json       (Playwright storage state)
  /account_2/
    storage_state.json
  /account_3/
    storage_state.json
```

**File contents (storage_state.json):**
```json
{
  "cookies": [
    {
      "name": "li_at",
      "value": "AQGZr...",
      "domain": ".linkedin.com",
      "path": "/",
      "expires": 1234567890,
      "httpOnly": true,
      "secure": true,
      "sameSite": "Lax"
    },
    ...
  ],
  "origins": []
}
```

### Automation Session Loading

**File:** `automation/browser.py`

```python
def start_browser(account_id: int = None):
    """Load saved session for account_id, or start fresh."""
    session_file = get_session_path_for_account(account_id)
    # account_id=123 → /sessions/account_123/storage_state.json
    # account_id=None → legacy LINKEDIN_SESSION_PATH (env var)
    
    if os.path.exists(session_file):
        context = browser.new_context(storage_state=session_file)
    else:
        context = browser.new_context()  # No saved session
    
    page.goto("https://www.linkedin.com/feed")
    
    # Detect if session expired (redirected to /login)
    if "login" in page.url:
        # Session expired, need manual reconnect
```

### Campaign-Account Linking

**Model:** `LinkedInAccount`
- `id` (PK)
- `session_path` (path to storage_state.json)
- `status` ("connected" | "session_expired" | "verification_required" | "error")
- `connected_at` (ISO timestamp)
- `updated_at`

**Model:** `Campaign`
- `linkedin_account_id` (FK to LinkedInAccount)

**Automation:**
```python
# In lead_campaign_runner.py
campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
account_id = campaign.linkedin_account_id
browser, page = start_browser(account_id=account_id)
```

### Session Validation Endpoint

**Endpoint:** `POST /browser/check-session`

**Usage:** Frontend "Check Session" button or pre-automation validation

**Request:**
```json
{
  "account_id": 123
}
```

**Response:**
```json
{
  "ok": true,
  "valid": true,
  "expired": false,
  "detail": "Session is valid",
  "status": "connected",
  "last_checked": "2026-03-15T10:30:00Z"
}
```

**Implementation:**
1. Opens headless browser
2. Loads saved session (storage_state.json)
3. Navigates to linkedin.com/feed
4. Checks if redirected to /login (session expired)
5. Returns validity status
6. Updates DB status if expired

### Session Validation in Automation

**File:** `linkedin-backend/app/jobs/campaign_jobs.py`

**Pre-automation check:**
```python
linkedin_account = db.query(LinkedInAccount).filter(
    LinkedInAccount.id == campaign.linkedin_account_id
).first()

if not _validate_session_before_automation(db, linkedin_account, campaign_id):
    campaign.status = "stopped"
    db.commit()
    return "Campaign stopped: LinkedIn session is invalid. Please reconnect."
```

**Validation function checks:**
1. Account exists and has session_path
2. Session file exists on disk
3. Session file is readable (valid JSON)
4. Session has cookies (not empty)
5. Account status is "connected"

### Frontend Account Page

**Display states:**

| State | Button | Timestamp | Icon |
|-------|--------|-----------|------|
| Connected | "Disconnect" + "Check Session" | Last connected date | ✅ Green |
| Session Expired | "Reconnect" | — | ⏰ Yellow |
| Disconnected | "Connect LinkedIn" | — | ❌ Red |
| Error | "Reconnect" | — | ❌ Red |

**Session timestamp example:**
```
Connected: Mar 15, 2026 10:30 AM
```

### Security Considerations

1. **Cookies never exposed to frontend** — storage_state.json remains server-side only
2. **File permissions** — session files have restricted permissions (mode 0600)
3. **Automatic cleanup** — expired sessions not automatically deleted (manual review recommended)
4. **Per-account isolation** — sessions stored in separate directories by account_id
5. **Session validation before automation** — prevents using expired sessions

### Backward Compatibility

- Existing code still works if account has no session_path
- Falls back to manual login in automation if session missing
- Frontend can still trigger VNC login manually
- `POST /browser/start-login` still works for new connections

### Related Files

| File | Purpose |
|---|---|
| `automation/browser.py` | Session loading, per-account paths |
| `linkedin-backend/app/services/browser_gateway.py` | `check_session_validity()` function |
| `linkedin-backend/app/browser.py` | `POST /browser/check-session` endpoint |
| `linkedin-backend/app/jobs/campaign_jobs.py` | `_validate_session_before_automation()` |
| `linkedin-backend/app/models/linkedin_account.py` | `session_path`, `status`, `connected_at` fields |
| `linkedin-ui/src/services/accounts.ts` | `checkSessionValidity()` helper |
| `linkedin-ui/src/app/accounts/page.tsx` | Account status UI with session checking |

---

## 12. Architectural Principles

1. **Backend is the single source of truth** for all limits, settings, and logs. Automation scripts must query the API; do not read limits from `config.yaml`.
2. **No Alembic** — all schema changes go in `models.py`; the app creates tables on startup.
3. **Service modules** in `linkedin-ui/src/services/` are the only place raw `apiFetch` calls are made. Pages import from services, never call `fetch` directly.
4. **Safety layer is mandatory** — all automation scripts must call `get_allowed_count()` from `safety_check.py` before executing actions.
5. **Silent failure for logging** — `activity_logger.log_action` must never raise; automation continuity takes priority over logging.
6. **CORS** is locked to `localhost:3000` and `127.0.0.1:3000` only.
7. **JWT tokens** are stored in `localStorage`. Token key is `"token"`. All authenticated API calls use `Authorization: Bearer <token>`.
8. **Session-based login** — LinkedIn sessions are captured once, stored server-side, and reused. VNC is only for first login or reconnect. Never require VNC for every automation run.
