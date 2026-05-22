from __future__ import annotations

import sys
import threading
import time
import getpass
from datetime import date, datetime, timedelta

from .activity import ActivityCollector, ActivitySnapshot
from .auth import verify_password
from .config import Config
from .notifier import show_notification
from .reporter import build_apps_report, build_day_report
from .storage import ActivityStorage
from .telegram_bot import TelegramBot, TelegramMessage


HELP_TEXT = """Команды:
/help - список команд
/now - что сейчас активно
/today - отчет за сегодня
/yesterday - отчет за вчера
/report YYYY-MM-DD - отчет за дату
/apps - топ приложений за сегодня
/notify текст - показать уведомление на ПК
/stop_agent пароль - штатно остановить агент
"""


class Agent:
    def __init__(self, config: Config):
        self.config = config
        self.collector = ActivityCollector()
        self.storage = ActivityStorage(config.db_path)
        self.bot = TelegramBot(config.telegram_bot_token, config.telegram_poll_timeout)
        self.current_snapshot: ActivitySnapshot | None = None
        self.current_started_at: datetime | None = None
        self.last_midnight_check = datetime.min
        self.state_lock = threading.RLock()
        self.stop_event = threading.Event()

    def run(self) -> None:
        print(f"Starting agent for {self.config.device_name}")
        self._notify_parent(f"{self.config.device_name}: агент запущен.")

        telegram_thread = threading.Thread(target=self._telegram_loop, name="telegram", daemon=True)
        report_thread = threading.Thread(target=self._report_loop, name="daily-report", daemon=True)
        telegram_thread.start()
        report_thread.start()

        while not self.stop_event.is_set():
            try:
                loop_started = time.monotonic()
                self._capture_activity()
                self._flush_current_activity_if_due()
                elapsed = time.monotonic() - loop_started
                time.sleep(max(0.2, self.config.poll_seconds - elapsed))
            except KeyboardInterrupt:
                if self._confirm_local_shutdown():
                    print("Stopping agent...")
                    self.stop_event.set()
                    self._flush_current_activity()
                else:
                    print("Wrong password. Agent is still running.")

    def _capture_activity(self) -> None:
        snapshot = self.collector.capture()
        now = snapshot.captured_at

        with self.state_lock:
            if self.current_snapshot is None:
                self.current_snapshot = snapshot
                self.current_started_at = now
                return

            if snapshot.activity_key == self.current_snapshot.activity_key:
                return

            assert self.current_started_at is not None
            self.storage.add_interval(self.current_started_at, now, self.current_snapshot)
            self.current_snapshot = snapshot
            self.current_started_at = now

    def _flush_current_activity(self) -> None:
        with self.state_lock:
            if self.current_snapshot is None or self.current_started_at is None:
                return
            now = datetime.now()
            self.storage.add_interval(self.current_started_at, now, self.current_snapshot)
            self.current_started_at = now

    def _flush_current_activity_if_due(self) -> None:
        with self.state_lock:
            if self.current_snapshot is None or self.current_started_at is None:
                return
            now = datetime.now()
            seconds = int((now - self.current_started_at).total_seconds())
            if seconds < self.config.activity_flush_seconds:
                return
            self.storage.add_interval(self.current_started_at, now, self.current_snapshot)
            self.current_started_at = now

    def _telegram_loop(self) -> None:
        while not self.stop_event.is_set():
            self._handle_telegram()

    def _report_loop(self) -> None:
        while not self.stop_event.is_set():
            self._send_due_daily_reports()
            self.stop_event.wait(10)

    def _handle_telegram(self) -> None:
        try:
            messages = self.bot.poll_messages()
        except Exception as exc:
            print(f"Telegram polling failed: {exc}", file=sys.stderr)
            return

        for message in messages:
            if message.chat_id not in self.config.telegram_allowed_chat_ids:
                print(f"Unauthorized Telegram chat id: {message.chat_id}")
                continue
            self._handle_command(message)

    def _handle_command(self, message: TelegramMessage) -> None:
        text = message.text
        command, _, arg = text.partition(" ")
        command = command.lower()
        arg = arg.strip()

        if command == "/help" or command == "/start":
            self.bot.send_message(message.chat_id, HELP_TEXT)
        elif command == "/now":
            self.bot.send_message(message.chat_id, self._build_now_message())
        elif command == "/today":
            self._flush_current_activity()
            self.bot.send_message(
                message.chat_id,
                build_day_report(self.storage, date.today(), self.config.device_name),
            )
        elif command == "/yesterday":
            self._flush_current_activity()
            target = date.today() - timedelta(days=1)
            self.bot.send_message(
                message.chat_id,
                build_day_report(self.storage, target, self.config.device_name),
            )
        elif command == "/report":
            self._flush_current_activity()
            self.bot.send_message(message.chat_id, self._handle_report_arg(arg))
        elif command == "/apps":
            self._flush_current_activity()
            self.bot.send_message(message.chat_id, build_apps_report(self.storage, date.today()))
        elif command == "/notify":
            if not arg:
                self.bot.send_message(message.chat_id, "Напиши текст после /notify.")
                return
            show_notification("Напоминание", arg)
            self.bot.send_message(message.chat_id, "Уведомление отправлено на ПК.")
        elif command == "/stop_agent":
            if not self._verify_admin_password(arg):
                self.bot.send_message(message.chat_id, "Неверный пароль. Агент продолжает работать.")
                return
            self.bot.send_message(message.chat_id, "Пароль принят. Агент останавливается штатно.")
            self._flush_current_activity()
            self.stop_event.set()
        else:
            self.bot.send_message(message.chat_id, "Неизвестная команда. Напиши /help.")

    def _build_now_message(self) -> str:
        with self.state_lock:
            snapshot = self.current_snapshot or self.collector.capture()
            active_for = ""
            if self.current_started_at:
                seconds = int((datetime.now() - self.current_started_at).total_seconds())
                active_for = f"\nАктивно: {_fmt_duration(seconds)}"
        return (
            f"{self.config.device_name}\n"
            f"Сейчас: {snapshot.app_name}\n"
            f"Окно: {snapshot.window_title}"
            f"{active_for}"
        )

    def _handle_report_arg(self, arg: str) -> str:
        if not arg:
            return "Укажи дату: /report YYYY-MM-DD"
        try:
            target = date.fromisoformat(arg)
        except ValueError:
            return "Не понял дату. Формат: /report YYYY-MM-DD"
        return build_day_report(self.storage, target, self.config.device_name)

    def _send_due_daily_reports(self) -> None:
        now = datetime.now()
        if (now - self.last_midnight_check).total_seconds() < 30:
            return
        self.last_midnight_check = now

        report_hour, report_minute = _parse_report_time(self.config.report_time)
        if now.hour != report_hour or now.minute != report_minute:
            self._send_missed_yesterday_report(now.date())
            return

        target = now.date() - timedelta(days=1)
        self._send_daily_report_once(target)

    def _send_missed_yesterday_report(self, today: date) -> None:
        target = today - timedelta(days=1)
        if self.storage.was_report_sent(target):
            return
        if not self.storage.intervals_for_day(target):
            return
        self._send_daily_report_once(target)

    def _send_daily_report_once(self, target: date) -> None:
        if self.storage.was_report_sent(target):
            return
        self._flush_current_activity()
        report = build_day_report(self.storage, target, self.config.device_name)
        self._notify_parent(report)
        self.storage.mark_report_sent(target)

    def _notify_parent(self, text: str) -> None:
        for chat_id in self.config.telegram_allowed_chat_ids:
            try:
                self.bot.send_message(chat_id, text)
            except Exception as exc:
                print(f"Failed to send Telegram message to {chat_id}: {exc}", file=sys.stderr)

    def _confirm_local_shutdown(self) -> bool:
        if not self.config.admin_password_hash:
            print("Admin password is not configured. Stopping is allowed.")
            return True
        password = getpass.getpass("Agent admin password: ")
        return self._verify_admin_password(password)

    def _verify_admin_password(self, password: str) -> bool:
        if not self.config.admin_password_hash:
            return True
        if not password:
            return False
        return verify_password(password, self.config.admin_password_hash)


def main() -> None:
    config = Config.load()
    config.validate()
    Agent(config).run()


def _parse_report_time(value: str) -> tuple[int, int]:
    raw_hour, raw_minute = value.split(":", 1)
    return int(raw_hour), int(raw_minute)


def _fmt_duration(seconds: int) -> str:
    minutes = max(0, seconds // 60)
    hours, minutes = divmod(minutes, 60)
    if hours and minutes:
        return f"{hours}ч {minutes}м"
    if hours:
        return f"{hours}ч"
    return f"{minutes}м"
