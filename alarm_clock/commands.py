"""Command handlers.

Each handler takes a ``Storage`` plus explicit arguments and returns a string to
print, which keeps them straightforward to unit-test. Anything interactive
(confirmation prompts, the watch loop) lives in the CLI/watch layers instead.
"""

from __future__ import annotations

import time

from . import __version__, audio
from .models import format_12h, parse_time
from .storage import Storage

APP_NAME = "alarm-clock-cli"

# (name, summary) used by `help` and the README. Order is the display order.
COMMANDS: list[tuple[str, str]] = [
    ("help", "Show this list of commands."),
    ("version", "Show the app version."),
    ("list", "List all alarms with their id, time, label, state and tune."),
    ("add", "Add an alarm: add <time> [--label TEXT]  (12h or 24h time)."),
    ("remove", "Remove a single alarm by id: remove <id>."),
    ("clear", "Remove all alarms: clear [--yes]."),
    ("enable", "Enable an alarm by id: enable <id>."),
    ("disable", "Disable an alarm by id: disable <id>."),
    ("set_tune", "Set an alarm's tune: set_tune <id> [tune] [--beep]."),
    ("edit", "Edit an alarm: edit <id> [--time T] [--label TEXT]."),
    ("preview", "Play an alarm's tune now to preview it: preview <id>."),
    ("watch", "Run the live clock and ring alarms: watch [--snooze N]."),
    ("snooze", "(While watching) press 's' to snooze a ringing alarm."),
]


def cmd_version() -> str:
    return f"{APP_NAME} {__version__}"


def cmd_help() -> str:
    lines = ["Alarm Clock CLI - available commands:", ""]
    width = max(len(name) for name, _ in COMMANDS)
    for name, summary in COMMANDS:
        lines.append(f"  {name.ljust(width)}  {summary}")
    lines.append("")
    lines.append("Usage: python alarm.py <command> [arguments]")
    return "\n".join(lines)


def cmd_list(storage: Storage) -> str:
    alarms = storage.load()
    if not alarms:
        return "No alarms set. Add one with: python alarm.py add 07:30"

    headers = ("ID", "TIME", "(12h)", "LABEL", "STATE", "TUNE")
    rows = []
    for a in alarms:
        rows.append((
            str(a.id),
            a.time,
            format_12h(a.time),
            a.label or "-",
            "on" if a.enabled else "off",
            a.tune or "beep",
        ))

    widths = [
        max(len(headers[i]), max(len(r[i]) for r in rows))
        for i in range(len(headers))
    ]
    fmt = "  ".join("{:<" + str(w) + "}" for w in widths)
    out = [fmt.format(*headers), fmt.format(*("-" * w for w in widths))]
    out.extend(fmt.format(*r) for r in rows)
    return "\n".join(out)


def cmd_add(storage: Storage, time_str: str, label: str = "") -> str:
    try:
        canonical = parse_time(time_str)
    except ValueError as exc:
        return f"Error: {exc}"
    alarm = storage.add(canonical, label=label or "")
    suffix = f' "{alarm.label}"' if alarm.label else ""
    return f"Added alarm #{alarm.id} at {canonical} ({format_12h(canonical)}){suffix}."


def cmd_remove(storage: Storage, alarm_id: int) -> str:
    if storage.remove(alarm_id):
        return f"Removed alarm #{alarm_id}."
    return f"Error: no alarm with id {alarm_id}."


def cmd_clear(storage: Storage) -> str:
    count = storage.clear()
    if count == 0:
        return "No alarms to clear."
    return f"Cleared {count} alarm(s)."


def cmd_set_enabled(storage: Storage, alarm_id: int, enabled: bool) -> str:
    alarm = storage.get(alarm_id)
    if alarm is None:
        return f"Error: no alarm with id {alarm_id}."
    alarm.enabled = enabled
    storage.update(alarm)
    return f"Alarm #{alarm_id} {'enabled' if enabled else 'disabled'}."


def cmd_set_tune(storage: Storage, alarm_id: int, tune: str | None = None,
                 beep: bool = False) -> str:
    alarm = storage.get(alarm_id)
    if alarm is None:
        return f"Error: no alarm with id {alarm_id}."

    tunes = audio.list_tunes()

    if beep:
        alarm.tune = None
        storage.update(alarm)
        return f"Alarm #{alarm_id} now uses the default terminal beep."

    if tune is None:
        # Browsing mode: show what's available.
        if not tunes:
            return "No tunes found in alarm_tunes/. Add .mp3 files there."
        lines = [f"Available tunes (current: {alarm.tune or 'beep'}):"]
        for index, name in enumerate(tunes, start=1):
            lines.append(f"  {index}. {name}")
        lines.append("")
        lines.append(f"Set one with: python alarm.py set_tune {alarm_id} <number|filename>")
        return "\n".join(lines)

    # Resolve by 1-based index or by filename.
    chosen: str | None = None
    if tune.isdigit():
        idx = int(tune)
        if 1 <= idx <= len(tunes):
            chosen = tunes[idx - 1]
    elif tune in tunes:
        chosen = tune

    if chosen is None:
        available = ", ".join(tunes) if tunes else "(none)"
        return f"Error: unknown tune {tune!r}. Available: {available}."

    alarm.tune = chosen
    storage.update(alarm)
    return f"Alarm #{alarm_id} tune set to {chosen}."


def cmd_edit(storage: Storage, alarm_id: int, time_str: str | None = None,
             label: str | None = None) -> str:
    alarm = storage.get(alarm_id)
    if alarm is None:
        return f"Error: no alarm with id {alarm_id}."
    if time_str is None and label is None:
        return "Nothing to change. Pass --time and/or --label."

    if time_str is not None:
        try:
            alarm.time = parse_time(time_str)
        except ValueError as exc:
            return f"Error: {exc}"
    if label is not None:
        alarm.label = label

    storage.update(alarm)
    return f"Alarm #{alarm_id} updated -> {alarm.time} ({format_12h(alarm.time)}) {alarm.label or ''}".rstrip()


def cmd_preview(storage: Storage, alarm_id: int, seconds: float = 4.0) -> str:
    alarm = storage.get(alarm_id)
    if alarm is None:
        return f"Error: no alarm with id {alarm_id}."

    label = alarm.tune or "terminal beep"
    print(f"Previewing alarm #{alarm_id} tune: {label} (Ctrl+C to stop)")
    is_mp3 = audio.play(alarm.tune, loop=True)
    try:
        end = time.time() + seconds
        while time.time() < end:
            if is_mp3:
                audio.pump()
                time.sleep(0.2)
            else:
                # Beep fallback: repeat a few times so the preview is audible.
                audio.beep()
    except KeyboardInterrupt:
        pass
    finally:
        audio.stop()
    return "Preview finished."
