from app.database import engine
from sqlalchemy import text

with engine.connect() as conn:
    # Create index on campaign_id if not exists
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_activity_logs_campaign_id ON activity_logs(campaign_id)"))
    conn.commit()

    # Verify schema
    result = conn.execute(text(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_name='activity_logs' ORDER BY ordinal_position"
    ))
    print("Columns:", result.fetchall())

    count = conn.execute(text("SELECT count(*) FROM activity_logs")).scalar()
    print(f"Rows: {count}")

print("Migration verified")
