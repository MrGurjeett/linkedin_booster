#!/bin/bash

# Database Consistency Fix - Quick Implementation Guide
# Run this script to deploy and verify the logging consistency fix

set -e

cd /Users/admin/Automation/linkedin_ai_growth_agent/linkedin-backend

echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║  DATABASE CONSISTENCY FIX IMPLEMENTATION GUIDE                    ║"
echo "║  LinkedIn AI Growth Agent — Activity Logging Pipeline             ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo ""

# ─────────────────────────────────────────────────────────────────────────
echo "📋 STEP 1: Backup Current Database"
echo "─────────────────────────────────────────────────────────────────────"
echo ""
echo "Command:"
echo "  pg_dump linkedin_automation > backup_\$(date +%Y%m%d_%H%M%S).sql"
echo ""
echo "Status: ⏳ MANUAL - Run this now before proceeding"
echo ""

# ─────────────────────────────────────────────────────────────────────────
echo "📋 STEP 2: Code Deployments (Already Done)"
echo "─────────────────────────────────────────────────────────────────────"
echo ""
echo "Files Updated:"
echo "  ✅ app/models/activity_log.py          (FK constraints)"
echo "  ✅ app/logs.py                         (auto-resolve account_id)"
echo "  ✅ app/services/logger.py              (enforce account_id)"
echo "  ✅ app/main.py                         (startup validation)"
echo "  ✅ automation/activity_logger.py       (deprecation notice)"
echo ""
echo "Files Created:"
echo "  ✅ migrate_activity_logs.py            (data cleanup)"
echo "  ✅ app/startup_validation.py           (startup checks)"
echo "  ✅ app/services/safe_logging.py        (fail-safe wrapper)"
echo "  ✅ tests/test_activity_logging.py      (test suite)"
echo ""

# ─────────────────────────────────────────────────────────────────────────
echo "📋 STEP 3: Analyze Current Data"
echo "─────────────────────────────────────────────────────────────────────"
echo ""
echo "Command:"
echo "  python migrate_activity_logs.py --dry-run"
echo ""
echo "This will show:"
echo "  • Logs with NULL account_id"
echo "  • Orphaned logs (missing campaigns)"
echo "  • Logs with campaigns but no account"
echo ""

# ─────────────────────────────────────────────────────────────────────────
echo "📋 STEP 4: Fix Existing Data"
echo "─────────────────────────────────────────────────────────────────────"
echo ""
echo "Command:"
echo "  python migrate_activity_logs.py --fix"
echo ""
echo "This will:"
echo "  • Set account_id from campaign for fixable logs"
echo "  • Remove orphaned logs"
echo "  • Remove irreparable logs"
echo ""
echo "Status: ⏳ MANUAL - Run after reviewing --dry-run output"
echo ""

# ─────────────────────────────────────────────────────────────────────────
echo "📋 STEP 5: Verify Migration"
echo "─────────────────────────────────────────────────────────────────────"
echo ""
echo "Command:"
echo "  python migrate_activity_logs.py"
echo ""
echo "Expected output:"
echo "  ✓ Campaigns: N"
echo "  ✓ LinkedIn Accounts: M"
echo "  ✓ Activity Logs: X"
echo "  ✅ All data integrity checks passed!"
echo ""

# ─────────────────────────────────────────────────────────────────────────
echo "📋 STEP 6: Restart Backend & Validate"
echo "─────────────────────────────────────────────────────────────────────"
echo ""
echo "Commands:"
echo "  docker compose down"
echo "  docker compose up -d"
echo "  sleep 5"
echo "  docker logs linkedin_backend 2>&1 | grep -A 20 'STARTUP DATA VALIDATION'"
echo ""
echo "Expected:"
echo "  ============================================================"
echo "  📊 STARTUP DATA VALIDATION"
echo "  ============================================================"
echo "  ✓ Campaigns: N"
echo "  ✓ LinkedIn Accounts: M"
echo "  ✓ Activity Logs: X"
echo "  ✅ All data integrity checks passed!"
echo "  ============================================================"
echo ""

# ─────────────────────────────────────────────────────────────────────────
echo "📋 STEP 7: Run Test Suite"
echo "─────────────────────────────────────────────────────────────────────"
echo ""
echo "Command:"
echo "  pytest tests/test_activity_logging.py -v"
echo ""
echo "Expected: All tests pass"
echo ""

# ─────────────────────────────────────────────────────────────────────────
echo "📋 STEP 8: Final Verification Checks"
echo "─────────────────────────────────────────────────────────────────────"
echo ""

echo "CHECK 1: No NULL account_id"
result=$(psql postgresql://localhost/linkedin_automation -c "SELECT COUNT(*) FROM activity_logs WHERE account_id IS NULL;" 2>/dev/null | grep -oE '[0-9]+' | tail -1)
if [ "$result" = "0" ]; then
    echo "  ✅ No NULL account_id found (count: 0)"
else
    echo "  ❌ Found $result logs with NULL account_id"
fi

echo ""
echo "CHECK 2: No orphaned logs"
result=$(psql postgresql://localhost/linkedin_automation -c "SELECT COUNT(*) FROM activity_logs WHERE campaign_id NOT IN (SELECT id FROM campaigns);" 2>/dev/null | grep -oE '[0-9]+' | tail -1)
if [ "$result" = "0" ]; then
    echo "  ✅ No orphaned logs found (count: 0)"
else
    echo "  ❌ Found $result orphaned logs"
fi

echo ""
echo "CHECK 3: Test logging endpoint"
response=$(curl -s -X POST http://127.0.0.1:8000/logs \
  -H "Content-Type: application/json" \
  -H "X-API-KEY: test" \
  -d '{"campaign_id": 1, "action": "test", "target": "test", "status": "success"}' 2>/dev/null | grep -o '"ok"')
if [ ! -z "$response" ]; then
    echo "  ✅ POST /logs endpoint responding correctly"
else
    echo "  ❌ POST /logs endpoint not responding as expected"
fi

echo ""

# ─────────────────────────────────────────────────────────────────────────
echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║  IMPLEMENTATION CHECKLIST                                         ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo ""
echo "Before deployment:"
echo "  ☐ Backup database"
echo "  ☐ Review DATABASE_CONSISTENCY_FIX.md"
echo "  ☐ Review code changes"
echo ""
echo "During deployment:"
echo "  ☐ Run --dry-run"
echo "  ☐ Run --fix"
echo "  ☐ Restart backend"
echo "  ☐ Check startup validation output"
echo ""
echo "After deployment:"
echo "  ☐ Run test suite"
echo "  ☐ Run verification checks"
echo "  ☐ Test logging endpoint"
echo "  ☐ Run a test campaign"
echo "  ☐ Monitor backend logs"
echo ""
echo "All done? ✅ System is now consistent and production-ready!"
echo ""
