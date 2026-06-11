"""
diag_verify.py — confirm the fixed analytics logic produces correct output.
Run with: ./venv/bin/python diag_verify.py
"""
from sqlalchemy import text
from app.database import engine
from datetime import datetime, timedelta

SEP = "-" * 60
_ACTIONS = [
    "connection_sent", "message_sent", "reply_received",
    "profile_visited", "post_liked", "post_commented",
]
_KEYS = ["connections", "messages", "replies", "visits", "likes", "comments"]
_KPICASE = """
    SUM(CASE WHEN action = 'connection_sent'  THEN 1 ELSE 0 END) AS connections,
    SUM(CASE WHEN action = 'message_sent'     THEN 1 ELSE 0 END) AS messages,
    SUM(CASE WHEN action = 'reply_received'   THEN 1 ELSE 0 END) AS replies,
    SUM(CASE WHEN action = 'profile_visited'  THEN 1 ELSE 0 END) AS visits,
    SUM(CASE WHEN action = 'post_liked'       THEN 1 ELSE 0 END) AS likes,
    SUM(CASE WHEN action = 'post_commented'   THEN 1 ELSE 0 END) AS comments
"""

with engine.connect() as conn:
    for range_name, days in [("7d", 7), ("30d", 30), ("90d", 90)]:
        now        = datetime.utcnow()
        cur_start  = now - timedelta(days=days)
        prev_start = cur_start - timedelta(days=days)

        # Current period
        cur = conn.execute(
            text(f"SELECT {_KPICASE} FROM activity_logs WHERE created_at >= :s"),
            {"s": cur_start}
        ).fetchone()
        cur_vals = {k: int(getattr(cur, k) or 0) for k in _KEYS}

        # Previous period
        prev = conn.execute(
            text(f"SELECT {_KPICASE} FROM activity_logs WHERE created_at >= :s AND created_at < :e"),
            {"s": prev_start, "e": cur_start}
        ).fetchone()
        prev_vals = {k: int(getattr(prev, k) or 0) for k in _KEYS}

        print(SEP)
        print(f"RANGE: {range_name}  |  cur_start={cur_start.date()}  prev_start={prev_start.date()}")
        print(f"{'Metric':<14} {'Current':>10} {'Previous':>10} {'Trend':>10}")
        print("-" * 46)
        for k in _KEYS:
            c, p = cur_vals[k], prev_vals[k]
            if p:
                trend = f"{round((c-p)/p*100,1):+.1f}%"
            else:
                trend = "null (no prior)"
            print(f"{k:<14} {c:>10} {p:>10} {trend:>10}")

        # Sparkline sample (created_at::date - no timezone conversion)
        actions_sql = ", ".join(f"'{a}'" for a in _ACTIONS)
        rows = conn.execute(text(f"""
            SELECT created_at::date AS day, COUNT(*) AS cnt
            FROM activity_logs
            WHERE created_at >= :s
              AND action IN ({actions_sql})
            GROUP BY created_at::date
            ORDER BY day
        """), {"s": cur_start}).fetchall()

        start_date = cur_start.date()
        end_date   = now.date()
        total_days = (end_date - start_date).days + 1
        day_map    = {str(r[0]): int(r[1]) for r in rows}
        filled = [(start_date + timedelta(days=i), day_map.get(str(start_date + timedelta(days=i)), 0))
                  for i in range(total_days)]

        non_zero = [(str(d), v) for d, v in filled if v > 0]
        print(f"\nSparkline: {len(filled)} day slots, {len(non_zero)} with data")
        for d, v in filled[-5:]:
            print(f"  {d}: {v} actions")

print(SEP)
print("Done — if 'Previous' column shows non-zero, trend badges will display.")
