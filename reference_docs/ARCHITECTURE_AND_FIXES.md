# Architecture & Fixes — March 15, 2026

## Summary of Changes

### 1. Documentation Organization ✅
- Created `/reference_docs/` folder for all historical documentation
- Moved 15+ markdown files containing implementation notes, browser gateway fixes, and step-by-step guides
- Keeps root directory clean with only essential files:
  - `README.md` - Main documentation
  - `Copilot-Instructions.md` - Development standards
  - `.github/copilot-instructions.md` - Extended architectural guidelines

**Files moved to reference_docs/:**
- BROWSER_GATEWAY_DELIVERABLES.md
- BROWSER_GATEWAY_FIX.md
- BROWSER_GATEWAY_QUICKREF.md
- BROWSER_GATEWAY_SUMMARY.md
- BROWSER_GATEWAY_TROUBLESHOOTING.md
- FRAMEWORK_ANALYSIS_AND_FIXES.md
- IMPLEMENTATION_STEP2.md
- IMPLEMENTATION_STEP3.md
- IMPLEMENTATION_STEP4.md
- INDEX.md
- README_BROWSER_GATEWAY_FIX.md
- REMOTE_BROWSER_LOGIN_GUIDE.md
- REMOTE_BROWSER_LOGIN_NEXT_STEPS.md
- REMOTE_BROWSER_LOGIN_README.md
- SOLUTION_COMPLETE.md

---

### 2. API Routing Architecture ✅

**Three-Layer Request Path:**
```
Browser (External)
  ↓
http://SERVER_IP:3001/api/browser/start-login
  ↓ (nginx reverses to internal Docker network)
boostlink_staging_nginx:80/api/browser/start-login
  ↓ (matches location /api/)
boostlink_staging_backend:8000/api/browser/start-login
  ↓ (FastAPI with root_path="/api")
Router with prefix="/api/browser"
  ↓
@router.post("/start-login")
```

**Frontend → Nginx → Backend Path Mapping:**

| Layer | Path | Service | Port |
|-------|------|---------|------|
| Browser | `/api/browser/start-login` | - | 3001 |
| Nginx | `/api/browser/start-login` | - | - |
| Backend | `/api/browser/start-login` | boostlink_staging_backend | 8000 |

---

### 3. WebSocket Routing Fix ✅

**Problem:** Frontend calling `/api/ws/browser/{token}` but nginx had location `/api/browser/ws/`
- These paths didn't match
- Request would fall through to `/api/` location
- Sent to backend instead of browser_gateway
- Backend has no WebSocket handler, returns 404

**Solution:** Updated nginx location from `/api/browser/ws/` to `/api/ws/browser/`

**Frontend → Nginx → Browser Gateway Path Mapping:**

| Layer | Path | Service | Port |
|-------|------|---------|------|
| Browser | `/api/ws/browser/{token}` | - | 3001 |
| Nginx | `/api/ws/browser/{token}` | - | - |
| Browser Gateway | `/ws/browser/{token}` | boostlink_staging_browser_gateway | 7000 |

Note: Nginx location matching is **order-dependent** for similar prefixes. More specific locations (like `/api/ws/browser/` with 17 chars) must be placed BEFORE less specific ones (like `/api/` with 5 chars) to match correctly.

---

### 4. nginx Configuration ✅

**File:** `nginx/nginx-staging.conf`

**Key Features:**
- Upstream blocks define service endpoints (with ports)
- Proxy rules reference upstream blocks by name (no ports inline)
- WebSocket location BEFORE API location (specificity order)
- Path preservation: `proxy_pass http://backend;` (no /api/, nginx appends request path)
- Proper headers: X-Real-IP, X-Forwarded-For, X-Forwarded-Proto

**Routing Rules:**
```nginx
location /api/ws/browser/ {
    # WebSocket: strips /api/, preserves /ws/browser/
    proxy_pass http://browser_gateway/ws/browser/;
    # Frontend: /api/ws/browser/{token}
    # Browser Gateway receives: /ws/browser/{token}
}

location /api/ {
    # REST API: preserves full path
    proxy_pass http://backend;
    # Frontend: /api/browser/start-login
    # Backend receives: /api/browser/start-login
}
```

---

### 5. Backend Routes ✅

**FastAPI Main App** (app/main.py)
- `root_path="/api"` - for OpenAPI documentation only, doesn't affect routing

**Browser Router** (app/browser.py) 
- Prefix: `/api/browser`
- Endpoints:
  - `POST /start-login` → `/api/browser/start-login`
  - `POST /check-session` → `/api/browser/check-session`
  - `GET /status/{session_token}` → `/api/browser/status/{token}`
  - `POST /complete-login` → `/api/browser/complete-login`
  - `POST /cancel/{session_token}` → `/api/browser/cancel/{token}`
  - `GET /available` → `/api/browser/available`

**Browser Gateway App** (app/browser_gateway.py)
- Runs as separate FastAPI instance on port 7000
- Endpoints:
  - `WebSocket /ws/browser/{session_token}` → direct route (no /api prefix)

---

### 6. Frontend API Calls ✅

**Service Layer** (src/services/api.ts)
- `BASE_URL = "/api"` (via NEXT_PUBLIC_API_URL environment variable)
- `apiFetch(path)` automatically prepends BASE_URL

**Component Calls** (src/components/RemoteBrowserLogin.tsx)
```typescript
// Browser login session start
apiFetch("/browser/start-login", { ... })
// Combined with BASE_URL: /api + /browser/start-login = /api/browser/start-login ✓

// WebSocket connection (manual URL construction)
const wsUrl = `${wsProtocol}//${wsHost}/api/ws/browser/${token}`;
// Directly includes /api: /api/ws/browser/{token} ✓
```

---

## Testing Verification

After deployment, verify:

```bash
# 1. API endpoint (REST)
curl -X POST http://SERVER_IP:3001/api/browser/start-login \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"account_id": 1}'
# Expected: 200 OK with session_token

# 2. Swagger API documentation
curl http://SERVER_IP:3001/api/docs
# Expected: FastAPI Swagger UI loads

# 3. WebSocket endpoint connectivity
# Frontend automatically connects when login modal opens
# Check browser console for: "[RemoteBrowserLogin] WebSocket connected"

# 4. Session establishment
# Complete LinkedIn login in VNC
# Check for: event: "login_success" in WebSocket messages

# 5. Nginx health
docker logs boostlink_staging_nginx | grep -E "error|warn"
# Expected: no errors, no restart loops
```

---

## Docker Service Health

All services must be running:

```bash
docker ps | grep -E "nginx|frontend|backend|browser_gateway|worker|postgres|redis"
```

Expected running:
- boostlink_staging_nginx (port 3001→80)
- boostlink_staging_frontend (3000)
- boostlink_staging_backend (8000)
- boostlink_staging_browser_gateway (7000, 6080, 5900)
- boostlink_staging_worker (background job processing)
- boostlink_staging_postgres (5432)
- boostlink_staging_redis (6379)

---

## Key Insights

### Why Nginx Path Handling Matters
- `proxy_pass http://backend;` (no trailing slash, no path) → **appends** request path
- `proxy_pass http://backend/;` (trailing slash) → **appends** request path to /
- `proxy_pass http://backend/api/;` (explicit path with slash) → **replaces** location prefix with /api/

### Why Location Order Matters
Nginx checks locations in this order:
1. Exact match (=location)
2. Longest matching prefix
3. Regex patterns (^~ and ~)

For `/api/ws/browser/{token}`:
- Would NOT match `/api/browser/ws/` (different string)
- Would match `/api/` (prefix)

To ensure `/api/ws/browser/` matches first, it must:
- Be listed before `/api/` in config, OR
- Be more specific (longer path)

### Why Root Path Doesn't Affect Routing
`FastAPI(root_path="/api")` affects:
- OpenAPI docs display (/docs endpoint path)
- Documentation generation
- Does NOT affect actual request routing

Actual routing determined by:
- What nginx forwards to backend
- What the actual route prefix is (e.g., `APIRouter(prefix="/api/browser")`)

---

## Documentation Locations

- **Current Operations:** README.md
- **Development Standards:** Copilot-Instructions.md, .github/copilot-instructions.md
- **Historical Implementation Notes:** reference_docs/ (archived)

For new developers, start with:
1. README.md - Project overview
2. Copilot-Instructions.md - Coding standards and patterns
3. .github/copilot-instructions.md - Extended architectural details (Sections 1-12)

---

## Next Steps

1. **Deployment:**
   - Restart nginx container: `docker-compose restart nginx`
   - Monitor logs: `docker logs -f boostlink_staging_nginx`

2. **Testing:**
   - Test API endpoints with curl
   - Test WebSocket via browser console
   - Verify login flow end-to-end

3. **Monitoring:**
   - Check for 404 errors in nginx logs
   - Monitor WebSocket connection stability
   - Track session token generation

---

**Last Updated:** March 15, 2026
**Status:** ✅ Ready for deployment
