"""Persistence for alarms backed by a JSON file.

File shape::

    {"next_id": 4, "alarms": [ {<alarm dict>}, ... ]}

``next_id`` increases monotonically so ids stay stable even after removals.
"""

from __future__ import annotations

import json
from pathlib import Path

from .models import Alarm

# Project root is the parent of the ``alarm_clock`` package directory.
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = ROOT / "alarms.json"


class Storage:
    """Read/write access to the alarms JSON file."""

    def __init__(self, path: str | Path = DEFAULT_PATH):
        self.path = Path(path)

    # -- internal helpers -------------------------------------------------
    def _read_raw(self) -> dict:
        if not self.path.exists():
            return {"next_id": 1, "alarms": []}
        text = self.path.read_text(encoding="utf-8")
        if not text.strip():
            return {"next_id": 1, "alarms": []}
        data = json.loads(text)
        data.setdefault("next_id", 1)
        data.setdefault("alarms", [])
        return data

    def _write(self, next_id: int, alarms: list[Alarm]) -> None:
        data = {"next_id": next_id, "alarms": [a.to_dict() for a in alarms]}
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    # -- public API -------------------------------------------------------
    def load(self) -> list[Alarm]:
        data = self._read_raw()
        return [Alarm.from_dict(a) for a in data["alarms"]]

    def save(self, alarms: list[Alarm]) -> None:
        """Persist the given alarm list, preserving the stored ``next_id``."""
        data = self._read_raw()
        self._write(data["next_id"], alarms)

    def add(self, time: str, label: str = "", enabled: bool = True,
            tune: str | None = None) -> Alarm:
        data = self._read_raw()
        new_id = data["next_id"]
        alarm = Alarm(id=new_id, time=time, label=label, enabled=enabled, tune=tune)
        alarms = [Alarm.from_dict(a) for a in data["alarms"]]
        alarms.append(alarm)
        self._write(new_id + 1, alarms)
        return alarm

    def get(self, alarm_id: int) -> Alarm | None:
        for alarm in self.load():
            if alarm.id == alarm_id:
                return alarm
        return None

    def update(self, alarm: Alarm) -> bool:
        """Replace an existing alarm (matched by id). Returns False if absent."""
        alarms = self.load()
        for index, existing in enumerate(alarms):
            if existing.id == alarm.id:
                alarms[index] = alarm
                self.save(alarms)
                return True
        return False

    def remove(self, alarm_id: int) -> bool:
        alarms = self.load()
        remaining = [a for a in alarms if a.id != alarm_id]
        if len(remaining) == len(alarms):
            return False
        self.save(remaining)
        return True

    def clear(self) -> int:
        """Remove all alarms. Returns how many were removed."""
        count = len(self.load())
        self.save([])
        return count
