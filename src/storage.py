"""SQLite state store for deduplicating discovered events."""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def make_item_id(url: str, title: str = "") -> str:
    """Create a deterministic ID for a discovered event."""
    key = url.strip() or title.strip()
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


class SeenStore:
    """Persists seen event IDs so duplicate notifications are avoided."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS seen_events (
                    item_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    url TEXT NOT NULL,
                    source_name TEXT NOT NULL,
                    discovered_at TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT '추첨',
                    deadline TEXT NOT NULL DEFAULT '',
                    answer_hint TEXT NOT NULL DEFAULT ''
                )
                """
            )
            existing_cols = {
                row[1] for row in conn.execute("PRAGMA table_info(seen_events)").fetchall()
            }
            if "category" not in existing_cols:
                conn.execute("ALTER TABLE seen_events ADD COLUMN category TEXT NOT NULL DEFAULT '추첨'")
            if "deadline" not in existing_cols:
                conn.execute("ALTER TABLE seen_events ADD COLUMN deadline TEXT NOT NULL DEFAULT ''")
            if "answer_hint" not in existing_cols:
                conn.execute("ALTER TABLE seen_events ADD COLUMN answer_hint TEXT NOT NULL DEFAULT ''")
            conn.commit()

    def is_seen(self, item_id: str) -> bool:
        """Return True if the event ID has already been recorded."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM seen_events WHERE item_id = ?",
                (item_id,),
            ).fetchone()
            return row is not None

    def mark_seen(
        self,
        item_id: str,
        title: str,
        url: str,
        source_name: str,
        category: str = "추첨",
        deadline: str = "",
        answer_hint: str = "",
    ) -> None:
        """Record an event ID as seen."""
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO seen_events
                    (item_id, title, url, source_name, discovered_at, category, deadline, answer_hint)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (item_id, title, url, source_name, now, category, deadline, answer_hint),
            )
            conn.commit()

    def list_events(self, limit: int = 500) -> list[dict[str, str]]:
        """Return stored events ordered by newest first."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT item_id, title, url, source_name, discovered_at, category, deadline, answer_hint
                FROM seen_events
                ORDER BY discovered_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {
                "id": r[0],
                "title": r[1],
                "url": r[2],
                "source": r[3],
                "discovered_at": r[4],
                "category": r[5] or "추첨",
                "deadline": r[6] or "",
                "answer_hint": r[7] or "",
            }
            for r in rows
        ]
