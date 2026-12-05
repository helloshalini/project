import sqlite3
from datetime import datetime

DB_PATH = "exam_buddy.db"


def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            taken_at TEXT,
            topic TEXT,
            percent REAL
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            attempt_id INTEGER,
            qtype TEXT,
            question TEXT,
            student_answer TEXT,
            correct_answer TEXT,
            score REAL,
            max_score REAL,
            feedback TEXT,
            source TEXT
        )""")


def save_attempt(topic, rows):
    """rows: list of dicts (qtype, question, student_answer, correct_answer,
    score, max_score, feedback, source). Returns the attempt id."""
    percent = sum(r["score"] / r["max_score"] for r in rows) / len(rows) * 100
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO attempts (taken_at, topic, percent) VALUES (?, ?, ?)",
            (datetime.now().strftime("%Y-%m-%d %H:%M"), topic, percent),
        )
        attempt_id = cur.lastrowid
        for r in rows:
            c.execute(
                """INSERT INTO answers (attempt_id, qtype, question, student_answer,
                   correct_answer, score, max_score, feedback, source)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (attempt_id, r["qtype"], r["question"], r["student_answer"],
                 r["correct_answer"], r["score"], r["max_score"],
                 r["feedback"], r["source"]),
            )
    return attempt_id


def get_attempts():
    with _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM attempts ORDER BY id")]


def get_attempt_answers(attempt_id):
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM answers WHERE attempt_id = ? ORDER BY id", (attempt_id,)
        )
        return [dict(r) for r in rows]


def weak_sources(limit: int = 5):
    """Sources (file, page) with the lowest average score, worst first."""
    with _conn() as c:
        rows = c.execute(
            """SELECT source,
                      AVG(score * 1.0 / max_score) * 100 AS pct,
                      COUNT(*) AS n
               FROM answers
               WHERE source != ''
               GROUP BY source
               ORDER BY pct ASC
               LIMIT ?""",
            (limit,),
        )
        return [dict(r) for r in rows]


def clear_history():
    with _conn() as c:
        c.execute("DELETE FROM answers")
        c.execute("DELETE FROM attempts")