"""Alarm data model and time parsing/formatting helpers."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

# Matches "7:30", "07:30", "7:30 AM", "7:30pm", "12:00 am", etc.
_TIME_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*([AaPp][Mm])?\s*$")


def parse_time(value: str) -> str:
    """Parse a 12-hour or 24-hour time string into canonical 24-hour ``"HH:MM"``.

    Accepts forms like ``"7:30 AM"``, ``"7:30am"``, ``"07:30"``, ``"19:05"``.
    Raises ``ValueError`` with a clear message on invalid input.
    """
    if not isinstance(value, str):
        raise ValueError("Time must be a string.")

    match = _TIME_RE.match(value)
    if not match:
        raise ValueError(
            f"Invalid time {value!r}. Use 24-hour 'HH:MM' (e.g. 19:05) "
            f"or 12-hour 'h:MM AM/PM' (e.g. 7:30 PM)."
        )

    hour = int(match.group(1))
    minute = int(match.group(2))
    meridiem = match.group(3)

    if minute > 59:
        raise ValueError(f"Invalid minute in {value!r}: must be 00-59.")

    if meridiem:
        meridiem = meridiem.lower()
        if not 1 <= hour <= 12:
            raise ValueError(
                f"Invalid hour in {value!r}: 12-hour clock uses 1-12."
            )
        if meridiem == "am":
            hour = 0 if hour == 12 else hour
        else:  # pm
            hour = 12 if hour == 12 else hour + 12
    else:
        if hour > 23:
            raise ValueError(
                f"Invalid hour in {value!r}: 24-hour clock uses 0-23."
            )

    return f"{hour:02d}:{minute:02d}"


def format_12h(hhmm: str) -> str:
    """Format a canonical 24-hour ``"HH:MM"`` string as 12-hour, e.g. ``"7:30 PM"``."""
    hour, minute = (int(part) for part in hhmm.split(":"))
    suffix = "AM" if hour < 12 else "PM"
    hour12 = hour % 12
    if hour12 == 0:
        hour12 = 12
    return f"{hour12}:{minute:02d} {suffix}"


@dataclass
class Alarm:
    """A daily-recurring alarm.

    Attributes:
        id: Stable, sequential identifier assigned by storage.
        time: Time of day in canonical 24-hour ``"HH:MM"`` form.
        label: Optional human-friendly description.
        enabled: Whether the alarm will fire during ``watch``.
        tune: Filename of an MP3 in ``alarm_tunes/``; ``None`` means terminal beep.
    """

    id: int
    time: str
    label: str = ""
    enabled: bool = True
    tune: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Alarm":
        return cls(
            id=int(data["id"]),
            time=data["time"],
            label=data.get("label", ""),
            enabled=bool(data.get("enabled", True)),
            tune=data.get("tune"),
        )
