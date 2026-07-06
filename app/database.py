"""
app/database.py

Plain sqlite3 (Python standard library) — no ORM. Two tables:

  users          — id, username, email, password_hash, created_at
  library_items  — one row per (user, content_type, content_id): whether
                    it's on the wishlist or marked watched, plus progress
                    (episodes_watched/total_episodes for TV & anime,
                    hours_watched for movies).

Kept intentionally dependency-free (no Flask-SQLAlchemy / Flask-Login)
since this sandbox couldn't reach PyPI for new packages — but it's also a
perfectly legitimate way to build this: raw SQL + Flask's built-in
`session` for auth, no ORM overhead for a schema this small.
"""

import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).resolve().parent.parent / "instance" / "luma.db"


def get_connection():
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS library_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            content_type TEXT NOT NULL,       -- 'movie' | 'tv' | 'anime'
            content_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            poster TEXT,
            status TEXT NOT NULL DEFAULT 'wishlist',  -- 'wishlist' | 'watched'
            episodes_watched INTEGER DEFAULT 0,
            total_episodes INTEGER,
            hours_watched REAL DEFAULT 0,
            added_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(user_id, content_type, content_id)
        );
        """
    )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def create_user(username, email, password_hash):
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (username, email, password_hash, datetime.utcnow().isoformat()),
        )
        conn.commit()
        return True, None
    except sqlite3.IntegrityError as e:
        msg = "Username already taken" if "username" in str(e) else "Email already registered"
        return False, msg
    finally:
        conn.close()


def get_user_by_username(username):
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_by_id(user_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


# ---------------------------------------------------------------------------
# Library (wishlist / watched)
# ---------------------------------------------------------------------------

def get_library_item(user_id, content_type, content_id):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM library_items WHERE user_id=? AND content_type=? AND content_id=?",
        (user_id, content_type, content_id),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def upsert_library_item(user_id, content_type, content_id, title, poster,
                         status=None, episodes_watched=None, total_episodes=None,
                         hours_watched=None):
    """Creates the row if it doesn't exist, otherwise updates only the
    fields that were passed in (None means 'leave unchanged')."""
    existing = get_library_item(user_id, content_type, content_id)
    now = datetime.utcnow().isoformat()
    conn = get_connection()

    if existing is None:
        conn.execute(
            """INSERT INTO library_items
               (user_id, content_type, content_id, title, poster, status,
                episodes_watched, total_episodes, hours_watched, added_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id, content_type, content_id, title, poster,
                status or "wishlist",
                episodes_watched or 0,
                total_episodes,
                hours_watched or 0,
                now, now,
            ),
        )
    else:
        conn.execute(
            """UPDATE library_items SET
                status = COALESCE(?, status),
                episodes_watched = COALESCE(?, episodes_watched),
                total_episodes = COALESCE(?, total_episodes),
                hours_watched = COALESCE(?, hours_watched),
                updated_at = ?
               WHERE id = ?""",
            (status, episodes_watched, total_episodes, hours_watched, now, existing["id"]),
        )

    conn.commit()
    conn.close()


def remove_library_item(user_id, content_type, content_id):
    conn = get_connection()
    conn.execute(
        "DELETE FROM library_items WHERE user_id=? AND content_type=? AND content_id=?",
        (user_id, content_type, content_id),
    )
    conn.commit()
    conn.close()


def get_user_library(user_id, status=None):
    conn = get_connection()
    if status:
        rows = conn.execute(
            "SELECT * FROM library_items WHERE user_id=? AND status=? ORDER BY updated_at DESC",
            (user_id, status),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM library_items WHERE user_id=? ORDER BY updated_at DESC",
            (user_id,),
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_user_stats(user_id):
    conn = get_connection()
    row = conn.execute(
        """SELECT
             COALESCE(SUM(CASE WHEN status='watched' THEN 1 ELSE 0 END), 0) AS total_watched,
             COALESCE(SUM(CASE WHEN status='wishlist' THEN 1 ELSE 0 END), 0) AS total_wishlist,
             COALESCE(SUM(hours_watched), 0) AS total_hours,
             COALESCE(SUM(episodes_watched), 0) AS total_episodes_watched
           FROM library_items WHERE user_id=?""",
        (user_id,),
    ).fetchone()
    conn.close()
    return dict(row) if row else {
        "total_watched": 0, "total_wishlist": 0, "total_hours": 0, "total_episodes_watched": 0
    }
