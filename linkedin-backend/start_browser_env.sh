#!/bin/bash
################################################################################
# Browser Gateway Startup Script
# Initializes virtual display and VNC server for remote browser login
#
# Architecture:
#   Xvfb (X virtual framebuffer) :99 -> Display server
#   Fluxbox -> Window manager
#   x11vnc -> VNC server (X11 streaming)
#   websockify -> WebSocket bridge (noVNC client connector)
#   uvicorn -> FastAPI browser gateway (foreground, PID 1)
################################################################################

# Exit on any error EXCEPT for backgrounded processes
set -E
trap 'log "ERROR: Command failed at line $LINENO"; cleanup' EXIT

################################################################################
# Logging & Utilities
################################################################################

log() {
    local timestamp=$(date +'%Y-%m-%d %H:%M:%S')
    echo "[${timestamp}] [BROWSER_GW] $*" >&2
}

log_success() {
    log "✓ $*"
}

log_error() {
    log "✗ ERROR: $*"
}

# Store PIDs for cleanup
PIDS=()

# Cleanup function
cleanup() {
    log "Cleaning up processes..."
    for PID in "${PIDS[@]}"; do
        if kill -0 "$PID" 2>/dev/null; then
            log "Terminating PID $PID..."
            kill -TERM "$PID" 2>/dev/null || true
            sleep 1
            kill -9 "$PID" 2>/dev/null || true
        fi
    done
}

################################################################################
# Verification Functions
################################################################################

verify_binary() {
    local binary=$1
    if ! command -v "$binary" &> /dev/null; then
        log_error "Required binary not found: $binary"
        exit 1
    fi
    log_success "Binary found: $binary"
}

verify_display() {
    if ! xset -display :99 q > /dev/null 2>&1; then
        log_error "Display :99 is not accessible"
        return 1
    fi
    log_success "Display :99 is accessible"
    return 0
}

verify_novnc() {
    if [ ! -d "/usr/share/novnc" ]; then
        log_error "noVNC files not found at /usr/share/novnc"
        log "Checking alternative paths..."
        find / -name "novnc" -type d 2>/dev/null | head -5
        return 1
    fi
    
    if [ ! -f "/usr/share/novnc/vnc.html" ]; then
        log_error "noVNC vnc.html not found at /usr/share/novnc/vnc.html"
        ls -la /usr/share/novnc/ 2>/dev/null || true
        return 1
    fi
    
    log_success "noVNC files verified at /usr/share/novnc"
    return 0
}

check_port() {
    local port=$1
    local name=$2
    
    if lsof -Pi :$port -sTCP:LISTEN -t >/dev/null 2>&1; then
        log_error "Port $port ($name) is already in use"
        lsof -i :$port
        return 1
    fi
    log_success "Port $port ($name) is available"
    return 0
}

################################################################################
# Main Startup
################################################################################

log "=========================================="
log "Browser Gateway Startup Sequence"
log "=========================================="

# Set display variable
export DISPLAY=:99

# Verify required binaries exist
log ""
log "Verifying required binaries..."
verify_binary "Xvfb" || exit 1
verify_binary "fluxbox" || exit 1
verify_binary "x11vnc" || exit 1
verify_binary "websockify" || exit 1
verify_binary "xset" || exit 1

# Verify noVNC files exist
log ""
log "Verifying noVNC installation..."
verify_novnc || exit 1

# Check ports
log ""
log "Checking port availability..."
check_port 5900 "VNC" || exit 1
check_port 6080 "noVNC WebSocket" || exit 1
check_port 7000 "FastAPI" || exit 1

################################################################################
# Start Xvfb (Virtual Display Server)
################################################################################

log ""
log "Starting Xvfb (virtual display)..."

Xvfb :99 \
    -screen 0 1280x800x24 \
    -ac \
    -nolisten tcp \
    -nolisten unix \
    > /tmp/xvfb.log 2>&1 &

XVFB_PID=$!
PIDS+=($XVFB_PID)
log_success "Xvfb started (PID: $XVFB_PID)"

sleep 3

# Verify display is ready
if ! verify_display; then
    log_error "Xvfb startup failed or display not ready"
    sleep 2
    log "Xvfb log:"
    cat /tmp/xvfb.log || echo "(no log)"
    exit 1
fi

################################################################################
# Start Fluxbox (Window Manager)
################################################################################

log ""
log "Starting Fluxbox (window manager)..."

fluxbox -display :99 \
    > /tmp/fluxbox.log 2>&1 &

FLUXBOX_PID=$!
PIDS+=($FLUXBOX_PID)
log_success "Fluxbox started (PID: $FLUXBOX_PID)"

sleep 2

################################################################################
# Start x11vnc (VNC Server)
################################################################################

log ""
log "Starting x11vnc (VNC server)..."

x11vnc \
    -display :99 \
    -nopw \
    -forever \
    -shared \
    -rfbport 5900 \
    -xkb \
    -nobell \
    -dontdisconnect \
    -noxdamage \
    -logfile /tmp/x11vnc.log \
    -noxfixes \
    -nowf \
    > /tmp/x11vnc_startup.log 2>&1 &

VNC_PID=$!
PIDS+=($VNC_PID)
log_success "x11vnc started (PID: $VNC_PID)"

sleep 2

# Verify x11vnc is running
if ! kill -0 $VNC_PID 2>/dev/null; then
    log_error "x11vnc failed to start"
    log "x11vnc startup log:"
    cat /tmp/x11vnc_startup.log || echo "(no log)"
    exit 1
fi

################################################################################
# Start websockify (WebSocket Bridge)
################################################################################

log ""
log "Starting websockify (noVNC)..."

# websockify bridges WebSocket (6080) to VNC (5900) for noVNC web client
websockify \
    --web=/usr/share/novnc/ \
    6080 \
    localhost:5900 \
    >> /tmp/websockify.log 2>&1 &

WEBSOCKIFY_PID=$!
PIDS+=($WEBSOCKIFY_PID)
log_success "websockify started (PID: $WEBSOCKIFY_PID)"

sleep 3

# Verify websockify is running using pgrep
if ! pgrep -f "websockify.*6080" > /dev/null 2>&1; then
    log_error "websockify failed to start"
    log "websockify startup log:"
    tail -30 /tmp/websockify.log || echo "(no logs)"
    exit 1
fi

log_success "websockify is running and listening on port 6080"

################################################################################
# Start Background Process Supervisor for websockify
# 
# This prevents websockify from becoming a zombie process when the main shell
# is replaced with exec uvicorn. The supervisor monitors websockify and restarts
# it if the process dies unexpectedly.
################################################################################

_supervise_websockify() {
    while true; do
        if ! pgrep -f "websockify.*6080" > /dev/null 2>&1; then
            log "websockify process died unexpectedly, restarting..."
            websockify \
                --web=/usr/share/novnc/ \
                6080 \
                localhost:5900 \
                >> /tmp/websockify.log 2>&1 &
            sleep 2
        fi
        sleep 5
    done
}

# Start supervisor in background
_supervise_websockify >> /tmp/websockify_supervisor.log 2>&1 &
SUPERVISOR_PID=$!
PIDS+=($SUPERVISOR_PID)
log_success "websockify process supervisor started (PID: $SUPERVISOR_PID)"

################################################################################
# Display Status
################################################################################

log ""
log "=========================================="
log "VNC Environment Ready"
log "=========================================="
log ""
log "Virtual Display: $DISPLAY (1280x800)"
log "Xvfb PID: $XVFB_PID"
log "Fluxbox PID: $FLUXBOX_PID"
log "x11vnc PID: $VNC_PID (listening on :5900)"
log "websockify PID: $WEBSOCKIFY_PID (WebSocket bridge on :6080)"
log "websockify Supervisor PID: $SUPERVISOR_PID (monitor and restart)"
log ""
log "Access Methods:"
log "  - noVNC Web Client: http://<server>:6080/vnc.html"
log "  - Direct VNC: localhost:5900"
log ""
log "Real-time Logs:"
log "  - Xvfb: tail -f /tmp/xvfb.log"
log "  - Fluxbox: tail -f /tmp/fluxbox.log"
log "  - x11vnc: tail -f /tmp/x11vnc.log"
log "  - websockify: tail -f /tmp/websockify.log"
log "  - websockify Supervisor: tail -f /tmp/websockify_supervisor.log"
log ""
log "=========================================="
log "Starting FastAPI Browser Gateway (PID 1)"
log "=========================================="
log ""

# Start the FastAPI application in foreground (PID 1)
# This allows Docker to properly handle SIGTERM for graceful shutdown
cd /app || exit 1

exec python -m uvicorn app.services.browser_gateway:app \
    --host 0.0.0.0 \
    --port 7000 \
    --log-level info
