"""SQLite database for tracking processed conversations and candidate cards."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "anki_cards.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = get_connection()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS processed_conversations (
            conversation_id TEXT PRIMARY KEY,
            title TEXT,
            processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS candidate_cards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            front TEXT NOT NULL,
            back TEXT NOT NULL,
            tags TEXT DEFAULT '',
            source_quote TEXT DEFAULT '',
            conversation_title TEXT DEFAULT '',
            conversation_id TEXT DEFAULT '',
            status TEXT DEFAULT 'pending'
                CHECK (status IN ('pending', 'approved', 'rejected', 'edited')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            reviewed_at TIMESTAMP
        );
    """)
    conn.commit()
    conn.close()


def get_processed_ids() -> set[str]:
    conn = get_connection()
    rows = conn.execute("SELECT conversation_id FROM processed_conversations").fetchall()
    conn.close()
    return {row["conversation_id"] for row in rows}


def mark_conversations_processed(conversation_ids: list[str], titles: list[str]):
    conn = get_connection()
    conn.executemany(
        "INSERT OR IGNORE INTO processed_conversations (conversation_id, title) VALUES (?, ?)",
        zip(conversation_ids, titles),
    )
    conn.commit()
    conn.close()


def insert_candidate_cards(cards: list[dict]):
    conn = get_connection()
    conn.executemany(
        """INSERT INTO candidate_cards (front, back, tags, source_quote, conversation_title, conversation_id)
           VALUES (:front, :back, :tags, :source_quote, :conversation_title, :conversation_id)""",
        cards,
    )
    conn.commit()
    conn.close()


def get_pending_cards() -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM candidate_cards WHERE status = 'pending' ORDER BY created_at"
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def update_card_status(card_id: int, status: str, front: str | None = None, back: str | None = None):
    conn = get_connection()
    if front is not None and back is not None:
        conn.execute(
            "UPDATE candidate_cards SET status = ?, front = ?, back = ?, reviewed_at = CURRENT_TIMESTAMP WHERE id = ?",
            (status, front, back, card_id),
        )
    else:
        conn.execute(
            "UPDATE candidate_cards SET status = ?, reviewed_at = CURRENT_TIMESTAMP WHERE id = ?",
            (status, card_id),
        )
    conn.commit()
    conn.close()


def get_approved_cards() -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM candidate_cards WHERE status IN ('approved', 'edited') ORDER BY created_at"
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_card_stats() -> dict:
    conn = get_connection()
    row = conn.execute("""
        SELECT
            COUNT(*) as total,
            SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) as pending,
            SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) as approved,
            SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) as rejected,
            SUM(CASE WHEN status = 'edited' THEN 1 ELSE 0 END) as edited
        FROM candidate_cards
    """).fetchone()
    conn.close()
    return dict(row)
