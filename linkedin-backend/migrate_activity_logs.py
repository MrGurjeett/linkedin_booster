#!/usr/bin/env python3
"""
Migration script to fix ActivityLog data consistency.

FIXES:
1. Set account_id for all logs where it's NULL (from campaign.linkedin_account_id)
2. Remove logs with missing campaign or account
3. Verify foreign key referential integrity

Usage:
    python migrate_activity_logs.py [--dry-run] [--fix]
"""

import sys
import argparse
from sqlalchemy import text

from app.database import SessionLocal
from app.models import ActivityLog, Campaign, LinkedInAccount


def count_nulls(db):
    """Count logs with NULL account_id."""
    query = db.query(ActivityLog).filter(ActivityLog.account_id == None)
    return query.count()


def count_orphans(db):
    """Count logs where campaign doesn't exist."""
    query = """
    SELECT COUNT(*)
    FROM activity_logs al
    LEFT JOIN campaigns c ON al.campaign_id = c.id
    WHERE c.id IS NULL
    """
    result = db.execute(text(query)).fetchone()
    return result[0] if result else 0


def count_missing_account(db):
    """Count logs where campaign has no linkedin_account_id."""
    query = """
    SELECT COUNT(*)
    FROM activity_logs al
    JOIN campaigns c ON al.campaign_id = c.id
    WHERE c.linkedin_account_id IS NULL
    """
    result = db.execute(text(query)).fetchone()
    return result[0] if result else 0


def migrate_fix_account_ids(db):
    """Fix account_id for logs where it's NULL but campaign has linkedin_account_id."""
    query = text("""
    UPDATE activity_logs
    SET account_id = c.linkedin_account_id
    FROM campaigns c
    WHERE activity_logs.campaign_id = c.id
    AND activity_logs.account_id IS NULL
    AND c.linkedin_account_id IS NOT NULL
    """)
    result = db.execute(query)
    db.commit()
    return result.rowcount


def migrate_remove_orphans(db):
    """Remove logs where campaign doesn't exist."""
    query = text("""
    DELETE FROM activity_logs
    WHERE campaign_id NOT IN (SELECT id FROM campaigns)
    """)
    result = db.execute(query)
    db.commit()
    return result.rowcount


def migrate_remove_missing_account(db):
    """Remove logs where campaign has no linkedin_account_id (unrepairable)."""
    query = text("""
    DELETE FROM activity_logs
    WHERE campaign_id IN (
        SELECT id FROM campaigns WHERE linkedin_account_id IS NULL
    )
    """)
    result = db.execute(query)
    db.commit()
    return result.rowcount


def verify_schema(db):
    """Verify ActivityLog table has proper constraints."""
    # This is a manual check since we can't easily inspect constraints in SQLAlchemy
    query = text("""
    SELECT column_name, is_nullable, data_type
    FROM information_schema.columns
    WHERE table_name = 'activity_logs'
    ORDER BY ordinal_position
    """)
    rows = db.execute(query).fetchall()
    
    print("\n📋 ActivityLog Schema:")
    print("─" * 60)
    for (col_name, is_nullable, data_type) in rows:
        nullable = "NULLABLE" if is_nullable == 'YES' else "NOT NULL"
        print(f"  {col_name:15} {data_type:15} {nullable}")
    print("─" * 60)
    
    # Check for problematic nullability
    problems = []
    for (col_name, is_nullable, data_type) in rows:
        if col_name in ['campaign_id', 'account_id', 'action'] and is_nullable == 'YES':
            problems.append(f"  ❌ {col_name} is nullable (should be NOT NULL)")
    
    if problems:
        print("\n⚠️  Schema Issues Found:")
        for p in problems:
            print(p)
        return False
    else:
        print("\n✅ Schema is correct (all NOT NULL constraints in place)")
        return True


def main():
    parser = argparse.ArgumentParser(description="Migrate ActivityLog data for consistency")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done without making changes")
    parser.add_argument("--fix", action="store_true", help="Actually perform the migration")
    args = parser.parse_args()

    db = SessionLocal()
    
    try:
        print("\n" + "="*60)
        print("ActivityLog Data Consistency Migration")
        print("="*60)
        
        # 1. Check schema
        schema_ok = verify_schema(db)
        
        # 2. Analyze current state
        null_count = count_nulls(db)
        orphan_count = count_orphans(db)
        missing_account_count = count_missing_account(db)
        
        print("\n📊 Current State:")
        print("─" * 60)
        print(f"  Logs with NULL account_id:        {null_count}")
        print(f"  Logs with missing campaign:       {orphan_count}")
        print(f"  Logs with campaign but no account: {missing_account_count}")
        print("─" * 60)
        
        if null_count == 0 and orphan_count == 0 and missing_account_count == 0:
            print("\n✅ All data is consistent! No migration needed.")
            return 0
        
        if args.dry_run:
            print("\n🔍 DRY RUN (no changes made):")
            print("  Would fix {0} logs with NULL account_id".format(null_count))
            print("  Would remove {0} orphan logs".format(orphan_count))
            print("  Would remove {0} logs with missing account".format(missing_account_count))
            return 0
        
        if not args.fix:
            print("\n⚠️  Use --fix to apply changes, or --dry-run to preview")
            return 1
        
        # 3. Apply migrations
        print("\n🔧 Applying Migrations:")
        print("─" * 60)
        
        if null_count > 0:
            fixed = migrate_fix_account_ids(db)
            print(f"  ✅ Fixed {fixed} logs with NULL account_id")
        
        if orphan_count > 0:
            removed = migrate_remove_orphans(db)
            print(f"  ✅ Removed {removed} orphan logs")
        
        if missing_account_count > 0:
            removed = migrate_remove_missing_account(db)
            print(f"  ✅ Removed {removed} logs with missing account (irreparable)")
        
        print("─" * 60)
        
        # 4. Verify result
        final_nulls = count_nulls(db)
        final_orphans = count_orphans(db)
        final_missing = count_missing_account(db)
        
        print("\n✅ Migration Complete!")
        print("─" * 60)
        print(f"  Remaining NULL account_id:        {final_nulls} (should be 0)")
        print(f"  Remaining orphan logs:            {final_orphans} (should be 0)")
        print(f"  Remaining missing account logs:   {final_missing} (should be 0)")
        print("─" * 60)
        
        if final_nulls == 0 and final_orphans == 0 and final_missing == 0:
            print("\n🎉 Data integrity verified! All logs are consistent.")
            return 0
        else:
            print("\n❌ Inconsistencies remain. Check logs above.")
            return 1
        
    except Exception as e:
        print(f"\n❌ Error during migration: {e}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
