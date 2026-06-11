"""
migrate_auth.py
---------------
One-time migration script to add the new authentication columns to an
existing `users` table that was created before the invite-code / approval
system was introduced.

Run once after pulling this update:

    cd linkedin-backend
    source venv/bin/activate
    python migrate_auth.py
"""

from app.database import engine
from sqlalchemy import text

MIGRATIONS = [
    # New auth columns — all have safe defaults so existing rows remain valid.
    # Existing users get is_approved=TRUE so they can still log in after upgrade.
    (
        "is_active column",
        "ALTER TABLE users ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE",
    ),
    (
        "is_approved column (existing users auto-approved)",
        "ALTER TABLE users ADD COLUMN is_approved BOOLEAN NOT NULL DEFAULT TRUE",
    ),
    (
        "is_admin column",
        "ALTER TABLE users ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT FALSE",
    ),
    (
        "created_at column",
        "ALTER TABLE users ADD COLUMN created_at TIMESTAMP DEFAULT NOW()",
    ),
]

with engine.connect() as conn:
    for description, sql in MIGRATIONS:
        try:
            conn.execute(text(sql))
            conn.commit()
            print(f"  ✓  {description}")
        except Exception as exc:
            conn.rollback()
            # Column already exists → safe to ignore
            print(f"  –  {description}: {exc}")

print("\nMigration complete.")
print(
    "IMPORTANT: New registrations will default to is_approved=FALSE.\n"
    "To mark any user as admin, run:\n"
    "  UPDATE users SET is_admin=TRUE WHERE email='your@email.com';"
)
