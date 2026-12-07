import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional


class TelemetryStorage:
    """SQLite persistence layer for parsed network telemetry runs."""

    def __init__(self, db_path: str = "data/telemetry.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS telemetry_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    command TEXT NOT NULL,
                    target TEXT NOT NULL,
                    status TEXT NOT NULL,
                    latency_ms REAL NOT NULL,
                    raw_input TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )

    def save_run(
        self,
        timestamp: str,
        command: str,
        target: str,
        status: str,
        latency_ms: float,
        raw_input: str,
        payload: Dict[str, Any],
    ) -> int:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO telemetry_runs (
                    timestamp, command, target, status, latency_ms, raw_input, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    timestamp,
                    command,
                    target,
                    status,
                    latency_ms,
                    raw_input,
                    json.dumps(payload),
                ),
            )
            return int(cursor.lastrowid)

    def list_runs(self, filter_text: str = "") -> List[Dict[str, Any]]:
        query = filter_text.strip()
        with self._connect() as conn:
            if not query:
                rows = conn.execute(
                    "SELECT * FROM telemetry_runs ORDER BY id DESC"
                ).fetchall()
            else:
                pattern = f"%{query}%"
                rows = conn.execute(
                    """
                    SELECT * FROM telemetry_runs
                    WHERE command LIKE ? OR target LIKE ? OR payload_json LIKE ?
                    ORDER BY id DESC
                    """,
                    (pattern, pattern, pattern),
                ).fetchall()

        return [
            {
                "id": row["id"],
                "timestamp": row["timestamp"],
                "command": row["command"],
                "target": row["target"],
                "status": row["status"],
                "latency_ms": row["latency_ms"],
                "raw_input": row["raw_input"],
                "payload": json.loads(row["payload_json"]),
            }
            for row in rows
        ]

    def get_run(self, run_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM telemetry_runs WHERE id = ?", (run_id,)
            ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "timestamp": row["timestamp"],
            "command": row["command"],
            "target": row["target"],
            "status": row["status"],
            "latency_ms": row["latency_ms"],
            "raw_input": row["raw_input"],
            "payload": json.loads(row["payload_json"]),
        }
