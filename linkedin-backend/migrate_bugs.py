from app.database import engine
from sqlalchemy import text

with engine.connect() as conn:
    # Add task_id column to campaigns if missing
    try:
        conn.execute(text("ALTER TABLE campaigns ADD COLUMN task_id VARCHAR"))
        conn.commit()
        print("Added task_id column to campaigns")
    except Exception as e:
        conn.rollback()
        print(f"task_id column: {e}")

    # Create accounts table if missing
    try:
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS accounts ("
            "id SERIAL PRIMARY KEY, "
            "email VARCHAR UNIQUE NOT NULL, "
            "status VARCHAR DEFAULT 'active', "
            "daily_limit INTEGER DEFAULT 100, "
            "created_at TIMESTAMP DEFAULT NOW())"
        ))
        conn.commit()
        print("Created accounts table")
    except Exception as e:
        conn.rollback()
        print(f"accounts table: {e}")

    # Create settings table if missing
    try:
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS settings ("
            "id SERIAL PRIMARY KEY, "
            "key VARCHAR UNIQUE NOT NULL, "
            "value VARCHAR NOT NULL)"
        ))
        conn.commit()
        print("Created settings table")
    except Exception as e:
        conn.rollback()
        print(f"settings table: {e}")

print("Migration complete")
