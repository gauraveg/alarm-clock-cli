"""The live ``watch`` dashboard: ticks the clock and rings alarms.

This is the only long-running path. It polls the alarm list roughly twice a
second, draws a dashboard with the current time and a countdown to the next
alarm, and rings an alarm when its minute arrives. When an alarm rings the user
can snooze (re-fire in N minutes) or dismiss it.

Snooze state is in-memory only — there is no background daemon, so closing the
watch loop forgets any pending snoozes (by design).
"""

from __future__ import annotations

import datetime as dt
import os

from . import audio
from .models import Alarm, format_12h
from .storage import Storage

_REFRESH_SECONDS = 0.5
_SNOOZE_DEFAULT = 9


def _enable_vt() -> None:
    """Enable ANSI escape processing on the Windows console (no-op elsewhere)."""
    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            # ENABLE_PROCESSED_OUTPUT | ENABLE_WRAP_AT_EOL | ENABLE_VT_PROCESSING
            kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
        except Exception:
            pass


def _get_key() -> str | None:
    """Non-blocking single-key read; returns a lowercased char or None.

    Uses ``msvcrt`` on Windows. On POSIX it uses ``select`` on stdin (works when
    the terminal is in cbreak/raw mode; best-effort fallback otherwise).
    """
    try:
        import msvcrt

        if msvcrt.kbhit():
            return msvcrt.getwch().lower()
        return None
    except ImportError:
        pass

    try:
        import select
        import sys

        if select.select([sys.stdin], [], [], 0)[0]:
            ch = sys.stdin.read(1)
            return ch.lower() if ch else None
    except Exception:
        pass
    return None


def _next_occurrence(now: dt.datetime, hhmm: str) -> dt.datetime:
    """The next datetime at which ``hhmm`` occurs (today or tomorrow)."""
    hour, minute = (int(p) for p in hhmm.split(":"))
    candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= now:
        candidate += dt.timedelta(days=1)
    return candidate


def _format_countdown(delta: dt.timedelta) -> str:
    total = int(delta.total_seconds())
    if total < 0:
        total = 0
    hours, rem = divmod(total, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _draw_dashboard(now: dt.datetime, alarms: list[Alarm],
                    snoozes: list[tuple[dt.datetime, Alarm]]) -> None:
    enabled = [a for a in alarms if a.enabled]

    # Determine the soonest upcoming ring (a scheduled alarm or a snooze).
    upcoming: list[tuple[dt.datetime, str]] = [
        (_next_occurrence(now, a.time), a.label or a.time) for a in enabled
    ]
    upcoming += [(due, f"{a.label or a.time} (snoozed)") for due, a in snoozes]

    lines = [
        "\033[H",  # cursor home
        "==================== ALARM CLOCK ====================",
        f"  Now: {now.strftime('%Y-%m-%d %H:%M:%S')}  ({format_12h(now.strftime('%H:%M'))})",
        "",
    ]

    if upcoming:
        due, label = min(upcoming, key=lambda item: item[0])
        lines.append(f"  Next: {label}  at {due.strftime('%H:%M')}")
        lines.append(f"  In:   {_format_countdown(due - now)}")
    elif alarms:
        lines.append("  Next: (all alarms are disabled)")
    else:
        lines.append("  Next: (no alarms set)")

    lines.append("")
    lines.append(f"  {len(enabled)} enabled / {len(alarms)} total alarm(s).")
    lines.append("  Press Ctrl+C to stop watching.")
    lines.append("=====================================================")
    lines.append("\033[J")  # clear everything below the cursor
    print("\n".join(lines), end="", flush=True)


def _ring(alarm: Alarm, snooze_minutes: int,
          snoozes: list[tuple[dt.datetime, Alarm]]) -> None:
    """Ring an alarm until the user snoozes or dismisses it."""
    is_mp3 = audio.play(alarm.tune, loop=True)
    label = alarm.label or f"Alarm {alarm.time}"

    banner = (
        "\033[H\033[J"
        "#####################################################\n"
        "#                  *** ALARM! ***                   #\n"
        "#####################################################\n"
        f"  {label}  ({format_12h(alarm.time)})\n\n"
        "  [s] snooze   [d] dismiss\n"
    )
    print(banner, end="", flush=True)

    import time as _time

    next_beep = 0.0
    while True:
        key = _get_key()
        if key == "s":
            audio.stop()
            due = dt.datetime.now() + dt.timedelta(minutes=snooze_minutes)
            snoozes.append((due, alarm))
            print(f"\n  Snoozed until {due.strftime('%H:%M')}.", flush=True)
            _time.sleep(0.6)
            return
        if key == "d":
            audio.stop()
            print("\n  Dismissed.", flush=True)
            _time.sleep(0.4)
            return

        if is_mp3:
            # Restart the clip when it reaches its end so it keeps ringing.
            audio.pump()
        elif _time.time() >= next_beep:
            # Beep fallback can't loop on its own, so re-beep periodically.
            audio.beep()
            next_beep = _time.time() + 1.0

        _time.sleep(0.1)


def watch(storage: Storage, snooze_minutes: int = _SNOOZE_DEFAULT) -> None:
    """Run the blocking watch loop until interrupted with Ctrl+C."""
    import time as _time

    _enable_vt()
    # Track which (date, time, id) triples already fired so a minute fires once.
    fired: set[tuple[str, str, int]] = set()
    snoozes: list[tuple[dt.datetime, Alarm]] = []

    print("\033[2J", end="")  # clear screen once at start
    try:
        while True:
            now = dt.datetime.now()
            alarms = storage.load()
            by_id = {a.id: a for a in alarms}
            current_hhmm = now.strftime("%H:%M")
            today = now.strftime("%Y-%m-%d")

            # 1) Due snoozes (re-validate the alarm still exists & is enabled).
            ring_target: Alarm | None = None
            for index, (due, alarm) in enumerate(list(snoozes)):
                if now >= due:
                    snoozes.pop(index)
                    live = by_id.get(alarm.id)
                    if live is not None and live.enabled:
                        ring_target = live
                    break

            # 2) Scheduled alarms for this minute.
            if ring_target is None:
                for alarm in alarms:
                    if not alarm.enabled:
                        continue
                    key = (today, alarm.time, alarm.id)
                    if alarm.time == current_hhmm and key not in fired:
                        fired.add(key)
                        ring_target = alarm
                        break

            if ring_target is not None:
                _ring(ring_target, snooze_minutes, snoozes)
                print("\033[2J", end="")  # clear ring banner before next draw
                continue

            _draw_dashboard(now, alarms, snoozes)
            _get_key()  # drain stray keypresses so they don't buffer
            _time.sleep(_REFRESH_SECONDS)
    except KeyboardInterrupt:
        audio.stop()
        print("\n\nStopped watching. Goodbye.")
