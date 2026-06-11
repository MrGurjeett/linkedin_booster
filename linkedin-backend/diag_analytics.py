"""
diag_analytics.py — diagnose why /dashboard/analytics returns zeros.
Run with: python diag_analytics.py
"""
from sqlalchemy import text
from app.database import engine
from datetime import datetime, timedelta

SEP = "-" * 60

with engine.connect() as conn:

    # ── 1. DB timezone ────────────────────────────────────────────
    row = conn.execute(text(
        "SELECT NOW(), NOW() AT TIME ZONE 'UTC', current_setting('TimeZone')"
    )).fetchone()
    print(SEP)
    print(f"DB NOW()            : {row[0]}")
    print(f"DB NOW() AT TZ UTC  : {row[1]}")
    print(f"DB timezone setting : {row[2]}")

    # ── 2. Python clock ───────────────────────────────────────────
    py_now = datetime.utcnow()
    print(SEP)
    print(f"Python utcnow()     : {py_now}")

    # ── 3. Row count + date range in table ───────────────────────
    total = conn.execute(text("SELECT COUNT(*) FROM activity_logs")).scalar()
    row2  = conn.execute(text("SELECT MIN(created_at), MAX(created_at) FROM activity_logs")).fetchone()
    print(SEP)
    print(f"Total rows          : {total}")
    print(f"Oldest created_at   : {row2[0]}")
    print(f"Newest created_at   : {row2[1]}")

    # ── 4. Column type ────────────────────────────────────────────
    sample = conn.execute(text(
        "SELECT created_at, pg_typeof(created_at) FROM activity_logs LIMIT 1"
    )).fetchone()
    print(SEP)
    print(f"created_at pg type  : {sample[1]}")
    print(f"Sample value        : {sample[0]}  (Python type: {type(sample[0]).__name__})")

    # ── 5. Count using Python naive-UTC cutoff (what the endpoint does) ──
    for days_label, days in [("7d", 7), ("30d", 30), ("90d", 90)]:
        cutoff = py_now - timedelta(days=days)
        n = conn.execute(
            text("SELECT COUNT(*) FROM activity_logs WHERE created_at >= :s"),
            {"s": cutoff}
        ).scalar()
        print(SEP)
        print(f"Rows in last {days_label} (Python cutoff = {cutoff}): {n}")

    # ── 6. Count using DB-side NOW() AT TZ UTC (sanity check) ────
    for days_label, days in [("7d", 7), ("30d", 30), ("90d", 90)]:
        n = conn.execute(text(
            f"SELECT COUNT(*) FROM activity_logs "
            f"WHERE created_at >= NOW() AT TIME ZONE 'UTC' - interval '{days} days'"
        )).scalar()
        print(f"Rows in last {days_label} (DB-side cutoff)            : {n}")

    # ── 7. KPI counts using Python cutoff ────────────────────────
    cutoff_7 = py_now - timedelta(days=7)
    print(SEP)
    print("KPI counts last 7d (what the endpoint computes):")
    kpi = conn.execute(text("""
        SELECT
            SUM(CASE WHEN action = 'connection_sent'  THEN 1 ELSE 0 END) AS connections,
            SUM(CASE WHEN action = 'message_sent'     THEN 1 ELSE 0 END) AS messages,
            SUM(CASE WHEN action = 'reply_received'   THEN 1 ELSE 0 END) AS replies,
            SUM(CASE WHEN action = 'profile_visited'  THEN 1 ELSE 0 END) AS visits,
            SUM(CASE WHEN action = 'post_liked'       THEN 1 ELSE 0 END) AS likes,
            SUM(CASE WHEN action = 'post_commented'   THEN 1 ELSE 0 END) AS comments
        FROM activity_logs
        WHERE created_at >= :s
    """), {"s": cutoff_7}).fetchone()
    keys = ["connections", "messages", "replies", "visits", "likes", "comments"]
    for k, v in zip(keys, kpi):
        print(f"  {k:15}: {v}")

    # ── 8. Sparkline DATE() key vs Python date key mismatch check ─
    print(SEP)
    print("Sparkline DATE key check (DB vs Python):")
    cutoff_7 = py_now - timedelta(days=7)

    # What the SQL produces
    db_dates = conn.execute(text("""
        SELECT DISTINCT DATE(created_at AT TIME ZONE 'UTC') AS d
        FROM activity_logs
        WHERE created_at >= :s
        ORDER BY d
    """), {"s": cutoff_7}).fetchall()
    db_date_set = {str(r[0]) for r in db_dates}

    # What Python generates
    py_dates = {str((cutoff_7 + timedelta(days=i)).date()) for i in range(7)}

    print(f"  Dates from DB DATE(..AT TZ UTC) : {sorted(db_date_set)}")
    print(f"  Dates Python generates          : {sorted(py_dates)}")
    overlap = db_date_set & py_dates
    missing = db_date_set - py_dates
    print(f"  Overlap (will show data)        : {sorted(overlap)}")
    print(f"  DB dates NOT in Python range    : {sorted(missing)} {'<-- MISMATCH BUG' if missing else ''}")

    # ── 9. Also try DATE() without AT TIME ZONE ──────────────────
    print(SEP)
    print("Sparkline DATE key check WITHOUT AT TIME ZONE:")
    db_dates2 = conn.execute(text("""
        SELECT DISTINCT created_at::date AS d
        FROM activity_logs
        WHERE created_at >= :s
        ORDER BY d
    """), {"s": cutoff_7}).fetchall()
    db_date_set2 = {str(r[0]) for r in db_dates2}
    overlap2 = db_date_set2 & py_dates
    missing2 = db_date_set2 - py_dates
    print(f"  Dates from DB created_at::date  : {sorted(db_date_set2)}")
    print(f"  Dates Python generates          : {sorted(py_dates)}")
    print(f"  Overlap (will show data)        : {sorted(overlap2)}")
    print(f"  DB dates NOT in Python range    : {sorted(missing2)} {'<-- MISMATCH BUG' if missing2 else ''}")

print(SEP)
print("Done.")
