from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path

from .activity import ActivitySnapshot


@dataclass(frozen=True)
class ActivityInterval:
    started_at: datetime
    ended_at: datetime
    duration_seconds: int
    app_name: str
    window_title: str
    url: str | None


class ActivityStorage:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._migrate()

    def close(self) -> None:
        with self.lock:
            self.conn.close()

    def _migrate(self) -> None:
        with self.lock:
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS activity_intervals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    ended_at TEXT NOT NULL,
                    duration_seconds INTEGER NOT NULL,
                    app_name TEXT NOT NULL,
                    window_title TEXT NOT NULL,
                    url TEXT,
                    browser_title TEXT,
                    idle INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sent_reports (
                    report_date TEXT PRIMARY KEY,
                    sent_at TEXT NOT NULL
                )
                """
            )
            self.conn.commit()

    def add_interval(self, start: datetime, end: datetime, snapshot: ActivitySnapshot) -> None:
        duration = max(0, int((end - start).total_seconds()))
        if duration <= 0:
            return

        with self.lock:
            self.conn.execute(
                """
                INSERT INTO activity_intervals (
                    started_at, ended_at, duration_seconds, app_name, window_title,
                    url, browser_title, idle
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    start.isoformat(timespec="seconds"),
                    end.isoformat(timespec="seconds"),
                    duration,
                    snapshot.app_name,
                    snapshot.window_title,
                    snapshot.url,
                    snapshot.browser_title,
                    1 if snapshot.idle else 0,
                ),
            )
            self.conn.commit()

    def get_current_snapshot(self) -> ActivityInterval | None:
        with self.lock:
            row = self.conn.execute(
                """
                SELECT * FROM activity_intervals
                ORDER BY ended_at DESC
                LIMIT 1
                """
            ).fetchone()
        return _row_to_interval(row) if row else None

    def intervals_for_day(self, target_date: date) -> list[ActivityInterval]:
        start = datetime.combine(target_date, time.min).isoformat(timespec="seconds")
        end = datetime.combine(target_date, time.max).isoformat(timespec="seconds")
        with self.lock:
            rows = self.conn.execute(
                """
                SELECT * FROM activity_intervals
                WHERE started_at >= ? AND started_at <= ?
                ORDER BY started_at ASC
                """,
                (start, end),
            ).fetchall()
        return [_row_to_interval(row) for row in rows]

    def top_apps(self, target_date: date, limit: int = 10) -> list[tuple[str, int]]:
        return self._top_by("app_name", target_date, limit)

    def top_sites(self, target_date: date, limit: int = 10) -> list[tuple[str, int]]:
        with self.lock:
            rows = self.conn.execute(
                """
                SELECT url, SUM(duration_seconds) AS total
                FROM activity_intervals
                WHERE started_at >= ? AND started_at <= ? AND url IS NOT NULL AND url != ''
                GROUP BY url
                ORDER BY total DESC
                LIMIT ?
                """,
                _day_bounds(target_date) + (limit,),
            ).fetchall()
        return [(row["url"], int(row["total"])) for row in rows]

    def mark_report_sent(self, target_date: date) -> None:
        with self.lock:
            self.conn.execute(
                """
                INSERT OR REPLACE INTO sent_reports (report_date, sent_at)
                VALUES (?, ?)
                """,
                (target_date.isoformat(), datetime.now().isoformat(timespec="seconds")),
            )
            self.conn.commit()

    def was_report_sent(self, target_date: date) -> bool:
        with self.lock:
            row = self.conn.execute(
                "SELECT 1 FROM sent_reports WHERE report_date = ?",
                (target_date.isoformat(),),
            ).fetchone()
        return row is not None

    def export_day_json(self, target_date: date) -> str:
        intervals = self.intervals_for_day(target_date)
        payload = [
            {
                "started_at": item.started_at.isoformat(timespec="seconds"),
                "ended_at": item.ended_at.isoformat(timespec="seconds"),
                "duration_seconds": item.duration_seconds,
                "app_name": item.app_name,
                "window_title": item.window_title,
                "url": item.url,
            }
            for item in intervals
        ]
        return json.dumps(payload, ensure_ascii=False, indent=2)

    def _top_by(self, field: str, target_date: date, limit: int) -> list[tuple[str, int]]:
        if field not in {"app_name", "window_title"}:
            raise ValueError(f"Unsupported field: {field}")
        with self.lock:
            rows = self.conn.execute(
                f"""
                SELECT {field} AS name, SUM(duration_seconds) AS total
                FROM activity_intervals
                WHERE started_at >= ? AND started_at <= ?
                GROUP BY {field}
                ORDER BY total DESC
                LIMIT ?
                """,
                _day_bounds(target_date) + (limit,),
            ).fetchall()
        return [(row["name"], int(row["total"])) for row in rows]


def _day_bounds(target_date: date) -> tuple[str, str]:
    return (
        datetime.combine(target_date, time.min).isoformat(timespec="seconds"),
        datetime.combine(target_date, time.max).isoformat(timespec="seconds"),
    )


def _row_to_interval(row: sqlite3.Row) -> ActivityInterval:
    return ActivityInterval(
        started_at=datetime.fromisoformat(row["started_at"]),
        ended_at=datetime.fromisoformat(row["ended_at"]),
        duration_seconds=int(row["duration_seconds"]),
        app_name=row["app_name"],
        window_title=row["window_title"],
        url=row["url"],
    )
