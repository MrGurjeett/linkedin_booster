"""
Create database indexes for activity_logs table.
Run this after all migrations/schema updates.
"""

from app.database import engine
from sqlalchemy import text

print("Creating indexes on activity_logs table...")

try:
    with engine.connect() as conn:
        # Index for queries filtered by campaign_id (most common query)
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_activity_logs_campaign_id 
            ON activity_logs(campaign_id)
        """))
        print("✓ Created idx_activity_logs_campaign_id")
        
        # Composite index for (campaign_id, created_at DESC) queries
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_activity_logs_campaign_created 
            ON activity_logs(campaign_id, created_at DESC)
        """))
        print("✓ Created idx_activity_logs_campaign_created")
        
        # Index for action type queries (useful for analytics)
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_activity_logs_action 
            ON activity_logs(action)
        """))
        print("✓ Created idx_activity_logs_action")
        
        # Index for date-based queries (created_at::date)
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_activity_logs_created_date 
            ON activity_logs(CAST(created_at AS DATE))
        """))
        print("✓ Created idx_activity_logs_created_date")
        
        # Index for status queries
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_activity_logs_status 
            ON activity_logs(status)
        """))
        print("✓ Created idx_activity_logs_status")
        
        conn.commit()
        print("\n✅ All indexes created successfully")
        
except Exception as e:
    print(f"❌ Error creating indexes: {e}")
    raise
