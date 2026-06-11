"""
test_endpoint.py — simulate the /dashboard/analytics endpoint exactly as FastAPI runs it.
"""
import sys, traceback
from app.database import engine
from sqlalchemy import text
from datetime import datetime, timedelta

_ACTIONS = ["connection_sent","message_sent","reply_received","profile_visited","post_liked","post_commented"]
_KEYS    = ["connections","messages","replies","visits","likes","comments"]
_KPICASE = """
    SUM(CASE WHEN action = 'connection_sent'  THEN 1 ELSE 0 END) AS connections,
    SUM(CASE WHEN action = 'message_sent'     THEN 1 ELSE 0 END) AS messages,
    SUM(CASE WHEN action = 'reply_received'   THEN 1 ELSE 0 END) AS replies,
    SUM(CASE WHEN action = 'profile_visited'  THEN 1 ELSE 0 END) AS visits,
    SUM(CASE WHEN action = 'post_liked'       THEN 1 ELSE 0 END) AS likes,
    SUM(CASE WHEN action = 'post_commented'   THEN 1 ELSE 0 END) AS comments
"""

try:
    with engine.connect() as conn:
        for range_name, days in [("7d", 7), ("30d", 30)]:
            print(f"\n=== range={range_name} ===")
            now        = datetime.utcnow()
            cur_start  = now - timedelta(days=days)
            prev_start = cur_start - timedelta(days=days)

            cur  = conn.execute(text(f"SELECT {_KPICASE} FROM activity_logs WHERE created_at >= :s"), {"s": cur_start}).fetchone()
            prev = conn.execute(text(f"SELECT {_KPICASE} FROM activity_logs WHERE created_at >= :s AND created_at < :e"), {"s": prev_start, "e": cur_start}).fetchone()

            cur_vals  = {k: int(getattr(cur,  k) or 0) for k in _KEYS}
            prev_vals = {k: int(getattr(prev, k) or 0) for k in _KEYS}

            print(f"  cur_vals  = {cur_vals}")
            print(f"  prev_vals = {prev_vals}")

            # Trends
            def trend(c, p): return round((c-p)/p*100,1) if p else None
            trends = {k: trend(cur_vals[k], prev_vals[k]) for k in _KEYS}
            print(f"  trends    = {trends}")

            # Sparkline
            actions_sql = ", ".join(f"'{a}'" for a in _ACTIONS)
            spark_rows = conn.execute(text(f"""
                SELECT created_at::date AS day, action, COUNT(*) AS cnt
                FROM activity_logs
                WHERE created_at >= :s
                  AND action IN ({actions_sql})
                GROUP BY created_at::date, action
                ORDER BY day
            """), {"s": cur_start}).fetchall()

            act_key = dict(zip(_ACTIONS, _KEYS))
            raw = {k: {} for k in _KEYS}
            for row in spark_rows:
                key = act_key.get(row.action)
                if key:
                    raw[key][str(row.day)] = int(row.cnt)

            start_date = cur_start.date()
            end_date   = now.date()
            total_days = (end_date - start_date).days + 1
            sparklines = {}
            for k in _KEYS:
                sparklines[k] = [
                    {"day": str(start_date + timedelta(days=i)),
                     "value": raw[k].get(str(start_date + timedelta(days=i)), 0)}
                    for i in range(total_days)
                ]

            print(f"  sparkline days    = {total_days}")
            conn_spark = sparklines["connections"]
            non_zero = [(d["day"], d["value"]) for d in conn_spark if d["value"] > 0]
            print(f"  connections spark non-zero slots = {len(non_zero)} / {len(conn_spark)}")
            print(f"  last 5 days: {conn_spark[-5:]}")

    print("\nSUCCESS — endpoint logic works correctly.")
except Exception:
    print("\nFAILED — endpoint would 500 with this error:")
    traceback.print_exc()
