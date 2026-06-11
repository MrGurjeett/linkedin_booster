#!/bin/bash
# Browser Gateway VNC - Pre-Deployment Checklist
# 
# Use this guide to verify all changes are in place before deploying
# Last Updated: March 15, 2026

CHECK_MARK="✓"
X_MARK="✗"
WARN="!"

echo "Browser Gateway VNC Remote Login - Pre-Deployment Checklist"
echo "==========================================================="
echo ""

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Counter
CHECKS_PASSED=0
CHECKS_FAILED=0

# Function to check if file exists
check_file() {
    local file=$1
    local description=$2
    
    if [ -f "$file" ]; then
        echo -e "${GREEN}${CHECK_MARK}${NC} $description"
        ((CHECKS_PASSED++))
        return 0
    else
        echo -e "${RED}${X_MARK}${NC} $description (NOT FOUND)"
        ((CHECKS_FAILED++))
        return 1
    fi
}

# Function to check file contains string
check_contains() {
    local file=$1
    local string=$2
    local description=$3
    
    if grep -q "$string" "$file" 2>/dev/null; then
        echo -e "${GREEN}${CHECK_MARK}${NC} $description"
        ((CHECKS_PASSED++))
        return 0
    else
        echo -e "${RED}${X_MARK}${NC} $description"
        ((CHECKS_FAILED++))
        return 1
    fi
}

# Function to check command exists
check_command() {
    local cmd=$1
    local description=$2
    
    if command -v "$cmd" &> /dev/null; then
        echo -e "${GREEN}${CHECK_MARK}${NC} $description"
        ((CHECKS_PASSED++))
        return 0
    else
        echo -e "${YELLOW}${WARN}${NC} $description (not available)"
        return 1
    fi
}

echo "STEP 1: File Existence"
echo "─────────────────────────────────────────────────────────"

check_file "docker-compose.yml" "docker-compose.yml exists"
check_file "linkedin-backend/Dockerfile" "linkedin-backend/Dockerfile exists"
check_file "linkedin-backend/start_browser_env.sh" "linkedin-backend/start_browser_env.sh exists"
check_file "reference_docs/BROWSER_GATEWAY_FIX.md" "Browser gateway fix documentation"
check_file "reference_docs/BROWSER_GATEWAY_TROUBLESHOOTING.md" "Troubleshooting guide"
check_file "BROWSER_GATEWAY_DEPLOY.sh" "Deployment script"
check_file "reference_docs/BROWSER_GATEWAY_QUICKREF.md" "Quick reference guide"
check_file "reference_docs/BROWSER_GATEWAY_SUMMARY.md" "Summary documentation"
check_file "reference_docs/BROWSER_GATEWAY_DELIVERABLES.md" "Deliverables checklist"

echo ""
echo "STEP 2: docker-compose.yml Configuration"
echo "─────────────────────────────────────────────────────────"

check_contains "docker-compose.yml" "browser_gateway:" \
    "browser_gateway service exists"
check_contains "docker-compose.yml" 'ports:' \
    "Ports section present"
check_contains "docker-compose.yml" '5900:5900' \
    "VNC port 5900 exposed"
check_contains "docker-compose.yml" '6080:6080' \
    "noVNC port 6080 exposed"
check_contains "docker-compose.yml" '7000:7000' \
    "FastAPI port 7000 exposed"

echo ""
echo "STEP 3: linkedin-backend/Dockerfile Packages"
echo "─────────────────────────────────────────────────────────"

check_contains "linkedin-backend/Dockerfile" 'xvfb' \
    "xvfb package included"
check_contains "linkedin-backend/Dockerfile" 'fluxbox' \
    "fluxbox package included"
check_contains "linkedin-backend/Dockerfile" 'x11vnc' \
    "x11vnc package included"
check_contains "linkedin-backend/Dockerfile" 'websockify' \
    "websockify package included"
check_contains "linkedin-backend/Dockerfile" 'novnc' \
    "novnc package included"
check_contains "linkedin-backend/Dockerfile" 'xset' \
    "xset package included"
check_contains "linkedin-backend/Dockerfile" 'xterm' \
    "xterm package included"

echo ""
echo "STEP 4: linkedin-backend/Dockerfile Verification"
echo "─────────────────────────────────────────────────────────"

check_contains "linkedin-backend/Dockerfile" '/usr/share/novnc' \
    "noVNC installation verification present"
check_contains "linkedin-backend/Dockerfile" 'EXPOSE 5900' \
    "All ports exposed"
check_contains "linkedin-backend/Dockerfile" 'HEALTHCHECK' \
    "Health check included"
check_contains "linkedin-backend/Dockerfile" 'Xvfb|x11vnc|websockify|uvicorn' \
    "Health check monitors all 5 processes"

echo ""
echo "STEP 5: linkedin-backend/start_browser_env.sh Script"
echo "─────────────────────────────────────────────────────────"

check_file "linkedin-backend/start_browser_env.sh" "linkedin-backend/start_browser_env.sh exists"

if [ -x "start_browser_env.sh" ]; then
    echo -e "${GREEN}${CHECK_MARK}${NC} start_browser_env.sh is executable"
    ((CHECKS_PASSED++))
else
    echo -e "${RED}${X_MARK}${NC} start_browser_env.sh is NOT executable"
    ((CHECKS_FAILED++))
fi

check_contains "start_browser_env.sh" '#!/bin/bash' \
    "Proper bash shebang"
check_contains "start_browser_env.sh" 'set -E' \
    "Error handling enabled"
check_contains "start_browser_env.sh" 'trap.*cleanup' \
    "Trap error handling configured"
check_contains "start_browser_env.sh" 'verify_binary' \
    "verify_binary() function present"
check_contains "start_browser_env.sh" 'verify_display' \
    "verify_display() function present"
check_contains "start_browser_env.sh" 'verify_novnc' \
    "verify_novnc() function present"
check_contains "start_browser_env.sh" 'check_port' \
    "check_port() function present"

echo ""
echo "STEP 6: start_browser_env.sh Services"
echo "─────────────────────────────────────────────────────────"

check_contains "start_browser_env.sh" 'Xvfb :99' \
    "Xvfb startup code present"
check_contains "start_browser_env.sh" 'fluxbox -display :99' \
    "Fluxbox startup code present"
check_contains "start_browser_env.sh" 'x11vnc' \
    "x11vnc startup code present"
check_contains "start_browser_env.sh" 'websockify' \
    "websockify startup code present"
check_contains "start_browser_env.sh" 'uvicorn' \
    "uvicorn startup code present"

echo ""
echo "STEP 7: start_browser_env.sh Configuration"
echo "─────────────────────────────────────────────────────────"

if grep -q 'web=/usr/share/novnc' start_browser_env.sh 2>/dev/null; then
    echo -e "${GREEN}${CHECK_MARK}${NC} websockify uses correct noVNC path"
    ((CHECKS_PASSED++))
else
    echo -e "${RED}${X_MARK}${NC} websockify uses correct noVNC path"
    ((CHECKS_FAILED++))
fi
check_contains "start_browser_env.sh" '127.0.0.1:5900' \
    "websockify targets correct VNC endpoint"
check_contains "start_browser_env.sh" '6080' \
    "websockify listens on correct port"
check_contains "start_browser_env.sh" 'app.services.browser_gateway' \
    "FastAPI imports correct module"

echo ""
echo "STEP 8: Environment Setup"
echo "─────────────────────────────────────────────────────────"

check_command "docker" "Docker CLI available"
check_command "docker-compose" "Docker Compose available" || \
check_command "docker" "Docker with compose subcommand"

echo ""
echo "STEP 9: Git Repository"
echo "─────────────────────────────────────────────────────────"

if [ -d ".git" ]; then
    echo -e "${GREEN}${CHECK_MARK}${NC} Repository is git-tracked"
    ((CHECKS_PASSED++))
else
    echo -e "${YELLOW}${WARN}${NC} Not a git repository"
fi

echo ""
echo "STEP 10: Documentation Review"
echo "─────────────────────────────────────────────────────────"

check_contains "BROWSER_GATEWAY_FIX.md" "Root Causes Identified" \
    "Fix documentation complete"
check_contains "BROWSER_GATEWAY_TROUBLESHOOTING.md" "Common Error Messages" \
    "Troubleshooting guide complete"
check_contains "BROWSER_GATEWAY_QUICKREF.md" "Quick Reference Card" \
    "Quick reference complete"
check_contains "BROWSER_GATEWAY_DEPLOY.sh" "docker compose build" \
    "Deployment script complete"

echo ""
echo "═════════════════════════════════════════════════════════"
echo "SUMMARY"
echo "═════════════════════════════════════════════════════════"

TOTAL=$((CHECKS_PASSED + CHECKS_FAILED))

if [ $CHECKS_FAILED -eq 0 ]; then
    echo -e "${GREEN}✓ ALL CHECKS PASSED ($CHECKS_PASSED/$TOTAL)${NC}"
    echo ""
    echo "Ready for deployment! Next steps:"
    echo ""
    echo "  1. Review: cat BROWSER_GATEWAY_FIX.md"
    echo "  2. Deploy: bash BROWSER_GATEWAY_DEPLOY.sh"
    echo "  3. Verify: docker logs linkedin_browser_gateway"
    echo "  4. Test: http://localhost:6080/vnc.html"
    echo ""
    exit 0
else
    echo -e "${RED}✗ CHECKS FAILED ($CHECKS_FAILED/$TOTAL)${NC}"
    echo ""
    echo "Please fix the issues above before deploying."
    echo ""
    echo "Common fixes:"
    echo "  - Make start_browser_env.sh executable: chmod +x start_browser_env.sh"
    echo "  - Verify all files are in repository root"
    echo "  - Check docker and docker-compose are installed"
    echo ""
    exit 1
fi
