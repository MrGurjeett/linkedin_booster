#!/usr/bin/env python3
"""Quick verification of account_id in recent logs"""

import sys
sys.path.insert(0, '/Users/admin/Automation/linkedin_ai_growth_agent/linkedin-backend')

from app.database import SessionLocal
from app.models import ActivityLog
from sqlalchemy import desc

db = SessionLocal()

print("\n" + "="*80)
print("RECENT ACTIVITY LOGS - ACCOUNT_ID VERIFICATION")
print("="*80 + "\n")

recent_logs = db.query(ActivityLog).order_by(desc(ActivityLog.created_at)).limit(10).all()

if not recent_logs:
    print("No logs found")
else:
    print(f"{'ID':<6} {'Campaign':<12} {'Account':<10} {'Action':<30} {'Status':<8}")
    print("-" * 80)
    
    for log in recent_logs:
        action_str = (log.action[:27] + "...") if len(log.action) > 30 else log.action
        marker = " ← TEST" if log.campaign_id == 99999 else ""
        print(f"{log.id:<6} {log.campaign_id:<12} {log.account_id or 'NULL':<10} {action_str:<30} {log.status:<8}{marker}")

print("\n" + "="*80)

total_logs = db.query(ActivityLog).count()
null_account_ids = db.query(ActivityLog).filter(ActivityLog.account_id == None).count()
populated = total_logs - null_account_ids

print(f"Total logs:        {total_logs}")
print(f"With account_id:   {populated}")
print(f"NULL account_id:   {null_account_ids}")
print("="*80 + "\n")

db.close()
