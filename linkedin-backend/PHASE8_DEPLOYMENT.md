# Phase 8 Database Setup & Deployment Guide

**Status:** Production Subsystems Implementation Complete  
**Date:** March 15, 2026

---

## 📋 What Was Deployed

**4 Production Automation Subsystems:**
1. ✅ Proxy Rotation Engine
2. ✅ Account Warmup Engine  
3. ✅ Campaign Throttling Engine
4. ✅ LinkedIn Safety Scoring System

**Plus:**
- ✅ Database models (ProxyHealth, LinkedInAccount enhancements)
- ✅ Campaign worker integration (lead, warmup, standard campaigns)
- ✅ Daily scheduled jobs (safety recovery, proxy cleanup)
- ✅ Database initialization script

---

## 🚀 Deployment Steps

### Step 1: Initialize Database Schema

The database tables are created automatically via SQLAlchemy when the FastAPI app starts. However, to verify and manually initialize:

```bash
cd /Users/admin/Automation/linkedin_ai_growth_agent/linkedin-backend

# Activate virtual environment
source venv/bin/activate

# Run initialization script
python init_database.py
```

**Expected output:**
```
[INFO] 🔄 Initializing database schema...
[INFO] ✅ Database schema created successfully

[INFO] 📋 Verifying schema...
[INFO]   ✅ proxy_health table exists
[INFO]   ✅ All required columns present
[INFO]   ✅ linkedin_accounts table exists
[INFO]   ✅ New columns present (safety_score, connected_at)

[INFO] ✅ Database initialization complete!
```

### Step 2: Install Scheduled Job Dependencies

The scheduled jobs use RQ Scheduler. Install if not already present:

```bash
cd /Users/admin/Automation/linkedin_ai_growth_agent/linkedin-backend

# Install rq-scheduler
source venv/bin/activate
pip install rq-scheduler

# Or update requirements.txt and install
echo "rq-scheduler==1.14.0" >> requirements.txt
pip install -r requirements.txt
```

### Step 3: Start the FastAPI Backend

```bash
cd /Users/admin/Automation/linkedin_ai_growth_agent/linkedin-backend
source venv/bin/activate

# Start the API server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Expected startup logs:**
```
[INFO] 🔄 Initializing database schema...
[INFO] ✅ Database schema created successfully
[INFO] 📋 Verifying schema...
[INFO]   ✅ proxy_health table exists
[INFO]   ✅ All required columns present
[INFO] [INIT_JOBS] Registering scheduled jobs with RQ Scheduler...
[INFO] [INIT_JOBS] ✅ Scheduled: daily_safety_score_recovery (every 24h)
[INFO] [INIT_JOBS] ✅ Scheduled: proxy_health_cleanup (every 24h)
```

### Step 4: Start Redis (for scheduled jobs)

```bash
# In another terminal
redis-server
```

### Step 5: Start RQ Scheduler Worker (in another terminal)

```bash
cd /Users/admin/Automation/linkedin_ai_growth_agent/linkedin-backend
source venv/bin/activate

# Start the RQ Scheduler worker
rq-scheduler -i 60 --logging-level INFO
```

**Expected output:**
```
[INFO] 2026-03-15 10:00:00 RQ Scheduler started
[INFO] Waiting for scheduled jobs...
```

---

## 📊 Verifying the Setup

### Check Database Tables

```bash
# Connect to PostgreSQL
psql linkedin_automation

# Verify new tables
\dt

# Check proxy_health table
\d proxy_health

# Check linkedin_accounts columns
\d linkedin_accounts

# Count safety scores
SELECT COUNT(*), AVG(safety_score) FROM linkedin_accounts;

# Check proxy health status distribution
SELECT health_status, COUNT(*) FROM proxy_health GROUP BY health_status;
```

### Check Scheduled Jobs

```bash
# In Python shell
python3 << 'EOF'
from rq_scheduler import Scheduler
from redis import Redis
import os

redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
scheduler = Scheduler(connection=Redis.from_url(redis_url))

print("Scheduled Jobs:")
for job in scheduler.get_jobs():
    print(f"  - {job.func_name}")
    print(f"    Interval: {job.meta.get('interval', 'N/A')} seconds")
    print(f"    Next scheduled: {job.scheduled_time}")
EOF
```

### Test Safety Score Recovery

```bash
python3 << 'EOF'
import sys
sys.path.insert(0, "/Users/admin/Automation/linkedin_ai_growth_agent/linkedin-backend")

from app.jobs.daily_jobs import run_daily_safety_score_recovery

result = run_daily_safety_score_recovery()
print(f"Recovery Job Result: {result}")
EOF
```

---

## 🔄 How It Works

### 1. Proxy Rotation Engine

**Trigger:** Every campaign action (connection, message, like, comment, visit)

**Flow:**
```
action requested
  ↓
get_proxy_for_account(account_id)
  ↓ (Query ProxyHealth for healthiest proxy)
↓
Select proxy with:
  - health_status = "healthy" OR "degraded" 
  - Lowest usage (last_used < others)
↓ 
Execute action with proxy
  ↓
  Success? → record_proxy_success(proxy_id)
     [increments success_count, improves health_status]
  ↓
  Failure? → record_proxy_failure(proxy_id, reason)
     [increments fail_count, marks as "unhealthy" if > 5 fails]
```

**Log Output:**
```
[PROXY_ROTATION] Assigned proxy to account: account_id=5, proxy_id=3, host=143.244.1.1:8080, health=healthy
[PROXY_ROTATION] Proxy success recorded: proxy_id=3, success_count=42
[PROXY_ROTATION] Proxy failure recorded: proxy_id=2, reason=connection_timeout, fail_count=6, health_status=unhealthy
```

### 2. Account Warmup Engine

**Trigger:** Campaign startup (run_campaign)

**Flow:**
```
Campaign scheduled for execution
  ↓
get_warmup_limits(account) 
  ↓ (Calculate days since connected_at)
↓
  days_active = (now - account.connected_at).days
  ↓
  0-2 days? → connections=10, messages=8, visits=20, likes=15, comments=5
  3-4 days? → connections=20, messages=15, visits=40, likes=30, comments=10
  5-7 days? → connections=40, messages=30, visits=60, likes=50, comments=20
  8+ days? → No warmup (normal limits apply)
  ↓
Apply warmup limits as caps to campaign limits
```

**Log Output:**
```
[ACCOUNT_WARMUP] Warmup limits applied: account_id=5, days_active=2, connections=10, messages=8, visits=20
[ACCOUNT_WARMUP] No warmup needed: account_id=7, days_active=9
```

### 3. Campaign Throttling Engine

**Trigger:** Before each action in campaign runner

**Flow:**
```
Action requested (connect, message, like, comment, visit)
  ↓
can_execute_campaign_action(account_id, campaign_id, action_type)
  ↓ (Query ActionLog for last 24h)
↓
Count actions in last 24 hours
  ↓
  count >= campaign.limit? → return (False, "Daily limit reached")
  count < campaign.limit?  → return (True, "Within limit")
  ↓
FALSE? → Log and skip action
TRUE?  → Execute action
```

**Limit Fields (per campaign):**
- `connection_limit` (default 50)
- `message_limit` (default 50)
- `profile_visit_limit` (default 20)
- `like_limit` (default 15)
- `comment_limit` (default 5)

**Log Output:**
```
[CAMPAIGN_THROTTLE] Campaign limit reached: campaign_id=12, action=connection_sent, count=50, limit=50
[CAMPAIGN_THROTTLE] Within daily limit: campaign_id=12, action=message_sent, count=28, limit=50
```

### 4. LinkedIn Safety Scoring System

**Trigger:** 
- On account connection (set score=100)
- On penalty events (checkpoint, captcha, rejection)
- Daily recovery job (+2 points)

**Flow:**
```
Penalty Event Detected (checkpoint, captcha, rejection)
  ↓
apply_safety_penalty(account_id, penalty, reason)
  ↓
  Checkpoint detected? → score -= 20
  CAPTCHA triggered?   → score -= 30
  Message rejected?    → score -= 5
  Connection rejected? → score -= 5
  Proxy failure?       → score -= 10
  ↓
Update account.safety_score in DB
  ↓
Check thresholds:
  score < 20?  → Pause ALL automation for account
  score < 40?  → Degrade limits (30% skip chance for actions)
  score >= 40? → Normal operation
  ↓
Daily Recovery Job (once per day)
  ↓
For each connected account:
  ↓
  No penalty events in last 24h?
    → score += 2 (minimum 0, maximum 100)
```

**Score Thresholds:**
- **< 20 (PAUSED):** All automation stopped. Campaign status = "paused"
- **20-40 (DEGRADED):** 30% chance to skip each action to avoid triggers
- **≥ 40 (NORMAL):** Full automation enabled

**Log Output:**
```
[SAFETY_SCORE] Penalty applied: account_id=5, reason=checkpoint_detected, penalty=-20, score=100→80
[SAFETY_SCORE] Safety threshold reached: account_id=5, score=35, action=degrade_limits
[SAFETY_SCORE] Automation paused: account_id=5, score=15, reason=paused_threshold_exceeded
[SAFETY_SCORE] Recovery applied: account_id=5, score=80→82
```

---

## 🎯 Key Database Tables

### proxy_health
```sql
CREATE TABLE proxy_health (
  id SERIAL PRIMARY KEY,
  proxy_id INTEGER NOT NULL REFERENCES proxies(id),
  fail_count INTEGER DEFAULT 0,
  last_failure TIMESTAMP NULL,
  consecutive_failures INTEGER DEFAULT 0,
  success_count INTEGER DEFAULT 0,
  last_used TIMESTAMP NULL,
  health_status VARCHAR DEFAULT 'healthy', -- healthy | degraded | unhealthy
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);
```

### linkedin_accounts (Enhanced)
```sql
ALTER TABLE linkedin_accounts 
ADD COLUMN safety_score INTEGER DEFAULT 100,  -- 0-100, tracks risk
ADD COLUMN connected_at TIMESTAMP NULL;       -- For warmup tracking
```

---

## 🛡️ Safety Guardrails

### Automatic Pausing

If any account's safety score drops below **20**, automation is **paused immediately**:
- Campaign workers check `should_pause_automation(account_id)` before starting
- If True, campaign is marked as "paused" and no actions are executed
- Account owner can clear penalties manually or wait for recovery

### Degraded Mode

If safety score is **20-40**, all actions have a **30% chance to be skipped**:
- Before each action: if degraded, `random(..) < 0.30` → skip and continue
- Allows account to "cool off" without stopping automation entirely
- Gradual recovery without user intervention required

### Proxy Failover

If a proxy fails **5+ consecutive times**:
- Marked as "unhealthy" and removed from rotation
- Next action automatically assigns to a different healthy proxy
- Failed proxy can recover if future usage succeeds

---

## 📈 Monitoring & Alerts

### Setup Log Monitoring

Monitor these log tags to detect issues:

```bash
# Watch for safety scoring issues
grep "[SAFETY_SCORE]" /var/log/linkedin_ai_backend.log | grep -i "paused\|penalty"

# Watch for proxy failures
grep "[PROXY_ROTATION]" /var/log/linkedin_ai_backend.log | grep "unhealthy"

# Watch for throttling
grep "[CAMPAIGN_THROTTLE]" /var/log/linkedin_ai_backend.log | grep "limit reached"

# Watch for warmup application
grep "[ACCOUNT_WARMUP]" /var/log/linkedin_ai_backend.log
```

### Key Metrics to Track

1. **Safety Score Distribution:**
   ```sql
   SELECT 
     CASE WHEN safety_score < 20 THEN 'PAUSED' 
          WHEN safety_score < 40 THEN 'DEGRADED'
          ELSE 'NORMAL' END as status,
     COUNT(*) as accounts
   FROM linkedin_accounts 
   GROUP BY status;
   ```

2. **Proxy Health Status:**
   ```sql
   SELECT health_status, COUNT(*) FROM proxy_health GROUP BY health_status;
   ```

3. **Daily Recovery Progress:**
   ```sql
   SELECT 
     DATE(updated_at) as date,
     COUNT(DISTINCT id) as recovered_accounts,
     AVG(safety_score) as avg_score
   FROM linkedin_accounts 
   WHERE updated_at > NOW() - INTERVAL '7 days'
   GROUP BY DATE(updated_at);
   ```

---

## 🔧 Troubleshooting

### Issue: Scheduled jobs not running

**Check 1: RQ Scheduler is running**
```bash
ps aux | grep rq-scheduler
# Should see: rq-scheduler -i 60 --logging-level INFO
```

**Check 2: Redis connection**
```bash
redis-cli ping
# Should return: PONG
```

**Check 3: Jobs registered**
```python
from rq_scheduler import Scheduler
from redis import Redis

scheduler = Scheduler(connection=Redis())
for job in scheduler.get_jobs():
    print(job.func_name)
# Should see: app.jobs.daily_jobs.run_daily_safety_score_recovery
#            app.jobs.daily_jobs.run_proxy_health_cleanup
```

### Issue: Safety scores not increasing

**Likely cause:** Daily recovery job not running

**Fix:**
1. Verify RQ Scheduler is running (see above)
2. Manually trigger recovery:
   ```bash
   python3 -c "from app.jobs.daily_jobs import run_daily_safety_score_recovery; print(run_daily_safety_score_recovery())"
   ```
3. Check logs for `[SAFETY_SCORE] Recovery applied:`

### Issue: Proxy rotations not happening

**Likely cause:** No healthy proxies available

**Fix:**
1. Check proxy health table:
   ```sql
   SELECT id, health_status, fail_count FROM proxy_health;
   ```
2. Reset a proxy's health (manually mark as healthy for testing):
   ```sql
   UPDATE proxy_health SET health_status='healthy', fail_count=0 WHERE proxy_id=<id>;
   ```
3. Check proxy rotation logs for `[PROXY_ROTATION]`

### Issue: Warmup limits not applying

**Likely cause:** `connected_at` field not set for account

**Fix:**
1. Check if `connected_at` is set:
   ```sql
   SELECT id, email, connected_at, EXTRACT(DAY FROM NOW() - connected_at) as days_active 
   FROM linkedin_accounts WHERE connected_at IS NOT NULL LIMIT 5;
   ```
2. If NULL, set manually (e.g., 2 days ago):
   ```sql
   UPDATE linkedin_accounts SET connected_at = NOW() - INTERVAL '2 days' WHERE id=<id>;
   ```
3. Next campaign will apply warmup limits

---

## 📝 Configuration

### Tuning Safety Thresholds

To adjust when automation pauses/degrades, edit `app/services/safety_score.py`:

```python
# Current thresholds
SCORE_PAUSED_THRESHOLD = 20      # Below this: pause all automation
SCORE_DEGRADED_THRESHOLD = 40    # Below this: 30% action skip
```

### Tuning Warmup Schedule

To adjust Day 1-2/3-4/5-7 limits, edit `app/services/account_warmup.py`:

```python
# Current schedule
def get_warmup_limits(account_obj_or_date):
    # Days 1-2: connections=10, messages=8, visits=20, likes=15, comments=5
    # Days 3-4: connections=20, messages=15, visits=40, likes=30, comments=10
    # Days 5-7: connections=40, messages=30, visits=60, likes=50, comments=20
    # Days 8+:  No warmup (normal limits)
```

### Tuning Proxy Failure Threshold

To adjust when a proxy is marked unhealthy, edit `app/services/proxy_rotation.py`:

```python
# Current threshold
MAX_CONSECUTIVE_FAILURES = 5  # Mark unhealthy after 5 failures
```

---

## ✅ Deployment Checklist

- [ ] Run `python init_database.py` and verify all tables/columns
- [ ] Install rq-scheduler: `pip install rq-scheduler`
- [ ] Start FastAPI backend: `uvicorn app.main:app --reload`
- [ ] Start Redis: `redis-server`
- [ ] Start RQ Scheduler: `rq-scheduler -i 60 --logging-level INFO`
- [ ] Verify RQ Scheduler logs show scheduled jobs registered
- [ ] Test safety recovery manually: `python -c "from app.jobs.daily_jobs import run_daily_safety_score_recovery; print(run_daily_safety_score_recovery())"`
- [ ] Monitor campaign execution logs for `[PROXY_ROTATION]`, `[SAFETY_SCORE]`, `[CAMPAIGN_THROTTLE]`, `[ACCOUNT_WARMUP]` tags
- [ ] Set up log monitoring/alerts for accounts with safety_score < 40
- [ ] Set up daily process monitoring to ensure RQ Scheduler is always running

---

## 🎓 Architecture Integration

The 4 subsystems integrate into campaign workers (**lead, warmup, standard**) in this order:

```
run_campaign() START
  ↓
1. Validate session + proxy config
2. Check safety_score < 20 → PAUSE if true
3. For each lead/action:
   ↓
   4. Rate limit check (existing)
   5. Campaign throttle check (NEW)
   6. Safety score degradation check (NEW) → 30% skip if score < 40
   7. Get proxy from rotation engine (NEW)
   8. Human behavior delay (existing)
   9. Execute action
   10. Record proxy success/failure (NEW)
   11. Apply safety penalties if needed (NEW)
   ↓
run_campaign() END
```

All systems work together seamlessly without manual configuration.

---

## 📞 Support

For issues or questions about Phase 8 deployment:

1. Check logs: `grep "[SAFETY_SCORE]\|[PROXY_ROTATION]\|[CAMPAIGN_THROTTLE]\|[ACCOUNT_WARMUP]"` 
2. Verify RQ Scheduler running: `ps aux | grep rq-scheduler`
3. Test daily jobs manually (see Troubleshooting)
4. Check `/memories/session/phase8_production_subsystems.md` for technical details

---

**Phase 8 Deployment Complete** ✅
