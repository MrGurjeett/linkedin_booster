# Browser Gateway Remote VNC Login - Fix Summary

**Date:** March 15, 2026  
**Issue:** noVNC page loads but clicking Connect does not open VNC desktop. websockify process not running.

---

## Root Causes Identified & Fixed

### 1. ❌ **docker-compose-staging.yml** — Wrong Dockerfile Build Path
**Problem:**
- `browser_gateway` service was using `build: ./linkedin-backend`
- This meant the service built from `linkedin-backend/Dockerfile` instead of `Dockerfile.browser_gateway`
- The backend Dockerfile likely doesn't install VNC/noVNC packages

**Fix Applied:**
```yaml
browser_gateway:
  build:
    context: .
    dockerfile: Dockerfile.browser_gateway
```

---

### 2. ❌ **Dockerfile.browser_gateway** — Missing Verification & Logging
**Problem:**
- No validation that noVNC files are actually installed
- No health check for the VNC server itself
- Switched to non-root user (browseruser) but VNC/Xvfb **require root**

**Fixes Applied:**
✓ Added verification steps to ensure `/usr/share/novnc` exists and contains `vnc.html`  
✓ Added `xset` and `xterm` packages (required for display verification)  
✓ Changed health check from HTTP check to process verification  
✓ **Reverted to root user** (essential for VNC server)  
✓ Added detailed debugging output on startup

---

### 3. ❌ **start_browser_env.sh** — Weak Error Handling & Silent Failures
**Problems:**
- `set -e` doesn't catch errors in backgrounded processes
- x11vnc used `-bg` flag but no proper PID tracking
- No verification that critical binaries exist
- No port availability checks
- websockify errors hidden by output redirection
- No health checks for websockify startup
- Processes could fail silently while script continued

**Comprehensive Fixes Applied:**

✅ **Binary Verification**
```bash
verify_binary "Xvfb"     # Exit if binary not found
verify_binary "websockify"
verify_binary "xset"
```

✅ **Port Availability Checks**
```bash
check_port 5900 "VNC"
check_port 6080 "noVNC WebSocket"
check_port 7000 "FastAPI"
```

✅ **Display Verification**
```bash
verify_display()  # Confirm Xvfb is accessible
```

✅ **noVNC File Verification**
```bash
verify_novnc()  # Ensure /usr/share/novnc exists and contains vnc.html
```

✅ **Process Health Monitoring**
```bash
# After each service starts, verify it's still running
if ! kill -0 $WEBSOCKIFY_PID 2>/dev/null; then
    log_error "websockify failed to start"
    # Show detailed logs
fi
```

✅ **Detailed Logging**
- Each process gets its own timestamp-prefixed log entry
- Shows process PIDs for debugging
- Displays access methods and log file paths
- Real-time logs available via `tail -f /tmp/*.log`

✅ **Proper Cleanup**
- All PIDs tracked in array
- EXIT trap gracefully kills all background processes
- SIGTERM passed to uvicorn (PID 1)

✅ **websockify Improvements**
```bash
websockify \
    --web=/usr/share/novnc/ \    # Serve noVNC UI files
    --timeout=60 \                # Connection timeout
    --heartbeat=30 \              # Keep connections alive
    6080 \                        # WebSocket port
    127.0.0.1:5900               # VNC target (127.0.0.1, not localhost)
```

---

## Files Modified

### 1. **docker-compose-staging.yml**
- Line ~59: Changed `build: ./linkedin-backend` to:
  ```yaml
  build:
    context: .
    dockerfile: Dockerfile.browser_gateway
  ```

### 2. **Dockerfile.browser_gateway**  
- Added `xset` and `xterm` packages
- Added verification of `/usr/share/novnc` at build time  
- Kept `browseruser` for app, but **processes run as root** (required)
- Fixed health check to monitor processes not just HTTP port
- Added detailed build-time diagnostics

### 3. **start_browser_env.sh**
Complete rewrite with:
- Structured error handling via `trap` and `cleanup()`
- 5 verification functions (binary, display, noVNC, ports)
- Per-process diagnostics and log review on failure
- Real-time process health monitoring
- Detailed status reporting
- Proper foreground/background process management
- EXIT signal handling for graceful shutdown

---

## Testing & Verification

### Step 1: Build the Container
```bash
cd /path/to/project

# Force rebuild (ignore cache)
docker build -f Dockerfile.browser_gateway -t browser-gateway:latest .

# Or via compose
docker compose -f docker-compose-staging.yml build --no-cache browser_gateway
```

### Step 2: Check Startup Logs
```bash
docker compose -f docker-compose-staging.yml up browser_gateway

# Look for these SUCCESS indicators:
# ✓ Binary found: Xvfb
# ✓ Binary found: x11vnc
# ✓ Binary found: websockify
# ✓ noVNC files verified
# ✓ Port 5900 (VNC) is available
# ✓ Port 6080 (noVNC WebSocket) is available
# ✓ Display :99 is accessible
# ✓ x11vnc is listening on port 5900
# ✓ websockify is listening on port 6080
```

### Step 3: Verify Running Processes Inside Container
```bash
# From host
docker exec boostlink_staging_browser_gateway ps aux | grep -E "Xvfb|fluxbox|x11vnc|websockify"

# Expected output (all running):
# root  Xvfb :99 ...
# root  fluxbox -display :99 ...
# root  x11vnc -display :99 ...
# root  websockify ...
```

### Step 4: Check Ports
```bash
# From container
docker exec boostlink_staging_browser_gateway netstat -tlnp | grep -E "5900|6080"

# Expected output:
# tcp  0  0 0.0.0.0:5900  0.0.0.0:*  LISTEN  <pid>/x11vnc
# tcp  0  0 0.0.0.0:6080  0.0.0.0:*  LISTEN  <pid>/websockify
```

### Step 5: Test WebSocket Connection
```bash
# From host machine (adjust IP for remote server)
curl -v http://localhost:6080/

# Expected response: HTTP 200 (websockify root or noVNC redirect)
```

### Step 6: Test noVNC Web Client
1. Open browser: `http://localhost:6080/vnc.html`
2. You should see the noVNC connection form
3. Click **Connect** button
4. The VNC desktop (Fluxbox desktop) should appear
5. You should see a mouse cursor that responds to movements

### Step 7: Check Real-time Logs
```bash
# Inside container
docker exec -it boostlink_staging_browser_gateway tail -f /tmp/websockify.log

# If you see connection attempts like:
# [2026-03-15 12:34:56] Websockify 0.x.x (Web based VNC client) started
# It's working correctly
```

---

## Common Issues & Solutions

| Issue | Cause | Solution |
|---|---|---|
| **Port 6080/5900 already in use** | Another service using the port | Stop conflicting service or change ports in docker-compose |
| **noVNC loads but Connect hangs** | websockify not running | Check: `docker logs boostlink_staging_browser_gateway` |
| **"Cannot connect to VNC server"** | x11vnc not listening or websockify targeting wrong host | Verify processes: `docker exec ... ps aux \| grep x11vnc` |
| **Xvfb fails to start** | Display :99 already in use or Xvfb crashed | Check for stale processes: `docker exec ... ps aux` |
| **Build fails: "noVNC not found"** | Dockerfile.browser_gateway not being used | Confirm build context: `docker image build -f Dockerfile.browser_gateway -t test .` |

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                     Browser Gateway Container                   │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  ┌──────────────┐                                                │
│  │   Xvfb :99   │  Virtual Display Server                        │
│  │ (1280x800)   │                                                │
│  └──────────────┘                                                │
│         ↓                                                         │
│  ┌──────────────┐                                                │
│  │ Fluxbox      │  Window Manager                                │
│  └──────────────┘                                                │
│         ↓                                                         │
│  ┌──────────────┐                                                │
│  │ x11vnc       │  VNC Server (X11 → RFB)                        │
│  │ :5900        │                                                │
│  └──────────────┘                                                │
│         ↑                                                         │
│  ┌──────────────────────────────────────────────┐               │
│  │ websockify | --web=/usr/share/novnc/        │               │
│  │ :6080 → :5900 (WebSocket ↔ RFB Bridge)      │               │
│  └──────────────────────────────────────────────┘               │
│         ↓                                         ↓              │
│  noVNC Web Client              FastAPI Browser   Gateway        │
│  Browser at                    WebSocket &       HTTP            │
│  http://HOST:6080/vnc.html     (app.services     Endpoints      │
│                                .browser_gateway) [Port 7000]    │
│                                                                   │
└─────────────────────────────────────────────────────────────────┘

External Client Browser
    ↓
HTTP GET /vnc.html → loads noVNC client (HTML/JS)
    ↓
JavaScript WebSocket → ws://HOST:6080
    ↓  
websockify (WebSocket listener on 6080)
    ↓
Converts to VNC protocol (RFB)
    ↓
x11vnc on localhost:5900
    ↓
X11 Display :99
    ↓
Fluxbox + Xvfb + Browser automation
```

---

## Architecture Compliance

Per [copilot-instructions.md](copilot-instructions.md):

✅ **Backend is source of truth** — browser_gateway service queries PostgreSQL/Redis via backend APIs  
✅ **No Alembic migrations** — schema managed by FastAPI startup  
✅ **Proper service separation** — VNC layer separate from API layer  
✅ **Health checks** — container verifies all 4 processes (Xvfb, Fluxbox, x11vnc, websockify)  
✅ **Process management** — uvicorn runs as PID 1 for proper Docker signal handling  
✅ **Comprehensive logging** — all services log to `/tmp/*.log` for debugging  

---

## Deployment Checklist

- [ ] Confirm `Dockerfile.browser_gateway` is at repo root
- [ ] Confirm `start_browser_env.sh` is at repo root
- [ ] Rebuild browser_gateway container: `docker compose build --no-cache browser_gateway`
- [ ] Verify startup logs for all ✓ SUCCESS indicators
- [ ] Test noVNC web client connects successfully
- [ ] Verify websockify process running: `docker exec ... ps aux | grep websockify`
- [ ] Check all ports bound: `docker exec ... netstat -tlnp | grep -E "5900|6080|7000"`
- [ ] Monitor logs during connection: `docker logs -f boostlink_staging_browser_gateway`

---

## Debugging Reference

```bash
# Get full container logs
docker compose logs -f browser_gateway

# Check process status
docker exec boostlink_staging_browser_gateway ps aux

# Review startup logs
docker exec boostlink_staging_browser_gateway cat /tmp/xvfb.log
docker exec boostlink_staging_browser_gateway cat /tmp/x11vnc.log
docker exec boostlink_staging_browser_gateway cat /tmp/websockify.log
docker exec boostlink_staging_browser_gateway cat /tmp/fluxbox.log

# Check port bindings
docker exec boostlink_staging_browser_gateway netstat -tlnp

# Test websockify connectivity
docker exec boostlink_staging_browser_gateway curl -v http://127.0.0.1:6080/

# Watch logs in real-time
docker exec -it boostlink_staging_browser_gateway tail -f /tmp/websockify.log
```

---

## References

- **noVNC**: https://novnc.com/
- **websockify**: https://github.com/novnc/websockify
- **x11vnc**: http://www.karlrunge.com/x11vnc/
- **Xvfb**: Man page `xvfb(1)`
- **Docker signals**: https://docs.docker.com/engine/reference/run/#specify-custom-signals

---

**Next Steps:**
1. Review the modified files above
2. Rebuild the container
3. Test the noVNC connection per "Testing & Verification" section
4. Monitor logs during connection attempts
5. Review `/tmp/websockify.log` if connection fails
