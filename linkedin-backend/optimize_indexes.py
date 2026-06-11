#!/usr/bin/env python3
"""
Database index optimization for activity logging.

Ensures fast queries on activity_logs table by creating indexes on:
- campaign_id (for filtering logs by campaign)
- account_id (for rate limiting checks and account-specific queries)

Usage:
    python optimize_indexes.py [--verify]
"""

import sys
from sqlalchemy import text, inspect
from app.database import engine

def get_existing_indexes():
    """Get list of existing index names on activity_logs table."""
    inspector = inspect(engine)
    indexes = inspector.get_indexes('activity_logs')
    return {idx['name'] for idx in indexes}

def create_indexes():
    """Create required indexes if they don't exist."""
    existing = get_existing_indexes()
    required = {
        'idx_activity_campaign': 'CREATE INDEX IF NOT EXISTS idx_activity_campaign ON activity_logs(campaign_id)',
        'idx_activity_account': 'CREATE INDEX IF NOT EXISTS idx_activity_account ON activity_logs(account_id)',
        'idx_activity_created': 'CREATE INDEX IF NOT EXISTS idx_activity_created ON activity_logs(created_at)',
    }
    
    print("╔════════════════════════════════════════════════════════════════╗")
    print("║  DATABASE INDEX OPTIMIZATION - activity_logs                  ║")
    print("╚════════════════════════════════════════════════════════════════╝")
    print()
    print("📊 Existing Indexes:")
    for name in sorted(existing):
        print(f"  ✓ {name}")
    print()
    
    print("🔧 Creating Missing Indexes...")
    created = []
    skipped = []
    
    with engine.connect() as conn:
        for name, sql in required.items():
            try:
                conn.execute(text(sql))
                conn.commit()
                created.append(name)
                print(f"  ✅ {name}")
            except Exception as e:
                # Index might already exist or other issue
                if "already exists" in str(e).lower():
                    skipped.append(name)
                    print(f"  ⏭️  {name} (already exists)")
                else:
                    print(f"  ❌ {name}: {str(e)}")
    
    print()
    print("════════════════════════════════════════════════════════════════")
    print(f"✅ Created: {len(created)} indexes")
    print(f"⏭️  Skipped: {len(skipped)} indexes (already exist)")
    print("════════════════════════════════════════════════════════════════")
    print()
    
    return len(created) + len(skipped) == len(required)

def verify_indexes():
    """Verify that all required indexes exist."""
    existing = get_existing_indexes()
    required = {'idx_activity_campaign', 'idx_activity_account', 'idx_activity_created'}
    missing = required - existing
    
    print("📋 Index Verification:")
    for req in required:
        if req in existing:
            print(f"  ✅ {req}")
        else:
            print(f"  ❌ {req} (MISSING)")
    
    if missing:
        print(f"\n⚠️  Missing {len(missing)} index(es)")
        return False
    else:
        print(f"\n✅ All {len(required)} required indexes are present")
        return True

if __name__ == "__main__":
    import os
    os.chdir(os.path.dirname(__file__))
    sys.path.insert(0, os.getcwd())
    
    # Import models to ensure database is initialized
    from app import models
    models.Base.metadata.create_all(bind=engine)
    
    if "--verify" in sys.argv:
        success = verify_indexes()
    else:
        success = create_indexes()
        print("\nTo verify indexes, run: python optimize_indexes.py --verify")
    
    sys.exit(0 if success else 1)
