"""SQLite storage — persist normalized records with retention policy."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import aiosqlite
from loguru import logger

from .normalizer import NormalizedRecord

# SQL schema
CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS scrape_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    source_id TEXT NOT NULL,
    category TEXT NOT NULL,
    data TEXT NOT NULL,
    metadata TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

CREATE_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_category ON scrape_data(category);",
    "CREATE INDEX IF NOT EXISTS idx_source_id ON scrape_data(source_id);",
    "CREATE INDEX IF NOT EXISTS idx_timestamp ON scrape_data(timestamp);",
    "CREATE INDEX IF NOT EXISTS idx_category_timestamp ON scrape_data(category, timestamp);",
]

INSERT_RECORD = """
INSERT INTO scrape_data (timestamp, source_id, category, data, metadata)
VALUES (?, ?, ?, ?, ?);
"""

SELECT_LATEST_BY_CATEGORY = """
SELECT timestamp, source_id, category, data, metadata
FROM scrape_data
WHERE category = ?
ORDER BY timestamp DESC
LIMIT ?;
"""

SELECT_LATEST_BY_SOURCE = """
SELECT timestamp, source_id, category, data, metadata
FROM scrape_data
WHERE source_id = ?
ORDER BY timestamp DESC
LIMIT ?;
"""

SELECT_LATEST_ALL = """
SELECT DISTINCT source_id,
    FIRST_VALUE(timestamp) OVER (PARTITION BY source_id ORDER BY timestamp DESC) as timestamp,
    FIRST_VALUE(category) OVER (PARTITION BY source_id ORDER BY timestamp DESC) as category,
    FIRST_VALUE(data) OVER (PARTITION BY source_id ORDER BY timestamp DESC) as data,
    FIRST_VALUE(metadata) OVER (PARTITION BY source_id ORDER BY timestamp DESC) as metadata
FROM scrape_data;
"""

DELETE_OLD = """
DELETE FROM scrape_data WHERE timestamp < ?;
"""


class Storage:
    """Async SQLite storage for normalized scrape data."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._db: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        """Open database connection and ensure schema exists."""
        self._db = await aiosqlite.connect(str(self.db_path))
        await self._db.execute(CREATE_TABLE)
        for idx_sql in CREATE_INDEXES:
            await self._db.execute(idx_sql)
        await self._db.commit()
        logger.info(f"Storage connected: {self.db_path}")

    async def close(self) -> None:
        """Close database connection."""
        if self._db:
            await self._db.close()
            self._db = None

    async def _ensure_connected(self) -> aiosqlite.Connection:
        if self._db is None:
            await self.connect()
        return self._db  # type: ignore

    async def save(self, record: NormalizedRecord) -> int:
        """Save a single normalized record. Returns the row ID."""
        db = await self._ensure_connected()
        cursor = await db.execute(
            INSERT_RECORD,
            (
                record.timestamp,
                record.source_id,
                record.category,
                json.dumps(record.data),
                record.metadata.model_dump_json(),
            ),
        )
        await db.commit()
        row_id = cursor.lastrowid or 0
        logger.debug(f"Saved record #{row_id}: {record.source_id} [{record.category}]")
        return row_id

    async def save_batch(self, records: list[NormalizedRecord]) -> int:
        """Save multiple records in a single transaction. Returns count saved."""
        db = await self._ensure_connected()
        rows = [
            (
                r.timestamp,
                r.source_id,
                r.category,
                json.dumps(r.data),
                r.metadata.model_dump_json(),
            )
            for r in records
        ]
        await db.executemany(INSERT_RECORD, rows)
        await db.commit()
        logger.info(f"Saved batch of {len(rows)} records")
        return len(rows)

    async def get_latest_by_category(self, category: str, limit: int = 1) -> list[dict[str, Any]]:
        """Get the most recent records for a category."""
        db = await self._ensure_connected()
        cursor = await db.execute(SELECT_LATEST_BY_CATEGORY, (category, limit))
        rows = await cursor.fetchall()
        return [self._row_to_dict(row) for row in rows]

    async def get_latest_by_source(self, source_id: str, limit: int = 1) -> list[dict[str, Any]]:
        """Get the most recent records for a specific source."""
        db = await self._ensure_connected()
        cursor = await db.execute(SELECT_LATEST_BY_SOURCE, (source_id, limit))
        rows = await cursor.fetchall()
        return [self._row_to_dict(row) for row in rows]

    async def get_latest_snapshot(self) -> dict[str, dict[str, Any]]:
        """Get the latest record from each source. Returns {source_id: record}."""
        db = await self._ensure_connected()
        cursor = await db.execute(SELECT_LATEST_ALL)
        rows = await cursor.fetchall()
        return {row[0]: self._row_to_dict(row) for row in rows}

    async def cleanup(self, retention_days: int = 30) -> int:
        """Delete records older than retention_days. Returns count deleted."""
        db = await self._ensure_connected()
        cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()
        cursor = await db.execute(DELETE_OLD, (cutoff,))
        await db.commit()
        deleted = cursor.rowcount
        if deleted:
            logger.info(f"Cleaned up {deleted} records older than {retention_days} days")
        return deleted

    async def count(self, category: str | None = None) -> int:
        """Count total records, optionally filtered by category."""
        db = await self._ensure_connected()
        if category:
            cursor = await db.execute(
                "SELECT COUNT(*) FROM scrape_data WHERE category = ?", (category,)
            )
        else:
            cursor = await db.execute("SELECT COUNT(*) FROM scrape_data")
        row = await cursor.fetchone()
        return row[0] if row else 0

    @staticmethod
    def _row_to_dict(row: tuple) -> dict[str, Any]:
        """Convert a database row tuple to a dictionary."""
        return {
            "timestamp": row[0],
            "source_id": row[1],
            "category": row[2],
            "data": json.loads(row[3]),
            "metadata": json.loads(row[4]),
        }
