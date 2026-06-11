"""
seed_activity.py — populate activity_logs with realistic historical data.

Usage (from linkedin-backend/):
    python seed_activity.py            # insert 4000 records
    python seed_activity.py --count 5000 --dry-run
"""

import argparse
import sys
from sqlalchemy import create_engine, text

DATABASE_URL = "postgresql://localhost/linkedin_automation"
engine = create_engine(DATABASE_URL)

# ── SQL ───────────────────────────────────────────────────────────────────────
# Uses generate_series + LATERAL random so the whole bulk INSERT runs inside
# Postgres — no Python row-by-row overhead.
# Timestamp is naive UTC to match Column(DateTime) used in the app.
SEED_SQL = """
INSERT INTO activity_logs (action, target, status, created_at, campaign_id)
SELECT
    actions.action,
    'https://linkedin.com/in/demo_user_' || (1 + (random() * 499)::int)::text,
    'success',
    NOW() AT TIME ZONE 'UTC' - (random() * :days || ' days')::interval,
    campaigns.id
FROM generate_series(1, :count) gs

-- pick a random campaign
CROSS JOIN LATERAL (
    SELECT id FROM campaigns ORDER BY random() LIMIT 1
) campaigns

-- pick a weighted-random action
CROSS JOIN LATERAL (
    SELECT
        CASE
            WHEN r < 0.25 THEN 'connection_sent'   -- 25 %
            WHEN r < 0.45 THEN 'message_sent'       -- 20 %
            WHEN r < 0.65 THEN 'profile_visited'    -- 20 %
            WHEN r < 0.80 THEN 'post_liked'         -- 15 %
            WHEN r < 0.90 THEN 'post_commented'     -- 10 %
            ELSE                'reply_received'    -- 10 %
        END AS action
    FROM (SELECT random() AS r) rnd
) actions;
"""

VERIFY_SQLS = {
    "Total rows":
        "SELECT COUNT(*) AS total FROM activity_logs;",
    "Rows by action":
        """SELECT action, COUNT(*) AS cnt
           FROM activity_logs
           GROUP BY action
           ORDER BY cnt DESC;""",
    "Daily counts (last 30 days)":
        """SELECT DATE_TRUNC('day', created_at AT TIME ZONE 'UTC') AS day,
                  COUNT(*) AS cnt
           FROM activity_logs
           WHERE created_at >= NOW() AT TIME ZONE 'UTC' - interval '30 days'
           GROUP BY day
           ORDER BY day DESC;""",
}


def seed(count: int, days: int, dry_run: bool):
    with engine.connect() as conn:

        # ── verify at least one campaign exists ──────────────────────────────
        campaign_count = conn.execute(text("SELECT COUNT(*) FROM campaigns;")).scalar()
        if campaign_count == 0:
            print("ERROR: No campaigns found in the database.")
            print("       Create at least one campaign before seeding activity data.")
            sys.exit(1)

        print(f"Found {campaign_count} campaign(s).")
        before = conn.execute(text("SELECT COUNT(*) FROM activity_logs;")).scalar()
        print(f"activity_logs before: {before:,} rows")

        if dry_run:
            print(f"\n[dry-run] Would insert {count:,} rows spread over the last {days} days.")
            print("         No data was written. Remove --dry-run to apply.\n")
            return

        # ── insert ───────────────────────────────────────────────────────────
        print(f"\nInserting {count:,} rows spread over the last {days} days…")
        conn.execute(text(SEED_SQL), {"count": count, "days": days})
        conn.commit()
        after = conn.execute(text("SELECT COUNT(*) FROM activity_logs;")).scalar()
        print(f"activity_logs after:  {after:,} rows  (+{after - before:,} inserted)\n")

        # ── verification queries ─────────────────────────────────────────────
        for label, sql in VERIFY_SQLS.items():
            print(f"── {label} ──")
            rows = conn.execute(text(sql)).fetchall()
            col_names = conn.execute(text(sql)).keys() if hasattr(
                conn.execute(text(sql)), "keys"
            ) else None
            # Re-execute to get keys cleanly
            result = conn.execute(text(sql))
            keys = list(result.keys())
            rows = result.fetchall()
            col_w = [max(len(k), 6) for k in keys]
            for row in rows:
                for i, v in enumerate(row):
                    col_w[i] = max(col_w[i], len(str(v)))
            header = "  ".join(k.ljust(col_w[i]) for i, k in enumerate(keys))
            print(header)
            print("-" * len(header))
            for row in rows:
                print("  ".join(str(v).ljust(col_w[i]) for i, v in enumerate(row)))
            print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed activity_logs with historical data")
    parser.add_argument("--count", type=int, default=4000, help="Number of rows to insert (default: 4000)")
    parser.add_argument("--days",  type=int, default=90,   help="Spread over this many past days (default: 90)")
    parser.add_argument("--dry-run", action="store_true",  help="Preview only, no writes")
    args = parser.parse_args()

    if args.count < 1 or args.count > 100_000:
        print("ERROR: --count must be between 1 and 100,000")
        sys.exit(1)
    if args.days < 1 or args.days > 365:
        print("ERROR: --days must be between 1 and 365")
        sys.exit(1)

    seed(args.count, args.days, args.dry_run)
