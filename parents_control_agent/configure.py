from __future__ import annotations

import getpass
import json
from pathlib import Path

from .auth import hash_password
from .config import CONFIG_PATH, DEFAULT_CONFIG, PROJECT_ROOT
from .storage import ActivityStorage


def main() -> None:
    config = _load_config()

    print("ParentsControl Agent setup")
    print("Press Enter to keep the current value shown in brackets.")
    print()

    config["telegram_bot_token"] = _ask(
        "Telegram bot token",
        str(config.get("telegram_bot_token") or ""),
        secret=True,
    )
    chats = ",".join(str(item) for item in config.get("telegram_allowed_chat_ids", []))
    raw_chats = _ask("Allowed Telegram chat ids, comma-separated", chats)
    config["telegram_allowed_chat_ids"] = _parse_chat_ids(raw_chats)
    config["device_name"] = _ask("Device name", str(config.get("device_name") or "Brother PC"))
    config["db_path"] = _ask("SQLite database path", str(config.get("db_path") or "activity.sqlite3"))
    config["report_time"] = _ask("Daily report time", str(config.get("report_time") or "00:00"))

    password = getpass.getpass("New stop password, empty to keep current: ")
    if password:
        repeated = getpass.getpass("Repeat stop password: ")
        if password != repeated:
            raise SystemExit("Passwords do not match.")
        if len(password) < 6:
            raise SystemExit("Password must be at least 6 characters.")
        config["admin_password_hash"] = hash_password(password)

    CONFIG_PATH.write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    db_path = Path(str(config["db_path"])).expanduser()
    if not db_path.is_absolute():
        db_path = PROJECT_ROOT / db_path
    storage = ActivityStorage(db_path)
    storage.close()

    print()
    print(f"Config saved: {CONFIG_PATH}")
    print(f"SQLite database ready: {db_path}")


def _load_config() -> dict:
    if CONFIG_PATH.exists():
        return DEFAULT_CONFIG | json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return dict(DEFAULT_CONFIG)


def _ask(label: str, current: str, secret: bool = False) -> str:
    shown = "***" if secret and current else current
    prompt = f"{label} [{shown}]: " if current else f"{label}: "
    value = getpass.getpass(prompt) if secret else input(prompt)
    return value.strip() or current


def _parse_chat_ids(value: str) -> list[int]:
    result: list[int] = []
    for item in value.split(","):
        item = item.strip()
        if item:
            result.append(int(item))
    return result


if __name__ == "__main__":
    main()
