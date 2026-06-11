"""Cross-platform audio playback.

MP3 tunes are played through a layered backend, chosen by capability at runtime:

1. ``playsound3`` (a pip dependency) — the primary, cross-platform backend. It is
   pure-Python and picks the right OS player itself (winmm/wmplayer on Windows,
   afplay on macOS, gstreamer/ffplay/mpg123 on Linux).
2. Windows ``winmm`` MCI via ``ctypes`` — a zero-install fallback so Windows still
   plays MP3 even when ``playsound3`` is not installed.
3. The terminal beep (``winsound.Beep`` / ``\\a``) — the final fallback, and the
   default sound when an alarm has no tune set.

Looping is sustained by ``pump()``: the watch/preview loops call it periodically
and it restarts playback when the clip reaches its end.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

TUNES_DIR = Path(__file__).resolve().parent.parent / "alarm_tunes"
_ALIAS = "alarmclock_tune"

# Which backend is currently playing: "playsound3" | "mci" | None.
_active: str | None = None
_active_loop = False
_active_path: str | None = None

# playsound3 backend state.
_playsound = None
_playsound_checked = False
_ps_handle = None

# winmm MCI backend state.
_winmm = None
_winmm_checked = False
_is_open = False
_loop = False


# --------------------------------------------------------------------------
# Tune discovery
# --------------------------------------------------------------------------
def list_tunes() -> list[str]:
    """Return sorted ``.mp3`` filenames available in ``alarm_tunes/``."""
    if not TUNES_DIR.exists():
        return []
    return sorted(
        f.name for f in TUNES_DIR.iterdir() if f.suffix.lower() == ".mp3"
    )


def tune_path(name: str) -> Path:
    return TUNES_DIR / name


def beep() -> None:
    """Emit a single terminal beep (blocking ~0.5s on Windows)."""
    try:
        import winsound

        winsound.Beep(1000, 500)
    except Exception:
        sys.stdout.write("\a")
        sys.stdout.flush()


# --------------------------------------------------------------------------
# Backend resolution
# --------------------------------------------------------------------------
def _get_playsound():
    """Lazily import playsound3's ``playsound`` callable. Returns it or None."""
    global _playsound, _playsound_checked
    if _playsound_checked:
        return _playsound
    _playsound_checked = True
    try:
        from playsound3 import playsound

        _playsound = playsound
    except Exception:
        _playsound = None
    return _playsound


def _get_winmm():
    """Lazily resolve the winmm DLL (Windows only). Returns the handle or None."""
    global _winmm, _winmm_checked
    if _winmm_checked:
        return _winmm
    _winmm_checked = True
    if os.name == "nt":
        try:
            import ctypes

            winmm = ctypes.windll.winmm
            winmm.mciSendStringW.argtypes = [
                ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p,
            ]
            winmm.mciSendStringW.restype = ctypes.c_uint
            _winmm = winmm
        except Exception:
            _winmm = None
    return _winmm


def _mci(command: str) -> tuple[int, str]:
    """Send an MCI command string. Returns (error_code, return_text)."""
    winmm = _get_winmm()
    if winmm is None:
        return (1, "")
    import ctypes

    buffer = ctypes.create_unicode_buffer(255)
    err = winmm.mciSendStringW(command, buffer, 254, None)
    return (err, buffer.value)


def _mci_mode() -> str:
    err, value = _mci(f"status {_ALIAS} mode")
    return value if err == 0 else ""


def _mci_close() -> None:
    global _is_open, _loop
    if _is_open:
        _mci(f"close {_ALIAS}")
        _is_open = False
        _loop = False


# --------------------------------------------------------------------------
# Public playback API
# --------------------------------------------------------------------------
def play(tune: str | None, loop: bool = True) -> bool:
    """Start playing ``tune`` (an MP3 filename) or beep.

    Returns True if an MP3 is actually playing (via playsound3 or winmm), and
    False if it fell back to a single beep (the caller re-beeps via its loop if
    it wants a sustained sound).
    """
    global _active, _active_loop, _active_path, _ps_handle, _is_open, _loop

    stop()  # clear any in-progress playback first

    if tune:
        path = tune_path(tune)
        if path.exists():
            # 1) playsound3 — cross-platform.
            playsound = _get_playsound()
            if playsound is not None:
                try:
                    _ps_handle = playsound(str(path), block=False)
                    _active = "playsound3"
                    _active_loop = loop
                    _active_path = str(path)
                    return True
                except Exception:
                    _ps_handle = None

            # 2) winmm MCI — Windows fallback.
            winmm = _get_winmm()
            if winmm is not None:
                err, _ = _mci(f'open "{path}" alias {_ALIAS}')
                if err != 0:
                    # Some systems need an explicit device type for MP3.
                    err, _ = _mci(f'open "{path}" type mpegvideo alias {_ALIAS}')
                if err == 0:
                    _is_open = True
                    _loop = loop
                    play_err, _ = _mci(f"play {_ALIAS}")
                    if play_err == 0:
                        _active = "mci"
                        return True
                    _mci_close()

    beep()
    return False


def is_playing() -> bool:
    if _active == "playsound3":
        return _ps_handle is not None and _ps_handle.is_alive()
    if _active == "mci":
        return _is_open and _mci_mode() == "playing"
    return False


def pump() -> None:
    """Sustain looping playback; safe no-op when nothing is open.

    Call periodically while a tune should keep ringing: if the clip has reached
    its end and looping is requested, restart it from the beginning.
    """
    global _ps_handle
    if _active == "playsound3":
        if _active_loop and _ps_handle is not None and not _ps_handle.is_alive():
            playsound = _get_playsound()
            if playsound is not None and _active_path is not None:
                try:
                    _ps_handle = playsound(_active_path, block=False)
                except Exception:
                    pass
    elif _active == "mci":
        if _is_open and _loop and _mci_mode() == "stopped":
            _mci(f"seek {_ALIAS} to start")
            _mci(f"play {_ALIAS}")


def stop() -> None:
    global _active, _ps_handle
    if _active == "playsound3":
        if _ps_handle is not None:
            try:
                _ps_handle.stop()
            except Exception:
                pass
            _ps_handle = None
    elif _active == "mci":
        _mci_close()
    _active = None
