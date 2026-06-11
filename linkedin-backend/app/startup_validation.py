"""
Startup validation for data consistency.

Runs on app startup to verify:
1. All campaigns have linkedin_account_id
2. ActivityLog table has NOT NULL constraints
3. No orphaned logs exist
4. Foreign key relationships valid

Called from: app/main.py startup event
"""

import logging
from sqlalchemy import text
from app.database import SessionLocal
from app.models import Campaign, ActivityLog, LinkedInAccount

logger = logging.getLogger(__name__)


def validate_startup():
    """
    Run comprehensive data validation on startup.
    Returns (is_valid, warnings, errors)
    """
    db = SessionLocal()
    warnings = []
    errors = []
    
    try:
        # 1. Check ActivityLog schema
        try:
            schema = text("""
                SELECT column_name, is_nullable
                FROM information_schema.columns
                WHERE table_name = 'activity_logs'
                AND column_name IN ('campaign_id', 'account_id', 'action')
            """)
            rows = db.execute(schema).fetchall()
            for (col_name, is_nullable) in rows:
                if is_nullable == 'YES':
                    errors.append(f"ActivityLog.{col_name} is NULLABLE (should be NOT NULL)")
        except Exception as e:
            logger.warning(f"Could not check schema: {e}")
        
        # 2. Check campaigns without linkedin_account_id
        campaigns_no_account = db.query(Campaign).filter(
            Campaign.linkedin_account_id == None
        ).count()
        if campaigns_no_account > 0:
            errors.append(f"{campaigns_no_account} campaigns missing linkedin_account_id")
        
        # 3. Check for NULL account_id in activity logs
        logs_no_account = db.query(ActivityLog).filter(
            ActivityLog.account_id == None
        ).count()
        if logs_no_account > 0:
            warnings.append(f"{logs_no_account} activity logs with NULL account_id")
        
        # 4. Check for NULL campaign_id in activity logs
        logs_no_campaign = db.query(ActivityLog).filter(
            ActivityLog.campaign_id == None
        ).count()
        if logs_no_campaign > 0:
            errors.append(f"{logs_no_campaign} activity logs with NULL campaign_id")
        
        # 5. Check for orphaned logs (campaign doesn't exist)
        orphan_query = text("""
            SELECT COUNT(*)
            FROM activity_logs
            WHERE campaign_id NOT IN (SELECT id FROM campaigns)
        """)
        orphan_count = db.execute(orphan_query).fetchone()[0]
        if orphan_count > 0:
            warnings.append(f"{orphan_count} orphaned activity logs (campaign deleted)")
        
        # 6. Check for orphaned account references
        orphan_account_query = text("""
            SELECT COUNT(*)
            FROM activity_logs
            WHERE account_id NOT IN (SELECT id FROM linkedin_accounts)
        """)
        orphan_account_count = db.execute(orphan_account_query).fetchone()[0]
        if orphan_account_count > 0:
            errors.append(f"{orphan_account_count} logs with invalid account_id")
        
        # 7. Check for campaigns with invalid account_id
        invalid_campaign_account_query = text("""
            SELECT COUNT(*)
            FROM campaigns
            WHERE linkedin_account_id IS NOT NULL
            AND linkedin_account_id NOT IN (SELECT id FROM linkedin_accounts)
        """)
        invalid_count = db.execute(invalid_campaign_account_query).fetchone()[0]
        if invalid_count > 0:
            errors.append(f"{invalid_count} campaigns with invalid linkedin_account_id")
        
        # 8. Summary stats
        total_campaigns = db.query(Campaign).count()
        total_logs = db.query(ActivityLog).count()
        total_accounts = db.query(LinkedInAccount).count()
        
        is_valid = len(errors) == 0
        
        # Log results
        print("\n" + "="*60)
        print("📊 STARTUP DATA VALIDATION")
        print("="*60)
        print(f"✓ Campaigns: {total_campaigns}")
        print(f"✓ LinkedIn Accounts: {total_accounts}")
        print(f"✓ Activity Logs: {total_logs}")
        print("="*60)
        
        if warnings:
            print("\n⚠️  WARNINGS (non-blocking):")
            for w in warnings:
                logger.warning(f"  • {w}")
                print(f"  • {w}")
        
        if errors:
            print("\n❌ ERRORS (data inconsistency):")
            for e in errors:
                logger.error(f"  • {e}")
                print(f"  • {e}")
            print("\nRun: python migrate_activity_logs.py --fix")
        else:
            print("\n✅ All data integrity checks passed!")
        
        print("="*60 + "\n")
        
        return is_valid, warnings, errors
        
    finally:
        db.close()


if __name__ == "__main__":
    # Can be run standalone for debugging
    is_valid, warnings, errors = validate_startup()
    exit(0 if is_valid else 1)
