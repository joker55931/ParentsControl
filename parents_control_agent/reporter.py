from __future__ import annotations

from collections import defaultdict
from datetime import date
from urllib.parse import urlparse

from .storage import ActivityInterval, ActivityStorage


STUDY_HINTS = (
    "anki",
    "stepik",
    "coursera",
    "udemy",
    "wikipedia",
    "docs.google",
    "drive.google",
    "notion",
    "obsidian",
    "word",
    "excel",
    "powerpoint",
    "python",
    "code",
)

DISTRACTION_HINTS = (
    "youtube",
    "tiktok",
    "vk.com",
    "instagram",
    "telegram",
    "discord",
    "steam",
    "minecraft",
    "roblox",
    "epicgames",
)


def build_day_report(storage: ActivityStorage, target_date: date, device_name: str) -> str:
    intervals = storage.intervals_for_day(target_date)
    if not intervals:
        return f"{device_name}\nОтчет за {target_date.isoformat()}\n\nДанных за день пока нет."

    total = sum(item.duration_seconds for item in intervals)
    app_totals = _totals(intervals, lambda item: item.app_name)
    site_totals = _totals(intervals, lambda item: _domain(item.url) if item.url else "")
    categories = _category_totals(intervals)
    suspicious = _suspicious_periods(intervals)

    lines = [
        device_name,
        f"Отчет за {target_date.isoformat()}",
        "",
        f"Всего за ПК: {_fmt_duration(total)}",
        f"Учеба: {_fmt_duration(categories['study'])}",
        f"Развлечения/отвлечения: {_fmt_duration(categories['distraction'])}",
        f"Другое: {_fmt_duration(categories['other'])}",
        "",
        "Топ приложений:",
        *_format_top(app_totals),
    ]

    if site_totals:
        lines += ["", "Топ сайтов:", *_format_top(site_totals)]

    if suspicious:
        lines += ["", "Подозрительные периоды:", *suspicious[:8]]

    return "\n".join(lines)


def build_apps_report(storage: ActivityStorage, target_date: date) -> str:
    top = storage.top_apps(target_date)
    if not top:
        return "За сегодня данных по приложениям пока нет."
    return "Топ приложений сегодня:\n" + "\n".join(
        f"{idx}. {name} - {_fmt_duration(seconds)}"
        for idx, (name, seconds) in enumerate(top, start=1)
    )


def _totals(intervals: list[ActivityInterval], key_fn) -> dict[str, int]:
    totals: dict[str, int] = defaultdict(int)
    for item in intervals:
        key = key_fn(item)
        if key:
            totals[key] += item.duration_seconds
    return dict(sorted(totals.items(), key=lambda pair: pair[1], reverse=True)[:10])


def _category_totals(intervals: list[ActivityInterval]) -> dict[str, int]:
    totals = {"study": 0, "distraction": 0, "other": 0}
    for item in intervals:
        text = f"{item.app_name} {item.window_title} {item.url or ''}".lower()
        if any(hint in text for hint in STUDY_HINTS):
            totals["study"] += item.duration_seconds
        elif any(hint in text for hint in DISTRACTION_HINTS):
            totals["distraction"] += item.duration_seconds
        else:
            totals["other"] += item.duration_seconds
    return totals


def _suspicious_periods(intervals: list[ActivityInterval]) -> list[str]:
    periods = []
    for item in intervals:
        text = f"{item.app_name} {item.window_title} {item.url or ''}".lower()
        if item.duration_seconds >= 5 * 60 and any(hint in text for hint in DISTRACTION_HINTS):
            periods.append(
                f"{item.started_at.strftime('%H:%M')}-{item.ended_at.strftime('%H:%M')} "
                f"{item.app_name} - {_fmt_duration(item.duration_seconds)}"
            )
    return periods


def _format_top(totals: dict[str, int]) -> list[str]:
    if not totals:
        return ["Нет данных."]
    return [
        f"{idx}. {name} - {_fmt_duration(seconds)}"
        for idx, (name, seconds) in enumerate(totals.items(), start=1)
    ]


def _domain(url: str | None) -> str:
    if not url:
        return ""
    parsed = urlparse(url)
    return parsed.netloc or parsed.path.split("/")[0]


def _fmt_duration(seconds: int) -> str:
    minutes = max(0, int(seconds // 60))
    hours, minutes = divmod(minutes, 60)
    if hours and minutes:
        return f"{hours}ч {minutes}м"
    if hours:
        return f"{hours}ч"
    return f"{minutes}м"
