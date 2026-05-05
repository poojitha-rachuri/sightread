"""Per-child progress store. Exposed to Gemma 4 as native function-calling tools."""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "sightread.db"


def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
    return c


def init_db() -> None:
    with _conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS child (
                id          INTEGER PRIMARY KEY,
                name        TEXT NOT NULL,
                language    TEXT NOT NULL DEFAULT 'en',
                created_at  REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS attempt (
                id           INTEGER PRIMARY KEY,
                child_id     INTEGER NOT NULL REFERENCES child(id),
                ts           REAL NOT NULL,
                expected     TEXT NOT NULL,
                heard        TEXT,
                correct      INTEGER NOT NULL,
                phoneme_tag  TEXT,
                book_id      TEXT,
                line_idx     INTEGER
            );
            CREATE INDEX IF NOT EXISTS attempt_child_ts ON attempt(child_id, ts);
            """
        )


# ---- Tool implementations (called when Gemma emits a function call) ----

def log_attempt(
    child_id: int,
    expected: str,
    heard: str | None,
    correct: bool,
    phoneme_tag: str | None = None,
    book_id: str | None = None,
    line_idx: int | None = None,
) -> dict[str, Any]:
    """Record one word/phrase attempt. Returns the inserted row id."""
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO attempt(child_id, ts, expected, heard, correct, phoneme_tag, book_id, line_idx)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (child_id, time.time(), expected, heard, int(correct), phoneme_tag, book_id, line_idx),
        )
        return {"attempt_id": cur.lastrowid}


def fetch_drill_words(child_id: int, limit: int = 5) -> dict[str, Any]:
    """Return words the child has missed most often recently — for picking next passage."""
    with _conn() as c:
        rows = c.execute(
            """
            SELECT expected, COUNT(*) AS misses
            FROM attempt
            WHERE child_id=? AND correct=0 AND ts > ?
            GROUP BY expected
            ORDER BY misses DESC, ts DESC
            LIMIT ?
            """,
            (child_id, time.time() - 14 * 86400, limit),
        ).fetchall()
        return {"drill_words": [{"word": w, "misses": n} for w, n in rows]}


def get_or_create_child(name: str, language: str = "en") -> dict[str, Any]:
    with _conn() as c:
        row = c.execute("SELECT id FROM child WHERE name=?", (name,)).fetchone()
        if row:
            return {"child_id": row[0], "created": False}
        cur = c.execute(
            "INSERT INTO child(name, language, created_at) VALUES (?,?,?)",
            (name, language, time.time()),
        )
        return {"child_id": cur.lastrowid, "created": True}


def session_summary(child_id: int, since_minutes: int = 60) -> dict[str, Any]:
    """For the parent dashboard."""
    with _conn() as c:
        rows = c.execute(
            "SELECT correct, phoneme_tag, expected FROM attempt"
            " WHERE child_id=? AND ts > ?",
            (child_id, time.time() - since_minutes * 60),
        ).fetchall()
    total = len(rows)
    correct = sum(1 for r in rows if r[0])
    phoneme_misses: dict[str, int] = {}
    word_misses: dict[str, int] = {}
    for ok, tag, word in rows:
        if not ok:
            if tag:
                phoneme_misses[tag] = phoneme_misses.get(tag, 0) + 1
            word_misses[word] = word_misses.get(word, 0) + 1
    return {
        "total": total,
        "correct": correct,
        "accuracy": (correct / total) if total else 0.0,
        "phoneme_misses": phoneme_misses,
        "word_misses": word_misses,
    }


# ---- Tool schema for Gemma 4 native function calling ----

TOOL_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "log_attempt",
            "description": "Record a single word or phrase the child just attempted. Call this every time you finish judging a word.",
            "parameters": {
                "type": "object",
                "properties": {
                    "child_id": {"type": "integer"},
                    "expected": {"type": "string", "description": "The word as printed."},
                    "heard": {"type": "string", "description": "What the child actually said, or null if silent."},
                    "correct": {"type": "boolean"},
                    "phoneme_tag": {
                        "type": "string",
                        "description": "Short phoneme/grapheme class describing the slip, e.g. 'short_a', 'th_voiced', 'silent_e'. Null if correct.",
                    },
                    "book_id": {"type": "string"},
                    "line_idx": {"type": "integer"},
                },
                "required": ["child_id", "expected", "correct"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_drill_words",
            "description": "Return words this child has missed most recently. Call before suggesting which passage to read next.",
            "parameters": {
                "type": "object",
                "properties": {
                    "child_id": {"type": "integer"},
                    "limit": {"type": "integer"},
                },
                "required": ["child_id"],
            },
        },
    },
]

DISPATCH = {
    "log_attempt": log_attempt,
    "fetch_drill_words": fetch_drill_words,
}


def dispatch(name: str, arguments: dict[str, Any] | str) -> dict[str, Any]:
    if isinstance(arguments, str):
        arguments = json.loads(arguments)
    fn = DISPATCH.get(name)
    if fn is None:
        return {"error": f"unknown tool {name}"}
    return fn(**arguments)
