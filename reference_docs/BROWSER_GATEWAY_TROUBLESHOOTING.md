# Browser Gateway VNC - Troubleshooting Guide

## Issue: Click "Connect" in noVNC but nothing happens

### Symptom
- noVNC page loads at `http://localhost:6080/vnc.html`
- Connection form appears
- Click "Connect" button
- No desktop appears, connection times out

### Root Causes & Solutions

#### 1. websockify Not Running
**Check:**
```bash
docker exec boostlink_staging_browser_gateway ps aux | grep websockify
```

**Expected Output:**
```
root    <PID>  ... websockify --web=/usr/share/novnc/ ...
```

**If NOT found:**
```bash
# Check logs
docker logs boostlink_staging_browser_gateway | grep websockify

# Common errors:
# - "ERROR: noVNC not found at /usr/share/novnc"
# - "Address already in use"
# - "Module not found: novnc"
```

**Solution:**
1. Rebuild container: `docker compose build --no-cache browser_gateway`
2. Check Dockerfile has `novnc` package: `apt-get install ... novnc ...`
3. Verify noVNC files in image: `docker run --rm python:3.11-slim bash -c 'apt update && apt install -y novnc && ls -la /usr/share/novnc'`

---

#### 2. x11vnc Not Running or Not Listening
**Check:**
```bash
docker exec boostlink_staging_browser_gateway ps aux | grep x11vnc
docker exec boostlink_staging_browser_gateway netstat -tlnp | grep 5900
```

**If x11vnc not running:**
```bash
# Check startup logs
docker logs boostlink_staging_browser_gateway | grep -A5 "x11vnc"

# Review x11vnc error log
docker exec boostlink_staging_browser_gateway cat /tmp/x11vnc.log
```

**Common Issues:**
- Xvfb not started yet (x11vnc can't connect to :99)
- Display permission denied
- Port 5900 already in use

**Solution:**
1. Verify Xvfb is running: `docker exec ... ps aux | grep Xvfb`
2. Check port conflict: `docker exec ... netstat -tlnp | grep 5900`
3. Review startup delays in start_browser_env.sh (increased from 1s to 3s)

---

#### 3. Xvfb Not Started
**Check:**
```bash
docker exec boostlink_staging_browser_gateway ps aux | grep Xvfb
```

**If NOT running:**
```bash
# Check logs
docker logs boostlink_staging_browser_gateway
docker exec boostlink_staging_browser_gateway cat /tmp/xvfb.log
```

**Common Errors:**
```
"X: couldn't unlink /tmp/.X11-unix/X99"
"Fatal server error: (EE) Cannot allocate colormap"
```

**Solutions:**
1. Container needs to run as root (check Dockerfile USER setting)
2. Clear display lock: `docker exec ... rm -f /tmp/.X99-lock`
3. Use different display number if :99 in use

---

#### 4. Port Conflicts
**Find what's using the port:**
```bash
# Inside container
docker exec boostlink_staging_browser_gateway lsof -i :6080
docker exec boostlink_staging_browser_gateway lsof -i :5900
docker exec boostlink_staging_browser_gateway lsof -i :7000
```

**Solution:**
- Change port in docker-compose.yml
- Stop conflicting service
- Restart container

---

#### 5. Docker Compose Using Wrong Dockerfile
**Symptom:** Container starts but noVNC/websockify packages not installed

**Verify:**
```bash
# Check what image was built
docker image inspect boostlink_staging_browser_gateway | grep -A5 "Labels"

# Check if using correct Dockerfile
docker compose -f docker-compose-staging.yml config | grep -A5 "browser_gateway"
```

**Solution:**
```yaml
# CORRECT in docker-compose-staging.yml
browser_gateway:
  build:
    context: .
    dockerfile: Dockerfile.browser_gateway
```

---

#### 6. noVNC Files Missing
**Check inside container:**
```bash
docker exec boostlink_staging_browser_gateway ls -la /usr/share/novnc/
docker exec boostlink_staging_browser_gateway test -f /usr/share/novnc/vnc.html && echo "vnc.html exists" || echo "MISSING"
```

**Expected files:**
```
/usr/share/novnc/
├── app.js
├── core.js
├── vnc.html
├── index.html
├── images/
├── vendor/
└── ... other files
```

**Solution:**
```bash
# Verify apt package installed
docker exec boostlink_staging_browser_gateway apt list --installed | grep novnc

# Reinstall
docker exec boostlink_staging_browser_gateway apt update && apt install -y novnc

# Rebuild image
docker compose build --no-cache browser_gateway
```

---

## Diagnostic Workflow

### Step 1: Full Container Diagnostic
```bash
#!/bin/bash
echo "=== Container Status ==="
docker compose ps browser_gateway

echo ""
echo "=== Process List ==="
docker exec boostlink_staging_browser_gateway ps aux

echo ""
echo "=== Port Bindings ==="
docker exec boostlink_staging_browser_gateway netstat -tlnp

echo ""
echo "=== Startup Logs ==="
docker logs --tail 100 boostlink_staging_browser_gateway

echo ""
echo "=== Service-Specific Logs ==="
echo "--- Xvfb ---"
docker exec boostlink_staging_browser_gateway tail -20 /tmp/xvfb.log

echo ""
echo "--- Fluxbox ---"
docker exec boostlink_staging_browser_gateway tail -20 /tmp/fluxbox.log

echo ""
echo "--- x11vnc ---"
docker exec boostlink_staging_browser_gateway tail -20 /tmp/x11vnc.log

echo ""
echo "--- websockify ---"
docker exec boostlink_staging_browser_gateway tail -20 /tmp/websockify.log
```

### Step 2: Check Each Service
```bash
# Xvfb
echo "Xvfb check:"
docker exec boostlink_staging_browser_gateway ps aux | grep Xvfb && echo "✓ Running" || echo "✗ NOT running"
docker exec boostlink_staging_browser_gateway cat /tmp/xvfb.log | grep -i error || echo "✓ No errors"

# Fluxbox
echo ""
echo "Fluxbox check:"
docker exec boostlink_staging_browser_gateway ps aux | grep fluxbox | grep -v grep && echo "✓ Running" || echo "✗ NOT running"

# x11vnc
echo ""
echo "x11vnc check:"
docker exec boostlink_staging_browser_gateway ps aux | grep x11vnc | grep -v grep && echo "✓ Running" || echo "✗ NOT running"
docker exec boostlink_staging_browser_gateway netstat -tlnp | grep 5900 && echo "✓ Listening on :5900" || echo "✗ NOT listening"

# websockify
echo ""
echo "websockify check:"
docker exec boostlink_staging_browser_gateway ps aux | grep websockify | grep -v grep && echo "✓ Running" || echo "✗ NOT running"
docker exec boostlink_staging_browser_gateway netstat -tlnp | grep 6080 && echo "✓ Listening on :6080" || echo "✗ NOT listening"

# uvicorn
echo ""
echo "uvicorn check:"
docker exec boostlink_staging_browser_gateway ps aux | grep uvicorn | grep -v grep && echo "✓ Running" || echo "✗ NOT running"
docker exec boostlink_staging_browser_gateway netstat -tlnp | grep 7000 && echo "✓ Listening on :7000" || echo "✗ NOT listening"
```

### Step 3: Connectivity Test
```bash
# Test noVNC redirect
echo "Testing http://localhost:6080/"
curl -v http://localhost:6080/ 2>&1 | head -20

# Test if websockify is responding
echo ""
echo "Testing websockify WebSocket..."
curl -v -H "Upgrade: websocket" -H "Connection: Upgrade" http://localhost:6080/websockify 2>&1 | head -20

# Test VNC port from container
echo ""
echo "Testing VNC connectivity from container..."
docker exec boostlink_staging_browser_gateway nc -zv 127.0.0.1 5900 || true
```

---

## Recovery Procedures

### Full Reset
```bash
# Stop and remove container
docker compose -f docker-compose-staging.yml down browser_gateway

# Remove stale volumes/data
rm -f /tmp/.X99-lock

# Clean Docker cache
docker system prune -f

# Rebuild
docker compose -f docker-compose-staging.yml build --no-cache browser_gateway

# Start
docker compose -f docker-compose-staging.yml up -d browser_gateway

# Monitor
docker logs -f boostlink_staging_browser_gateway
```

### Clear Display Lock
```bash
docker exec -u root boostlink_staging_browser_gateway \
    rm -f /tmp/.X99-lock /tmp/.X11-unix/X99
```

### Restart Just One Service
```bash
# Kill a stuck process
docker exec boostlink_staging_browser_gateway kill -9 <PID>

# Or full container restart
docker compose -f docker-compose-staging.yml restart browser_gateway
```

### Manual Test of websockify
```bash
# Start websockify manually inside container
docker exec -it boostlink_staging_browser_gateway bash

# Inside container:
websockify --web=/usr/share/novnc/ 6080 127.0.0.1:5900

# You should see:
# WebSocket server settings:
#   Listen on 0.0.0.0:6080
# ...
# 2026-03-15 12:00:00,000 - INFO - Listening on all interfaces, port 6080
```

---

## Common Error Messages & Fixes

| Error | Cause | Fix |
|-------|-------|-----|
| `Cannot bind to port 6080` | Port already in use | Stop conflicting process, change port, or restart Docker |
| `noVNC not found at /usr/share/novnc` | apt package not installed or wrong path | Rebuild image with `novnc` in apt-get install |
| `X: unable to connect to display` | Xvfb not running or display permission denied | Check Xvfb, ensure container is running as root |
| `websockify: command not found` | Package not installed | Rebuild with `websockify` in apt-get install |
| `Connection timeout in noVNC` | x11vnc or websockify not running | Verify with ps/netstat, check logs |
| `WebSocket connection closed` | websockify crashed or VNC disconnected | Monitor /tmp/websockify.log, restart services |
| `Application file browser_gateway.py not found` | Wrong import path in uvicorn | Check: `python -m uvicorn app.services.browser_gateway:app` |

---

## Performance & Optimization

### Monitor Container Resources
```bash
docker stats boostlink_staging_browser_gateway
```

### Allow Higher Display Resolution
In `start_browser_env.sh`:
```bash
# Change from
Xvfb :99 -screen 0 1280x800x24 ...

# To (for 1920x1080)
Xvfb :99 -screen 0 1920x1080x24 ...
```

### Adjust websockify Timeouts
In `start_browser_env.sh`:
```bash
websockify \
    --web=/usr/share/novnc/ \
    --timeout=120 \        # Connection idle timeout (sec)
    --heartbeat=30 \        # Keep-alive interval (sec)
    6080 \
    127.0.0.1:5900
```

### Monitor All Logs in Real-Time
```bash
docker exec -it boostlink_staging_browser_gateway sh -c \
    'tail -f /tmp/xvfb.log /tmp/x11vnc.log /tmp/websockify.log /tmp/fluxbox.log'
```

---

## Testing Checklist

- [ ] Container builds without errors
- [ ] `docker logs` shows all ✓ SUCCESS messages
- [ ] `ps aux` shows all 5 processes (Xvfb, Fluxbox, x11vnc, websockify, uvicorn)
- [ ] `netstat` shows ports 5900, 6080, 7000 listening
- [ ] `curl http://localhost:6080/ ` returns HTTP 200
- [ ] noVNC page loads at `http://localhost:6080/vnc.html`
- [ ] Click "Connect" establishes websocket (check Network tab in browser DevTools)
- [ ] Desktop appears with mouse cursor
- [ ] Mouse movements are responsive
- [ ] Can interact with Fluxbox desktop
- [ ] `/tmp/websockify.log` shows connection entries

---

## Support

For additional help:
1. Review the full fix summary in BROWSER_GATEWAY_FIX.md
2. Check the architecture diagram in the fix summary
3. Review the modified files: docker-compose-staging.yml, Dockerfile.browser_gateway, start_browser_env.sh
4. Enable verbose logging in websockify: `websockify --verbose 6080 127.0.0.1:5900`
5. Enable x11vnc verbose logging: `x11vnc -verbose -logfile /tmp/x11vnc.log ...`
