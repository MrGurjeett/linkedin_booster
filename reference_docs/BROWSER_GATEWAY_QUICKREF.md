# Browser Gateway VNC - Quick Reference Card

## Problem: noVNC Connect doesn't work

### Root Cause
```
docker-compose-staging.yml was using ./linkedin-backend/Dockerfile
instead of ./Dockerfile.browser_gateway
↓
VNC packages (xvfb, x11vnc, websockify, novnc) were never installed
↓
websockify process fails to start
↓
Port 6080 has no listener
↓
noVNC WebSocket connection fails
```

---

## Files Changed
✅ `docker-compose-staging.yml` — Added correct Dockerfile path  
✅ `Dockerfile.browser_gateway` — Enhanced with verification & packages  
✅ `start_browser_env.sh` — Complete rewrite with error handling  

---

## Deployment

### Quick Deploy
```bash
./BROWSER_GATEWAY_DEPLOY.sh
```

### Manual Deploy
```bash
# Build
docker compose build --no-cache browser_gateway

# Start
docker compose up -d browser_gateway

# Monitor
docker logs -f boostlink_staging_browser_gateway
```

---

## Verify Success

### Check Processes
```bash
docker exec boostlink_staging_browser_gateway ps aux | grep -E "Xvfb|x11vnc|websockify"
```

**Should show:**
- ✓ Xvfb :99 -screen 0 1280x800x24
- ✓ x11vnc -display :99 ...
- ✓ websockify --web=/usr/share/novnc/ 6080 127.0.0.1:5900

### Check Ports
```bash
docker exec boostlink_staging_browser_gateway netstat -tlnp | grep -E "5900|6080|7000"
```

**Should show:**
- ✓ 5900 — x11vnc (VNC server)
- ✓ 6080 — websockify (noVNC WebSocket)
- ✓ 7000 — uvicorn (FastAPI)

### Test Web Access
```bash
# Should return HTTP 200
curl -s http://localhost:6080/ | head -20
```

---

## Test Connection

1. Open browser: **http://localhost:6080/vnc.html**
2. Click **Connect**
3. Should see **Fluxbox desktop** with mouse cursor
4. Mouse should be **responsive**

---

## Troubleshooting

### Symptom: Connection timeout
**Check:** `docker logs boostlink_staging_browser_gateway`  
**Look for:** ERROR lines, failed process starts  
**Fix:** Rebuild image with `docker compose build --no-cache browser_gateway`

### Symptom: Port 6080 not responding
**Check:** `docker exec ... netstat -tlnp | grep 6080`  
**If empty:** websockify didn't start  
**Fix:** Check `/tmp/websockify.log` inside container

### Symptom: Build fails
**Check:** Is Dockerfile.browser_gateway at repo root?  
**Verify:** `ls -la Dockerfile.browser_gateway`  
**Check:** docker-compose build context uses correct dockerfile

### Symptom: Can't connect to x11vnc
**Check:** `docker exec ... ps aux | grep x11vnc`  
**If missing:** x11vnc failed to start  
**Cause:** Likely Xvfb isn't ready yet  
**Fix:** Verify Xvfb: `docker exec ... ps aux | grep Xvfb`

---

## Real-time Logs

```bash
# Main startup logs
docker logs -f boostlink_staging_browser_gateway

# Inside container — service-specific logs
docker exec -it boostlink_staging_browser_gateway tail -f /tmp/websockify.log
docker exec -it boostlink_staging_browser_gateway tail -f /tmp/x11vnc.log
docker exec -it boostlink_staging_browser_gateway tail -f /tmp/xvfb.log

# Watch multiple logs
docker exec -it boostlink_staging_browser_gateway sh -c \
    'tail -f /tmp/{websockify,x11vnc,xvfb}.log'
```

---

## Quick Diagnostics

```bash
#!/bin/bash
echo "=== Processes ===" && \
docker exec boostlink_staging_browser_gateway ps aux | grep -v grep | grep -E "Xvfb|x11vnc|websockify|uvicorn" && \
echo "" && \
echo "=== Ports ===" && \
docker exec boostlink_staging_browser_gateway netstat -tlnp | grep -E "5900|6080|7000" && \
echo "" && \
echo "=== Startup Log (last 50 lines) ===" && \
docker logs --tail 50 boostlink_staging_browser_gateway
```

---

## Container Restart (Full Reset)

```bash
# Stop and remove
docker compose down browser_gateway

# Rebuild
docker compose build --no-cache browser_gateway

# Start
docker compose up -d browser_gateway

# Monitor
docker logs -f boostlink_staging_browser_gateway
```

---

## File Locations

Inside container:
- `/app/start_browser_env.sh` — Startup script
- `/tmp/xvfb.log` — Xvfb log
- `/tmp/fluxbox.log` — Fluxbox log
- `/tmp/x11vnc.log` — x11vnc log
- `/tmp/websockify.log` — websockify log
- `/usr/share/novnc/` — noVNC web files

In repo:
- `docker-compose-staging.yml` — Compose config
- `Dockerfile.browser_gateway` — Container build
- `start_browser_env.sh` — Startup script (copied into container)

---

## Key Changes Summary

| Component | Change |
|-----------|--------|
| docker-compose | Use `Dockerfile.browser_gateway` instead of `./linkedin-backend/Dockerfile` |
| Dockerfile | Added xset, xterm; Added noVNC verification; Fixed health check |
| start_browser_env.sh | Complete rewrite with error handling, verification functions, detailed diagnostics |

---

## Expected Behavior

✅ Container starts with no errors  
✅ All 5 processes running (Xvfb, Fluxbox, x11vnc, websockify, uvicorn)  
✅ Ports 5900, 6080, 7000 listening  
✅ `http://localhost:6080/vnc.html` loads in browser  
✅ Click "Connect" → Desktop appears instantly  
✅ Mouse cursor responsive  

---

## Architecture

```
Browser (http://localhost:6080/vnc.html)
    ↓ WebSocket
websockify (Port 6080)
    ↓ VNC Protocol (RFB)
x11vnc (Port 5900)
    ↓ X11 Display
Xvfb (Display :99)
    + Fluxbox (Window Manager)
    + Chromium (Browser Automation)
```

---

## Common Commands

```bash
# View all status
docker compose ps
docker compose logs browser_gateway

# Rebuild and restart
docker compose build --no-cache browser_gateway && \
docker compose restart browser_gateway

# View real-time status
docker stats boostlink_staging_browser_gateway

# Access container shell
docker exec -it boostlink_staging_browser_gateway bash

# Kill specific process inside container
docker exec boostlink_staging_browser_gateway kill -9 <PID>

# Check single port
lsof -i :6080

# Test websockify from host
curl -v ws://localhost:6080/
```

---

## Support Resources

- **Full Analysis:** BROWSER_GATEWAY_FIX.md
- **Troubleshooting:** BROWSER_GATEWAY_TROUBLESHOOTING.md  
- **Deployment Info:** BROWSER_GATEWAY_SUMMARY.md
- **Auto Deploy Script:** BROWSER_GATEWAY_DEPLOY.sh

---

**Last Updated:** March 15, 2026  
**Status:** ✅ Ready for deployment
