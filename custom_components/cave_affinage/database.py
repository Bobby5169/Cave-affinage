from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
from typing import Any


class CaveDatabase:
    """Gestionnaire SQLite pour les pièces en séchage et l'historique T°/HR."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path

    def init_db(self) -> None:
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS curing_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    charcuterie_type TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    initial_weight_g REAL NOT NULL,
                    target_weight_g REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    notes TEXT DEFAULT ''
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS weight_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_id INTEGER NOT NULL,
                    recorded_at TEXT NOT NULL,
                    weight_g REAL NOT NULL,
                    notes TEXT DEFAULT '',
                    FOREIGN KEY (item_id) REFERENCES curing_items(id) ON DELETE CASCADE
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS env_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recorded_at TEXT NOT NULL,
                    temperature REAL,
                    humidity REAL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_env_history_time ON env_history(recorded_at);"
            )
            conn.commit()

    def add_item(
        self,
        name: str,
        charcuterie_type: str,
        initial_weight_g: float,
        target_weight_g: float,
        start_date: str | None = None,
        notes: str = "",
    ) -> int:
        start_iso = start_date or datetime.now(timezone.utc).isoformat()
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("PRAGMA foreign_keys = ON;")
            cur = conn.execute(
                """
                INSERT INTO curing_items
                    (name, charcuterie_type, start_date, initial_weight_g, target_weight_g, status, notes)
                VALUES (?, ?, ?, ?, ?, 'active', ?)
                """,
                (name, charcuterie_type, start_iso, initial_weight_g, target_weight_g, notes),
            )
            item_id = int(cur.lastrowid)
            conn.execute(
                """
                INSERT INTO weight_logs (item_id, recorded_at, weight_g, notes)
                VALUES (?, ?, ?, 'Poids initial')
                """,
                (item_id, start_iso, initial_weight_g),
            )
            conn.commit()
            return item_id

    def add_weight_log(
        self, item_id: int, weight_g: float, notes: str = "", recorded_at: str | None = None
    ) -> None:
        ts = recorded_at or datetime.now(timezone.utc).isoformat()
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute(
                """
                INSERT INTO weight_logs (item_id, recorded_at, weight_g, notes)
                VALUES (?, ?, ?, ?)
                """,
                (item_id, ts, weight_g, notes),
            )
            conn.commit()

    def set_item_status(self, item_id: int, status: str) -> None:
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                "UPDATE curing_items SET status = ? WHERE id = ?",
                (status, item_id),
            )
            conn.commit()

    def get_items_with_metrics(self, only_active: bool = True) -> list[dict[str, Any]]:
        query = "SELECT * FROM curing_items"
        if only_active:
            query += " WHERE status = 'active'"
        query += " ORDER BY id DESC"

        with sqlite3.connect(self._db_path) as conn:
            conn.row_factory = sqlite3.Row
            items = [dict(row) for row in conn.execute(query).fetchall()]

            for item in items:
                last_log = conn.execute(
                    """
                    SELECT weight_g, recorded_at FROM weight_logs
                    WHERE item_id = ?
                    ORDER BY recorded_at DESC, id DESC LIMIT 1
                    """,
                    (item["id"],),
                ).fetchone()

                current_w = (
                    float(last_log["weight_g"]) if last_log else float(item["initial_weight_g"])
                )
                init_w = float(item["initial_weight_g"])
                target_w = float(item["target_weight_g"])

                loss_pct = ((init_w - current_w) / init_w * 100.0) if init_w > 0 else 0.0
                total_to_lose = init_w - target_w
                current_lost = init_w - current_w
                goal_pct = (current_lost / total_to_lose * 100.0) if total_to_lose > 0 else 0.0

                item["current_weight_g"] = round(current_w, 1)
                item["last_weighed_at"] = (
                    last_log["recorded_at"] if last_log else item["start_date"]
                )
                item["loss_pct"] = round(loss_pct, 2)
                item["goal_progress_pct"] = round(max(0.0, min(goal_pct, 150.0)), 1)

        return items

    def record_env(self, temperature: float | None, humidity: float | None) -> None:
        ts = datetime.now(timezone.utc).isoformat()
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                "INSERT INTO env_history (recorded_at, temperature, humidity) VALUES (?, ?, ?)",
                (ts, temperature, humidity),
            )
            conn.commit()

    def get_env_stats_24h(self) -> dict[str, float | None]:
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
        with sqlite3.connect(self._db_path) as conn:
            row = conn.execute(
                """
                SELECT
                    AVG(temperature), MIN(temperature), MAX(temperature),
                    AVG(humidity), MIN(humidity), MAX(humidity)
                FROM env_history
                WHERE recorded_at >= ?
                """,
                (cutoff,),
            ).fetchone()
        if not row:
            return {}
        return {
            "temp_avg_24h": round(row[0], 2) if row[0] is not None else None,
            "temp_min_24h": round(row[1], 2) if row[1] is not None else None,
            "temp_max_24h": round(row[2], 2) if row[2] is not None else None,
            "hum_avg_24h": round(row[3], 1) if row[3] is not None else None,
            "hum_min_24h": round(row[4], 1) if row[4] is not None else None,
            "hum_max_24h": round(row[5], 1) if row[5] is not None else None,
        }

    def purge_old_env_history(self, retention_days: int) -> int:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()
        with sqlite3.connect(self._db_path) as conn:
            cur = conn.execute("DELETE FROM env_history WHERE recorded_at < ?", (cutoff,))
            conn.commit()
            return cur.rowcount
