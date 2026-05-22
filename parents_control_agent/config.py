from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config.json"


DEFAULT_CONFIG = {
    "telegram_bot_token": "",
    "telegram_allowed_chat_ids": [],
    "device_name": "Brother PC",
    "db_path": "activity.sqlite3",
    "poll_seconds": 2,
    "activity_flush_seconds": 60,
    "telegram_poll_timeout": 20,
    "report_time": "00:00",
    "timezone": "Europe/Moscow",
    "admin_password_hash": "",
}


@dataclass(frozen=True)
class Config:
    telegram_bot_token: str
    telegram_allowed_chat_ids: set[int]
    device_name: str
    db_path: Path
    poll_seconds: float
    activity_flush_seconds: int
    telegram_poll_timeout: int
    report_time: str
    timezone: str
    admin_password_hash: str

    @classmethod
    def load(cls) -> "Config":
        if not CONFIG_PATH.exists():
            CONFIG_PATH.write_text(
                json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

        data = DEFAULT_CONFIG | json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        db_path = Path(str(data["db_path"])).expanduser()
        if not db_path.is_absolute():
            db_path = PROJECT_ROOT / db_path

        return cls(
            telegram_bot_token=str(data["telegram_bot_token"]).strip(),
            telegram_allowed_chat_ids={int(chat_id) for chat_id in data["telegram_allowed_chat_ids"]},
            device_name=str(data["device_name"]).strip() or "Monitored PC",
            db_path=db_path,
            poll_seconds=float(data["poll_seconds"]),
            activity_flush_seconds=int(data["activity_flush_seconds"]),
            telegram_poll_timeout=int(data["telegram_poll_timeout"]),
            report_time=str(data["report_time"]).strip() or "00:00",
            timezone=str(data["timezone"]).strip() or "Europe/Moscow",
            admin_password_hash=str(data["admin_password_hash"]).strip(),
        )

    def validate(self) -> None:
        if not self.telegram_bot_token:
            raise ValueError(f"telegram_bot_token is required. Put it in {CONFIG_PATH}.")
        if not self.telegram_allowed_chat_ids:
            raise ValueError(f"telegram_allowed_chat_ids is required. Put your chat id in {CONFIG_PATH}.")
        if self.poll_seconds <= 0:
            raise ValueError("poll_seconds must be greater than 0.")
        if self.activity_flush_seconds <= 0:
            raise ValueError("activity_flush_seconds must be greater than 0.")
