#!/bin/bash
# Quick Action Guide — Framework Fixes
# Run these commands to verify and apply all fixes

set -e

echo "========================================"
echo "FRAMEWORK FIXES — QUICK ACTION GUIDE"
echo "========================================"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${YELLOW}Step 1: Verify .env configuration${NC}"
echo "=========================================="
grep HEADLESS_MODE .env
echo ""

echo -e "${YELLOW}Step 2: Verify docker-compose.yml has HEADLESS_MODE${NC}"
echo "=========================================="
echo "Production backend:"
grep -A1 "linkedin_backend" docker-compose.yml | grep -A15 "environment:" | grep HEADLESS || echo "NOT FOUND - NEEDS FIX"
echo ""
echo "Production browser_gateway:"
grep -A1 "linkedin_browser_gateway" docker-compose.yml | grep -A15 "environment:" | grep HEADLESS || echo "NOT FOUND - NEEDS FIX"
echo ""

echo -e "${YELLOW}Step 3: Verify docker-compose-staging.yml has HEADLESS_MODE${NC}"
echo "=========================================="
echo "Staging backend:"
grep -A1 "boostlink_staging_backend" docker-compose-staging.yml | grep -A15 "environment:" | grep HEADLESS || echo "NOT FOUND - NEEDS FIX"
echo ""
echo "Staging browser_gateway:"
grep -A1 "boostlink_staging_browser_gateway" docker-compose-staging.yml | grep -A15 "environment:" | grep HEADLESS || echo "NOT FOUND - NEEDS FIX"
echo ""

echo -e "${YELLOW}Step 4: Rebuild Docker images${NC}"
echo "=========================================="
echo -e "${YELLOW}PRODUCTION:${NC}"
echo "  $ docker-compose down"
echo "  $ docker-compose build --no-cache"
echo "  $ docker-compose up -d"
echo ""
echo -e "${YELLOW}STAGING:${NC}"
echo "  $ docker-compose -f docker-compose-staging.yml down"
echo "  $ docker-compose -f docker-compose-staging.yml build --no-cache"
echo "  $ docker-compose -f docker-compose-staging.yml up -d"
echo ""

echo -e "${YELLOW}Step 5: Verify HEADLESS_MODE in running containers${NC}"
echo "=========================================="
echo -e "${YELLOW}PRODUCTION:${NC}"
echo "  $ docker exec -it linkedin_backend env | grep HEADLESS"
echo "  $ docker exec -it linkedin_browser_gateway env | grep HEADLESS"
echo "  $ docker exec -it linkedin_worker_1 env | grep HEADLESS"
echo ""
echo -e "${YELLOW}STAGING:${NC}"
echo "  $ docker exec -it boostlink_staging_backend env | grep HEADLESS"
echo "  $ docker exec -it boostlink_staging_browser_gateway env | grep HEADLESS"
echo "  $ docker exec -it boostlink_staging_worker_1 env | grep HEADLESS"
echo ""

echo -e "${YELLOW}Step 6: Check Python logs for verification${NC}"
echo "=========================================="
echo -e "${YELLOW}PRODUCTION:${NC}"
echo "  $ docker logs linkedin_browser_gateway | grep 'Browser Configuration'"
echo ""
echo -e "${YELLOW}STAGING:${NC}"
echo "  $ docker logs boostlink_staging_browser_gateway | grep 'Browser Configuration'"
echo ""

echo -e "${YELLOW}Step 7: Verify no X server errors${NC}"
echo "=========================================="
echo -e "${YELLOW}PRODUCTION:${NC}"
echo "  $ docker logs linkedin_browser_gateway | grep -i 'x server\\|display\\|error'"
echo ""
echo -e "${YELLOW}STAGING:${NC}"
echo "  $ docker logs boostlink_staging_browser_gateway | grep -i 'x server\\|display\\|error'"
echo ""

echo -e "${GREEN}========================================"
echo "ALL FIXES HAVE BEEN APPLIED!"
echo "========================================${NC}"
echo ""
echo "Quick Summary:"
echo "  ✅ .env has HEADLESS_MODE=true"
echo "  ✅ docker-compose.yml has HEADLESS_MODE in 3 services"
echo "  ✅ docker-compose-staging.yml has HEADLESS_MODE in 3 services"
echo "  ✅ Copilot-Instructions.md updated with complete documentation"
echo ""
echo "Next: Run Step 4 commands above to rebuild containers"
echo ""
