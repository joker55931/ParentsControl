from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass


@dataclass(frozen=True)
class TelegramMessage:
    update_id: int
    chat_id: int
    text: str
    first_name: str


class TelegramBot:
    def __init__(self, token: str, timeout: int = 20):
        self.token = token
        self.timeout = timeout
        self.base_url = f"https://api.telegram.org/bot{token}"
        self.offset = 0

    def poll_messages(self) -> list[TelegramMessage]:
        payload = {
            "timeout": self.timeout,
            "offset": self.offset,
            "allowed_updates": json.dumps(["message"]),
        }
        data = self._request("getUpdates", payload)
        messages: list[TelegramMessage] = []
        for update in data.get("result", []):
            self.offset = max(self.offset, int(update["update_id"]) + 1)
            message = update.get("message") or {}
            text = message.get("text")
            chat = message.get("chat") or {}
            if not text or "id" not in chat:
                continue
            messages.append(
                TelegramMessage(
                    update_id=int(update["update_id"]),
                    chat_id=int(chat["id"]),
                    text=text.strip(),
                    first_name=str(chat.get("first_name") or ""),
                )
            )
        return messages

    def send_message(self, chat_id: int, text: str) -> None:
        max_len = 3900
        chunks = [text[i : i + max_len] for i in range(0, len(text), max_len)] or [""]
        for chunk in chunks:
            self._request("sendMessage", {"chat_id": chat_id, "text": chunk})

    def _request(self, method: str, payload: dict) -> dict:
        body = urllib.parse.urlencode(payload).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/{method}",
            data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self.timeout + 10) as response:
            data = json.loads(response.read().decode("utf-8"))
        if not data.get("ok"):
            raise RuntimeError(f"Telegram API error: {data}")
        return data
