"""SQLite storage layer for Relay."""
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "relay.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day INTEGER NOT NULL,
    role TEXT NOT NULL,               -- 'user' | 'assistant'
    content TEXT NOT NULL,
    ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS problems (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    detail TEXT DEFAULT '',
    status TEXT DEFAULT 'active',     -- 'active' | 'resolved'
    created_day INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS roadmaps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day INTEGER NOT NULL,             -- the day this roadmap is FOR
    problem_id INTEGER,
    goal TEXT NOT NULL,
    techniques TEXT DEFAULT '',
    topics_to_avoid TEXT DEFAULT '',
    success_signal TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS memory_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tier TEXT NOT NULL,               -- 'short_term' | 'archive'
    kind TEXT NOT NULL,               -- 'problem' | 'roadmap_position' | 'user_words' | 'safety_flag' | 'session_moment'
    content TEXT NOT NULL,
    active INTEGER DEFAULT 1,
    created_day INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day INTEGER NOT NULL,
    kind TEXT NOT NULL,               -- 'brief' | 'coverage'
    content TEXT NOT NULL,            -- JSON string
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def _conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init():
    with _conn() as c:
        c.executescript(SCHEMA)
        c.execute("INSERT OR IGNORE INTO state(key, value) VALUES ('day', '0')")
        c.execute("INSERT OR IGNORE INTO state(key, value) VALUES ('phase', 'chat')")  # chat | review


def _now():
    return datetime.utcnow().isoformat(timespec="seconds")


# ---- state ----
def get_state(key):
    with _conn() as c:
        row = c.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
        return row["value"] if row else None


def set_state(key, value):
    with _conn() as c:
        c.execute("INSERT OR REPLACE INTO state(key, value) VALUES (?, ?)", (key, str(value)))


# ---- messages ----
def add_message(day, role, content):
    with _conn() as c:
        c.execute("INSERT INTO messages(day, role, content, ts) VALUES (?,?,?,?)",
                  (day, role, content, _now()))


def get_transcript(day=None):
    with _conn() as c:
        if day is None:
            rows = c.execute("SELECT * FROM messages ORDER BY id").fetchall()
        else:
            rows = c.execute("SELECT * FROM messages WHERE day=? ORDER BY id", (day,)).fetchall()
        return [dict(r) for r in rows]


# ---- problems ----
def add_problem(title, detail, day):
    with _conn() as c:
        cur = c.execute("INSERT INTO problems(title, detail, created_day) VALUES (?,?,?)",
                        (title, detail, day))
        return cur.lastrowid


def list_problems():
    with _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM problems ORDER BY id").fetchall()]


# ---- roadmaps ----
def add_roadmap(day, problem_id, goal, techniques, topics_to_avoid, success_signal, notes):
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO roadmaps(day, problem_id, goal, techniques, topics_to_avoid, success_signal, notes, created_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (day, problem_id, goal, techniques, topics_to_avoid, success_signal, notes, _now()))
        return cur.lastrowid


def active_roadmap(day):
    with _conn() as c:
        row = c.execute("SELECT * FROM roadmaps WHERE day=? ORDER BY id DESC LIMIT 1", (day,)).fetchone()
        return dict(row) if row else None


def list_roadmaps():
    with _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM roadmaps ORDER BY id").fetchall()]


# ---- memory ----
def add_memory(tier, kind, content, day):
    with _conn() as c:
        c.execute("INSERT INTO memory_items(tier, kind, content, created_day, created_at) VALUES (?,?,?,?,?)",
                  (tier, kind, content, day, _now()))


def list_memory(short_term_only=False):
    with _conn() as c:
        if short_term_only:
            rows = c.execute(
                "SELECT * FROM memory_items WHERE active=1 AND tier='short_term' ORDER BY id").fetchall()
        else:
            rows = c.execute("SELECT * FROM memory_items ORDER BY id").fetchall()
        return [dict(r) for r in rows]


def forget_memory(item_id):
    with _conn() as c:
        c.execute("UPDATE memory_items SET active=0 WHERE id=?", (item_id,))


# ---- reports ----
def add_report(day, kind, content):
    with _conn() as c:
        c.execute("INSERT INTO reports(day, kind, content, created_at) VALUES (?,?,?,?)",
                  (day, kind, content, _now()))


def list_reports():
    with _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM reports ORDER BY id DESC").fetchall()]
