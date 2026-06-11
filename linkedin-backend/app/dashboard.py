from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session
from datetime import datetime, timedelta

from app.database import get_db
from app.auth import get_current_user

router = APIRouter()

_RANGE_DAYS = {"7d": 7, "30d": 30, "90d": 90}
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


@router.get("/dashboard/stats")
def get_dashboard_stats(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    sql = text(f"SELECT {_KPICASE} FROM activity_logs")
    row = db.execute(sql).fetchone()
    return {k: int(getattr(row, k) or 0) for k in _KEYS}


@router.get("/dashboard/analytics")
def get_dashboard_analytics(
    time_range: str = Query(default="7d", alias="range"),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    days = _RANGE_DAYS.get(time_range, 7)
    # Use naive UTC — the created_at column is TIMESTAMP WITHOUT TIME ZONE
    # stored as naive UTC by the app (Column(DateTime) default=datetime.utcnow)
    now       = datetime.utcnow()
    cur_start  = now - timedelta(days=days)
    prev_start = cur_start - timedelta(days=days)

    # ── current period KPIs ──────────────────────────────────────────────────
    sql_cur = text(f"SELECT {_KPICASE} FROM activity_logs WHERE created_at >= :s")
    cur      = db.execute(sql_cur, {"s": cur_start}).fetchone()
    cur_vals = {k: int(getattr(cur, k) or 0) for k in _KEYS}

    # ── previous period KPIs ─────────────────────────────────────────────────
    sql_prev = text(
        f"SELECT {_KPICASE} FROM activity_logs "
        f"WHERE created_at >= :s AND created_at < :e"
    )
    prev      = db.execute(sql_prev, {"s": prev_start, "e": cur_start}).fetchone()
    prev_vals = {k: int(getattr(prev, k) or 0) for k in _KEYS}

    def _trend(c: int, p: int):
        if not p:
            return None
        return round((c - p) / p * 100, 1)

    trends = {k: _trend(cur_vals[k], prev_vals[k]) for k in _KEYS}

    # ── daily sparkline ───────────────────────────────────────────────────────
    # Cast directly to ::date — column is naive, no timezone conversion needed.
    # Using AT TIME ZONE on a session set to IST would shift dates incorrectly.
    _actions_sql = ", ".join(f"'{a}'" for a in _ACTIONS)
    sql_spark = text(f"""
        SELECT
            created_at::date AS day,
            action,
            COUNT(*)         AS cnt
        FROM activity_logs
        WHERE created_at >= :s
          AND action IN ({_actions_sql})
        GROUP BY created_at::date, action
        ORDER BY day
    """)
    spark_rows = db.execute(sql_spark, {"s": cur_start}).fetchall()

    act_key = dict(zip(_ACTIONS, _KEYS))
    raw: dict = {k: {} for k in _KEYS}
    for row in spark_rows:
        key = act_key.get(row.action)
        if key:
            raw[key][str(row.day)] = int(row.cnt)

    # Build inclusive date range: cur_start.date() … today
    sparklines: dict = {}
    start_date = cur_start.date()
    end_date   = now.date()
    total_days = (end_date - start_date).days + 1   # inclusive
    for k in _KEYS:
        arr = []
        for i in range(total_days):
            day = start_date + timedelta(days=i)
            arr.append({"day": str(day), "value": raw[k].get(str(day), 0)})
        sparklines[k] = arr

    return {
        **cur_vals,
        "trend":      trends,
        "sparklines": sparklines,
    }
