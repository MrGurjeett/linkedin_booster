import sqlite3

DB_NAME = "activity.db"

def get_connection():
    return sqlite3.connect(DB_NAME)

def init_db():
    conn = get_connection()
    conn.execute(
        '''
        CREATE TABLE IF NOT EXISTS actions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT,
            target TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        '''
    )
    conn.execute(
        '''
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        '''
    )
    conn.execute(
        '''
        CREATE TABLE IF NOT EXISTS visited_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            profile_url TEXT UNIQUE,
            visited_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        '''
    )
    conn.execute(
        '''
        CREATE TABLE IF NOT EXISTS commented_posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_identifier TEXT UNIQUE,
            comment_text TEXT,
            commented_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        '''
    )
    conn.execute(
        '''
        CREATE TABLE IF NOT EXISTS connections_sent (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            profile_url TEXT UNIQUE,
            sent_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        '''
    )
    conn.commit()
    conn.close()

def log_action(action_type, target):
    conn = get_connection()
    conn.execute("INSERT INTO actions (type, target) VALUES (?, ?)", (action_type, target))
    conn.commit()
    conn.close()

def log_post(content):
    conn = get_connection()
    conn.execute("INSERT INTO posts (content) VALUES (?)", (content,))
    conn.commit()
    conn.close()

def log_profile_visit(profile_url):
    conn = get_connection()
    try:
        conn.execute("INSERT OR IGNORE INTO visited_profiles (profile_url) VALUES (?)", (profile_url,))
        conn.commit()
    finally:
        conn.close()

def is_profile_visited(profile_url):
    conn = get_connection()
    cursor = conn.execute("SELECT 1 FROM visited_profiles WHERE profile_url = ?", (profile_url,))
    result = cursor.fetchone()
    conn.close()
    return result is not None

def log_commented_post(post_identifier, comment_text):
    conn = get_connection()
    try:
        conn.execute("INSERT OR IGNORE INTO commented_posts (post_identifier, comment_text) VALUES (?, ?)", (post_identifier, comment_text))
        conn.commit()
    finally:
        conn.close()

def is_post_commented(post_identifier):
    conn = get_connection()
    cursor = conn.execute("SELECT 1 FROM commented_posts WHERE post_identifier = ?", (post_identifier,))
    result = cursor.fetchone()
    conn.close()
    return result is not None

def log_connection_sent(profile_url):
    conn = get_connection()
    try:
        conn.execute("INSERT OR IGNORE INTO connections_sent (profile_url) VALUES (?)", (profile_url,))
        conn.commit()
    finally:
        conn.close()

def is_connection_sent(profile_url):
    conn = get_connection()
    cursor = conn.execute("SELECT 1 FROM connections_sent WHERE profile_url = ?", (profile_url,))
    result = cursor.fetchone()
    conn.close()
    return result is not None

def get_recent_posts(limit=5):
    conn = get_connection()
    cursor = conn.execute("SELECT content, created_at FROM posts ORDER BY created_at DESC LIMIT ?", (limit,))
    posts = cursor.fetchall()
    conn.close()
    return posts

def get_today_action_count(action_type):
    conn = get_connection()
    cursor = conn.execute(
        "SELECT COUNT(*) FROM actions WHERE type = ? AND DATE(timestamp) = DATE('now')",
        (action_type,)
    )
    count = cursor.fetchone()[0]
    conn.close()
    return count

if __name__ == "__main__":
    init_db()
    print("Database initialized")