# ParentsControl Agent

Lightweight Windows activity monitor with Telegram bot control.

Current MVP:

- tracks active app/window title on Windows;
- stores activity intervals in local SQLite;
- sends daily reports to Telegram;
- answers Telegram commands with long polling;
- shows notifications on the monitored PC;
- works without a public server.

## Quick Start

1. Create a Telegram bot with `@BotFather` and copy the token.
2. Get your Telegram chat id. The easiest way is to write any message to your bot, start the agent once, and check the logs for unauthorized chat ids.
3. On Windows, run the full setup:

```powershell
setup_windows.bat
```

It asks for the bot token, allowed chat ids, device name, stop password, creates the SQLite database, installs Windows autostart, and starts the agent.

Manual config lives in `config.json`:

```json
{
  "telegram_bot_token": "123456:ABC...",
  "telegram_allowed_chat_ids": [123456789],
  "device_name": "Brother PC",
  "db_path": "activity.sqlite3",
  "poll_seconds": 2,
  "activity_flush_seconds": 60,
  "telegram_poll_timeout": 20,
  "report_time": "00:00",
  "timezone": "Europe/Moscow",
  "admin_password_hash": ""
}
```

Manual password setup:

```powershell
set_admin_password.bat
```

Manual run:

```powershell
start_agent.bat
```

Manual autostart install:

```powershell
install_windows.bat
```

## Commands

- `/help` - command list.
- `/now` - current active app/window.
- `/today` - activity summary for today.
- `/yesterday` - activity summary for yesterday.
- `/report YYYY-MM-DD` - report for a specific date.
- `/apps` - top apps today.
- `/notify text` - show notification on the monitored PC.
- `/stop_agent password` - stop the agent if the password is correct.

## Notes

The MVP tracks active Windows applications and window titles. Precise browser tab URLs require a browser extension, which can be added later.

The Telegram bot uses long polling, so no public local server is needed.

On first run the agent automatically creates `activity.sqlite3` in the project folder and creates all required tables. Activity is written continuously while the agent is running.

## Windows Startup

Double-click `install_windows.bat` to create a Windows Task Scheduler task named `ParentsControlAgent`. The task starts the agent when the Windows user logs in and also starts it immediately after installation.

Double-click `uninstall_autostart.bat` to remove the startup task.

The password protects normal shutdown paths: `/stop_agent password` in Telegram and `Ctrl+C` in a visible console. It does not prevent a Windows administrator from killing the process in Task Manager.
