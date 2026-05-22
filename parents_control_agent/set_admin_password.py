from __future__ import annotations

import getpass
import json

from .auth import hash_password
from .config import CONFIG_PATH, DEFAULT_CONFIG


def main() -> None:
    if CONFIG_PATH.exists():
        config = DEFAULT_CONFIG | json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    else:
        config = dict(DEFAULT_CONFIG)

    password = getpass.getpass("New agent admin password: ")
    repeated = getpass.getpass("Repeat password: ")
    if password != repeated:
        raise SystemExit("Passwords do not match.")
    if len(password) < 6:
        raise SystemExit("Password must be at least 6 characters.")

    config["admin_password_hash"] = hash_password(password)
    CONFIG_PATH.write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Password saved to {CONFIG_PATH}")


if __name__ == "__main__":
    main()
