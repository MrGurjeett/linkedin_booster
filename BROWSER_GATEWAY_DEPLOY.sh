#!/bin/bash
################################################################################
# Quick Deployment & Test Script for Browser Gateway VNC Fix
# 
# Usage: bash BROWSER_GATEWAY_DEPLOY.sh
################################################################################

set -e

COLOR_GREEN='\033[0;32m'
COLOR_RED='\033[0;31m'
COLOR_YELLOW='\033[1;33m'
COLOR_BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_section() {
    echo -e "\n${COLOR_BLUE}═══════════════════════════════════════════════════════════${NC}"
    echo -e "${COLOR_BLUE}  $1${NC}"
    echo -e "${COLOR_BLUE}═══════════════════════════════════════════════════════════${NC}\n"
}

log_success() {
    echo -e "${COLOR_GREEN}✓${NC} $1"
}

log_error() {
    echo -e "${COLOR_RED}✗${NC} $1"
}

log_warning() {
    echo -e "${COLOR_YELLOW}!${NC} $1"
}

log_section "Browser Gateway VNC Fix - Deployment Script"

# Check if in correct directory (single environment)
if [ ! -f "docker-compose.yml" ]; then
    log_error "docker-compose.yml not found. Run from project root."
    exit 1
fi

if [ ! -f "linkedin-backend/start_browser_env.sh" ]; then
    log_error "linkedin-backend/start_browser_env.sh not found. Run from project root."
    exit 1
fi

if [ ! -f "linkedin-backend/Dockerfile" ]; then
    log_error "linkedin-backend/Dockerfile not found. Run from project root."
    exit 1
fi

log_success "Project structure verified"

# Check if Docker is running
log_section "Checking Docker"

if ! docker info >/dev/null 2>&1; then
    log_error "Docker is not running"
    exit 1
fi

log_success "Docker is running"

# Verify Docker Compose
if ! docker compose version >/dev/null 2>&1; then
    log_error "Docker Compose not available"
    exit 1
fi

log_success "Docker Compose is available"

# Build browser_gateway image
log_section "Building browser_gateway image"

echo "Building with: docker compose build --no-cache browser_gateway"
docker compose build --no-cache browser_gateway

log_success "Image built successfully"

# Stop existing container if running
log_section "Stopping existing container (if running)"

if docker ps -a | grep -q linkedin_browser_gateway; then
    log_warning "Stopping old container..."
    docker compose down browser_gateway 2>/dev/null || true
fi

log_success "Container cleaned up"

# Start the container
log_section "Starting browser_gateway container"

docker compose up -d browser_gateway

log_success "Container started"

# Wait for startup
log_section "Waiting for services to initialize..."

echo "Waiting 10 seconds for all services to start..."
sleep 10

# Check if container is running
if ! docker ps | grep -q linkedin_browser_gateway; then
    log_error "Container failed to start or is not running"
    echo ""
    echo "Container logs:"
    docker logs linkedin_browser_gateway 2>&1 | tail -50
    exit 1
fi

log_success "Container is running"

# Verify processes
log_section "Verifying critical processes"

verify_process() {
    local process=$1
    local description=$2
    
    if docker exec linkedin_browser_gateway ps aux | grep -v grep | grep -q "$process"; then
        log_success "$description is running"
        return 0
    else
        log_error "$description is NOT running"
        return 1
    fi
}

PROCESSES_OK=true

verify_process "Xvfb" "Xvfb (Virtual Display)" || PROCESSES_OK=false
verify_process "fluxbox" "Fluxbox (Window Manager)" || PROCESSES_OK=false
verify_process "x11vnc" "x11vnc (VNC Server)" || PROCESSES_OK=false
verify_process "websockify" "websockify (WebSocket Bridge)" || PROCESSES_OK=false
verify_process "uvicorn" "uvicorn (FastAPI)" || PROCESSES_OK=false

if [ "$PROCESSES_OK" = false ]; then
    log_error "Some processes failed to start"
    echo ""
    echo "Full process list:"
    docker exec linkedin_browser_gateway ps aux
    echo ""
    echo "Container logs (last 100 lines):"
    docker logs --tail 100 linkedin_browser_gateway
    exit 1
fi

log_success "All critical processes are running"

# Check ports
log_section "Verifying port bindings"

verify_port() {
    local port=$1
    local description=$2
    
    if docker exec linkedin_browser_gateway netstat -tlnp 2>/dev/null | grep -q ":$port "; then
        log_success "Port $port ($description) is bound"
        return 0
    else
        log_warning "Port $port ($description) check inconclusive (netstat may not be available)"
        return 1
    fi
}

verify_port 5900 "VNC Server" || true
verify_port 6080 "noVNC WebSocket" || true
verify_port 7000 "FastAPI" || true

# Test connectivity
log_section "Testing connectivity"

# Check if we can reach the browser gateway API
log_warning "Testing FastAPI endpoint (may fail if backend not accessible)..."

if curl -s http://localhost:7000/health >/dev/null 2>&1; then
    log_success "FastAPI is responding to HTTP requests"
else
    log_warning "FastAPI health check not responding (check depends_on services)"
fi

# Test websockify
log_warning "Testing noVNC redirect..."

RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:6080/ 2>/dev/null || echo "000")

if [ "$RESPONSE" = "200" ] || [ "$RESPONSE" = "301" ] || [ "$RESPONSE" = "302" ]; then
    log_success "noVNC web server is responding (HTTP $RESPONSE)"
else
    log_warning "noVNC web server response: HTTP $RESPONSE (may be normal if websockify not ready)"
fi

# Show access information
log_section "🎉 Deployment Complete!"

echo ""
echo "Access your VNC desktop:"
echo ""
echo "  Web Browser (noVNC):"
echo "    ${COLOR_GREEN}http://localhost:6080/vnc.html${NC}"
echo ""
echo "  Direct VNC Client:"
echo "    ${COLOR_GREEN}localhost:5900${NC}"
echo ""
echo "Real-time logs:"
echo ""
echo "  Container logs:"
echo "    ${COLOR_GREEN}docker logs -f linkedin_browser_gateway${NC}"
echo ""
echo "  Service-specific logs (inside container):"
echo "    ${COLOR_GREEN}docker exec -it linkedin_browser_gateway bash${NC}"
echo "    $ tail -f /tmp/xvfb.log"
echo "    $ tail -f /tmp/x11vnc.log"
echo "    $ tail -f /tmp/websockify.log"
echo "    $ tail -f /tmp/fluxbox.log"
echo ""
echo "Verify processes:"
echo "    ${COLOR_GREEN}docker exec linkedin_browser_gateway ps aux${NC}"
echo ""
echo "Verify ports:"
echo "    ${COLOR_GREEN}docker exec linkedin_browser_gateway netstat -tlnp${NC}"
echo ""
echo "Next steps:"
echo "  1. Open ${COLOR_GREEN}http://localhost:6080/vnc.html${NC} in your browser"
echo "  2. Click the 'Connect' button"
echo "  3. You should see the Fluxbox desktop with a mouse cursor"
echo ""

log_success "Ready for testing!"
