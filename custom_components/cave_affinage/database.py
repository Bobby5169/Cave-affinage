from __future__ import annotations

from datetime import datetime, timezone
import sqlite3
from typing import Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class CaveDatabase:
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._conn: sqlite3.Connection | None = None

    def initialize(self) -> None:
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        cur = self._conn.cursor()

        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS curing_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                charcuterie_type TEXT NOT NULL,
                start_date TEXT NOT NULL,
                completed_at TEXT,
                duration_days REAL,
                initial_weight_g REAL NOT NULL,
                target_weight_g REAL NOT NULL,
                current_weight_g REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                prep_method TEXT DEFAULT '',
                salt_g REAL DEFAULT 0,
                spices TEXT DEFAULT '',
                smoked INTEGER DEFAULT 0,
                smoke_hours REAL DEFAULT 0,
                smoke_wood TEXT DEFAULT '',
                prep_notes TEXT DEFAULT '',
                rating REAL,
                evaluation_notes TEXT DEFAULT '',
                notes TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS weight_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL,
                recorded_at TEXT NOT NULL,
                weight_g REAL NOT NULL,
                notes TEXT DEFAULT '',
                FOREIGN KEY (item_id) REFERENCES curing_items(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS env_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recorded_at TEXT NOT NULL,
                temperature REAL,
                humidity REAL
            );
            """
        )
        self._conn.commit()

    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None

    def add_item(
        self,
        name: str,
        charcuterie_type: str,
        initial_weight_g: float,
        target_weight_g: float,
        start_date: str | None = None,
        preparation: dict[str, Any] | None = None,
        notes: str = "",
    ) -> int:
        assert self._conn is not None
        prep = preparation or {}
        started = start_date or _now_iso()
        smoked_int = 1 if prep.get("smoked") else 0
        smoke_hours = float(prep.get("smoke_hours", 0.0)) if smoked_int else 0.0
        smoke_wood = str(prep.get("smoke_wood", "")) if smoked_int else ""

        cur = self._conn.cursor()
        cur.execute(
            """
            INSERT INTO curing_items (
                name, charcuterie_type, start_date, initial_weight_g,
                target_weight_g, current_weight_g, status,
                prep_method, salt_g, spices, smoked, smoke_hours, smoke_wood, prep_notes, notes
            ) VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                charcuterie_type,
                started,
                initial_weight_g,
                target_weight_g,
                initial_weight_g,
                str(prep.get("method", "")),
                float(prep.get("salt_g", 0.0)),
                str(prep.get("spices", "")),
                smoked_int,
                smoke_hours,
                smoke_wood,
                str(prep.get("notes", "")),
                notes,
            ),
        )
        item_id = int(cur.lastrowid)
        cur.execute(
            "INSERT INTO weight_logs (item_id, recorded_at, weight_g, notes) VALUES (?, ?, ?, ?)",
            (item_id, started, initial_weight_g, "Poids initial"),
        )
        self._conn.commit()
        return item_id

    def log_weight(self, item_id: int, weight_g: float, notes: str = "") -> None:
        assert self._conn is not None
        now = _now_iso()
        cur = self._conn.cursor()
        cur.execute(
            "INSERT INTO weight_logs (item_id, recorded_at, weight_g, notes) VALUES (?, ?, ?, ?)",
            (item_id, now, weight_g, notes),
        )
        cur.execute(
            "UPDATE curing_items SET current_weight_g = ? WHERE id = ?",
            (weight_g, item_id),
        )
        self._conn.commit()

    def complete_item(
        self,
        item_id: int,
        status: str = "completed",
        rating: float | None = None,
        evaluation_notes: str = "",
    ) -> None:
        assert self._conn is not None
        now_dt = datetime.now(timezone.utc)
        cur = self._conn.cursor()
        row = cur.execute(
            "SELECT start_date FROM curing_items WHERE id = ?", (item_id,)
        ).fetchone()
        duration_days: float | None = None
        if row and row["start_date"]:
            try:
                start_dt = datetime.fromisoformat(row["start_date"].replace("Z", "+00:00"))
                if start_dt.tzinfo is None:
                    start_dt = start_dt.replace(tzinfo=timezone.utc)
                duration_days = round((now_dt - start_dt).total_seconds() / 86400.0, 1)
            except ValueError:
                duration_days = None

        cur.execute(
            """
            UPDATE curing_items
            SET status = ?, completed_at = ?, duration_days = ?, rating = ?, evaluation_notes = ?
            WHERE id = ?
            """,
            (status, now_dt.isoformat(), duration_days, rating, evaluation_notes, item_id),
        )
        self._conn.commit()

    def delete_item(self, item_id: int) -> None:
        assert self._conn is not None
        cur = self._conn.cursor()
        cur.execute("DELETE FROM weight_logs WHERE item_id = ?", (item_id,))
        cur.execute("DELETE FROM curing_items WHERE id = ?", (item_id,))
        self._conn.commit()

    def record_env(self, temperature: float | None, humidity: float | None) -> None:
        assert self._conn is not None
        cur = self._conn.cursor()
        cur.execute(
            "INSERT INTO env_history (recorded_at, temperature, humidity) VALUES (?, ?, ?)",
            (_now_iso(), temperature, humidity),
        )
        self._conn.commit()

    def purge_env_history(self, retention_days: int) -> None:
        assert self._conn is not None
        cutoff = datetime.now(timezone.utc).timestamp() - (retention_days * 86400)
        cutoff_iso = datetime.fromtimestamp(cutoff, tz=timezone.utc).isoformat()
        cur = self._conn.cursor()
        cur.execute("DELETE FROM env_history WHERE recorded_at < ?", (cutoff_iso,))
        self._conn.commit()

    @staticmethod
    def _serialize_item(row: sqlite3.Row) -> dict[str, Any]:
        init_w = float(row["initial_weight_g"])
        curr_w = float(row["current_weight_g"])
        target_w = float(row["target_weight_g"])
        loss_pct = round(((init_w - curr_w) / init_w) * 100, 1) if init_w > 0 else 0.0
        denom = init_w - target_w
        progress_pct = (
            round(max(0.0, min(100.0, ((init_w - curr_w) / denom) * 100)), 1)
            if denom > 0
            else 0.0
        )
        return {
            "id": row["id"],
            "name": row["name"],
            "charcuterie_type": row["charcuterie_type"],
            "start_date": row["start_date"],
            "completed_at": row["completed_at"],
            "duration_days": row["duration_days"],
            "initial_weight_g": init_w,
            "current_weight_g": curr_w,
            "target_weight_g": target_w,
            "loss_pct": loss_pct,
            "goal_progress_pct": progress_pct,
            "status": row["status"],
            "rating": row["rating"],
            "evaluation_notes": row["evaluation_notes"],
            "preparation": {
                "method": row["prep_method"],
                "salt_g": row["salt_g"],
                "spices": row["spices"],
                "smoked": bool(row["smoked"]),
                "smoke_hours": row["smoke_hours"],
                "smoke_wood": row["smoke_wood"],
                "notes": row["prep_notes"],
            },
        }

    def get_summary_data(self) -> dict[str, Any]:
        assert self._conn is not None
        cur = self._conn.cursor()
        active_rows = cur.execute(
            "SELECT * FROM curing_items WHERE status = 'active' ORDER BY id DESC"
        ).fetchall()
        history_rows = cur.execute(
            "SELECT * FROM curing_items WHERE status != 'active' ORDER BY id DESC LIMIT 50"
        ).fetchall()
        avg_rows = cur.execute(
            """
            SELECT charcuterie_type, ROUND(AVG(duration_days), 1) AS avg_days, COUNT(*) AS count
            FROM curing_items
            WHERE status = 'completed' AND duration_days IS NOT NULL
            GROUP BY charcuterie_type
            """
        ).fetchall()

        return {
            "active_count": len(active_rows),
            "items": [self._serialize_item(r) for r in active_rows],
            "history_items": [self._serialize_item(r) for r in history_rows],
            "avg_duration_by_type": {
                r["charcuterie_type"]: {
                    "avg_days": r["avg_days"],
                    "count": r["count"],
                }
                for r in avg_rows
            },
        }
