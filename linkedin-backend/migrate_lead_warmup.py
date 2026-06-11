import psycopg2

conn = psycopg2.connect(dbname="linkedin_automation", user="admin", host="localhost")
conn.autocommit = True
cur = conn.cursor()

campaign_cols = [
    ("type",                "VARCHAR DEFAULT 'lead'"),
    ("message_template",    "TEXT"),
    ("connection_limit",    "INTEGER DEFAULT 50"),
    ("message_limit",       "INTEGER DEFAULT 50"),
    ("profile_visit_limit", "INTEGER DEFAULT 20"),
    ("like_limit",          "INTEGER DEFAULT 15"),
    ("comment_limit",       "INTEGER DEFAULT 5"),
    ("delay_seconds",       "INTEGER DEFAULT 10"),
    ("created_at",          "TIMESTAMP DEFAULT NOW()"),
]

lead_cols = [
    ("linkedin_url", "TEXT"),
    ("campaign_id",  "INTEGER"),
    ("status",       "VARCHAR DEFAULT 'pending'"),
    ("created_at",   "TIMESTAMP DEFAULT NOW()"),
]

for col, defn in campaign_cols:
    try:
        cur.execute(f"ALTER TABLE campaigns ADD COLUMN {col} {defn}")
        print(f"campaigns.{col} added")
    except Exception as e:
        print(f"campaigns.{col}: {e}")

for col, defn in lead_cols:
    try:
        cur.execute(f"ALTER TABLE leads ADD COLUMN {col} {defn}")
        print(f"leads.{col} added")
    except Exception as e:
        print(f"leads.{col}: {e}")

cur.close()
conn.close()
print("Migration complete.")
