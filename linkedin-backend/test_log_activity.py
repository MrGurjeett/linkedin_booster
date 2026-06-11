from app.database import engine
from app.services.logger import log_activity
from sqlalchemy import text

# Test log_activity stores campaign_id as integer
log_activity(42, "connection_sent", "test_profile", "success")
log_activity(42, "message_sent", "test_profile", "success")

with engine.connect() as conn:
    rows = conn.execute(text(
        "SELECT id, campaign_id, action FROM activity_logs ORDER BY id DESC LIMIT 5"
    )).fetchall()

print("Rows after log_activity(42, ...):")
for r in rows:
    print(f"  id={r[0]}  campaign_id={r[1]}  action={r[2]}")

# Cleanup
with engine.connect() as conn:
    conn.execute(text("DELETE FROM activity_logs WHERE target='test_profile'"))
    conn.commit()
print("Cleanup done.")
