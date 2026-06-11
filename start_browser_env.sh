#!/bin/bash
################################################################################
# Browser Gateway Startup Script
################################################################################

set -Eeuo pipefail

################################################################################
# Logging
################################################################################

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] [BROWSER_GW] $*" >&2
}

log_success() {
    log "✓ $*"
}

log_error() {
    log "✗ ERROR: $*"
}

################################################################################
# Cleanup handler
################################################################################

PIDS=()

cleanup() {
    log "Cleaning up processes..."

    for pid in "${PIDS[@]}"; do
        if kill -0 "$pid" 2>/dev/null; then
            log "Stopping PID $pid"
            kill -TERM "$pid" 2>/dev/null || true
        fi
    done

    sleep 2

    for pid in "${PIDS[@]}"; do
        kill -9 "$pid" 2>/dev/null || true
    done
}

trap cleanup EXIT SIGTERM SIGINT

################################################################################
# Environment
################################################################################

export DISPLAY=:99

log_success "Environment: DISPLAY=$DISPLAY"

################################################################################
# Verify binaries
################################################################################

verify_binary() {
    local bin="$1"

    if ! command -v "$bin" >/dev/null 2>&1; then
        log_error "Missing binary: $bin"
        exit 1
    fi

    log_success "Binary found: $bin"
}

log "Checking required binaries..."

verify_binary Xvfb
verify_binary fluxbox
verify_binary x11vnc
verify_binary websockify
verify_binary xset

################################################################################
# Verify noVNC
################################################################################

if [ ! -f "/usr/share/novnc/vnc.html" ]; then
    log_error "noVNC not found in /usr/share/novnc"
    exit 1
fi

log_success "noVNC verified"

################################################################################
# Start Xvfb
################################################################################

log "Starting Xvfb..."

Xvfb :99 \
  -screen 0 1280x800x24 \
  -ac \
  -nolisten tcp \
  > /tmp/xvfb.log 2>&1 &

XVFB_PID=$!
PIDS+=($XVFB_PID)

sleep 3

if ! xset -display :99 q >/dev/null 2>&1; then
    log_error "Xvfb display failed"
    cat /tmp/xvfb.log
    exit 1
fi

log_success "Xvfb started (PID $XVFB_PID)"

################################################################################
# Start Fluxbox
################################################################################

log "Starting Fluxbox..."

fluxbox -display :99 \
  > /tmp/fluxbox.log 2>&1 &

FLUXBOX_PID=$!
PIDS+=($FLUXBOX_PID)

sleep 2
log_success "Fluxbox started (PID $FLUXBOX_PID)"

################################################################################
# Start x11vnc
################################################################################

log "Starting x11vnc..."

x11vnc \
  -display :99 \
  -nopw \
  -forever \
  -shared \
  -rfbport 5900 \
  -noxdamage \
  -noxfixes \
  -logfile /tmp/x11vnc.log \
  > /tmp/x11vnc_start.log 2>&1 &

VNC_PID=$!
PIDS+=($VNC_PID)

sleep 2
log_success "x11vnc started (PID $VNC_PID)"

################################################################################
# Start websockify
################################################################################

log "Starting websockify..."

websockify \
  --web=/usr/share/novnc \
  6080 \
  127.0.0.1:5900 \
  > /tmp/websockify.log 2>&1 &

WEBSOCKIFY_PID=$!
PIDS+=($WEBSOCKIFY_PID)

sleep 2
log_success "websockify started (PID $WEBSOCKIFY_PID)"

################################################################################
# Status
################################################################################

log ""
log "====================================="
log "VNC ENVIRONMENT READY"
log "====================================="
log "Display: $DISPLAY"
log "Xvfb PID: $XVFB_PID"
log "Fluxbox PID: $FLUXBOX_PID"
log "x11vnc PID: $VNC_PID"
log "websockify PID: $WEBSOCKIFY_PID"
log ""
log "Access:"
log "  http://<server>:6080/vnc.html"
log "====================================="
log ""

################################################################################
# Start FastAPI
################################################################################

cd /app || exit 1

log "Starting Browser Gateway API..."
log "Environment for uvicorn:"
log "  DISPLAY=$DISPLAY"
log "  HEADLESS_MODE=${HEADLESS_MODE:-not_set}"

python -m uvicorn app.services.browser_gateway:app \
  --host 0.0.0.0 \
  --port 7000 \
  --log-level info &

UVICORN_PID=$!
PIDS+=($UVICORN_PID)

wait -n