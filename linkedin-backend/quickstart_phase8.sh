#!/bin/bash
# Quick Start Script for Phase 8 Production Subsystems
# Initializes database and starts all required services

set -e

PROJECT_DIR="/Users/admin/Automation/linkedin_ai_growth_agent"
BACKEND_DIR="$PROJECT_DIR/linkedin-backend"
UI_DIR="$PROJECT_DIR/linkedin-ui"

echo "========================================"
echo "Phase 8: Production Subsystems"
echo "Quick Start - All Services"
echo "========================================"
echo ""

# Color codes
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Step 1: Initialize Database
echo -e "${YELLOW}1️⃣  Initializing Database Schema...${NC}"
cd "$BACKEND_DIR"
source venv/bin/activate
python3 init_database.py || {
    echo "❌ Database initialization failed"
    exit 1
}
echo -e "${GREEN}✅ Database initialized${NC}"
echo ""

# Step 2: Check Redis
echo -e "${YELLOW}2️⃣  Checking Redis Connection...${NC}"
if ! redis-cli ping > /dev/null 2>&1; then
    echo -e "${YELLOW}ℹ️  Redis not running. Start with: redis-server${NC}"
    echo -e "${YELLOW}   In another terminal, run:${NC}"
    echo -e "${YELLOW}   redis-server${NC}"
else
    echo -e "${GREEN}✅ Redis is running${NC}"
fi
echo ""

# Step 3: Information for user
echo -e "${YELLOW}3️⃣  Starting Services...${NC}"
echo ""
echo -e "${YELLOW}🚀 In Terminal 1 (Backend API):${NC}"
echo "   cd $BACKEND_DIR"
echo "   source venv/bin/activate"
echo "   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
echo ""
echo -e "${YELLOW}🚀 In Terminal 2 (Redis):${NC}"
echo "   redis-server"
echo ""
echo -e "${YELLOW}🚀 In Terminal 3 (RQ Scheduler - Daily Jobs):${NC}"
echo "   cd $BACKEND_DIR"
echo "   source venv/bin/activate"
echo "   rq-scheduler -i 60 --logging-level INFO"
echo ""
echo -e "${YELLOW}🚀 In Terminal 4 (Frontend):${NC}"
echo "   cd $UI_DIR"
echo "   npm run dev"
echo ""
echo "========================================"
echo -e "${GREEN}✅ Setup Complete!${NC}"
echo "========================================"
echo ""
echo -e "${YELLOW}📋 Configuration:${NC}"
echo "   Backend: http://localhost:8000"
echo "   Frontend: http://localhost:3000"
echo "   Redis: localhost:6379"
echo ""
echo -e "${YELLOW}📊 Verify Safety Score Recovery Job:${NC}"
echo "   python3 << 'EOF'"
echo "from app.jobs.daily_jobs import run_daily_safety_score_recovery"
echo "result = run_daily_safety_score_recovery()"
echo "print(f'Recovery Result: {result}')"
echo "   EOF"
echo ""
echo -e "${YELLOW}📊 Verify Scheduled Jobs:${NC}"
echo "   python3 << 'EOF'"
echo "from rq_scheduler import Scheduler"
echo "from redis import Redis"
echo "scheduler = Scheduler(connection=Redis())"
echo "for job in scheduler.get_jobs():"
echo "    print(f'{job.func_name}')"
echo "   EOF"
echo ""
echo -e "${YELLOW}📚 Full documentation: PHASE8_DEPLOYMENT.md${NC}"
echo ""
