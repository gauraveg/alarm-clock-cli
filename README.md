# Alarm Clock CLI

## Intro

Alarm Clock CLI is a frontend-only alarm clock that lives entirely in your terminal.
You add daily-recurring alarms (each one a time of day that rings every day while
enabled), give them labels, and assign a sound. There is no background service:
alarms ring only while you are running the live `watch` command in the foreground.

Times can be entered in **either 12-hour or 24-hour** format — `7:30 AM`, `7:30am`,
`07:30`, and `19:05` are all accepted and stored canonically as 24-hour `HH:MM`.

**Tech stack**

- **Python 3** with `argparse` for the command-line interface.
- **[playsound3](https://pypi.org/project/playsound3/)** for **cross-platform**
  `.mp3` playback (Windows, macOS, and Linux) of tunes in the `alarm_tunes/`
  folder. It's pure-Python and auto-selects the right OS audio backend.
- Layered fallbacks so sound always degrades gracefully:
  - the Windows **`winmm` (MCI)** API via `ctypes` — lets Windows play MP3 even
    without installing anything;
  - a built-in **terminal beep** (`winsound` on Windows, the `\a` bell elsewhere)
    — the default sound, and what's used when a tune is missing or playback isn't
    available.
- **JSON** file storage (`alarms.json`) for persisting alarms.
- **`msvcrt`** (Windows) for non-blocking key reads in the live dashboard, with a
  `select`-based POSIX fallback.

## Commands

Run any command as `python alarm.py <command> [arguments]`.
Both `add` and `edit` accept 12-hour or 24-hour times.

| Command | Description | Example |
| --- | --- | --- |
| `help` | List all commands with a brief description. | `python alarm.py help` |
| `version` | Show the app version (also `--version` / `-V`). | `python alarm.py version` |
| `list` | List every alarm with its id, time, label, state, and tune. | `python alarm.py list` |
| `add <time> [--label TEXT]` | Add a new daily alarm. | `python alarm.py add "7:30 AM" --label "Wake up"` |
| `remove <id>` | Remove only the alarm with the given id. | `python alarm.py remove 2` |
| `clear [--yes]` | Remove all alarms (asks to confirm unless `--yes`). | `python alarm.py clear` |
| `enable <id>` | Enable an alarm so it will ring. | `python alarm.py enable 1` |
| `disable <id>` | Disable an alarm without deleting it. | `python alarm.py disable 1` |
| `set_tune <id> [tune] [--beep]` | Set an alarm's tune from `alarm_tunes/`; with no tune it lists the choices; `--beep` resets to the default beep. | `python alarm.py set_tune 1 tune1.mp3` |
| `edit <id> [--time T] [--label TEXT]` | Change an existing alarm's time and/or label. | `python alarm.py edit 1 --time 06:45` |
| `preview <id>` | Play an alarm's tune right now to hear how it sounds. | `python alarm.py preview 1` |
| `watch [--snooze N]` | Run the live clock; rings alarms as their time arrives. Snooze length defaults to 9 minutes. | `python alarm.py watch` |
| `snooze` | Not a standalone command — while `watch` is running and an alarm is ringing, press **`s`** to snooze or **`d`** to dismiss. | (press `s` while ringing) |

### The `watch` dashboard

`watch` shows a live-updating clock and a countdown to the next alarm. When an
alarm's time arrives it starts ringing and shows a prompt:

- **`s`** — snooze: stops the sound and re-rings after the snooze interval
  (`--snooze N` minutes, default 9). Snoozes are kept in memory only.
- **`d`** — dismiss: stops the sound and returns to the dashboard.

Press **Ctrl+C** to stop watching.

## Build and run

Requires Python 3.10+.

Install dependencies (recommended — this is what enables cross-platform MP3
playback, and is required for MP3 on macOS/Linux):

```powershell
pip install -r requirements.txt
```

Then run any command:

```powershell
python alarm.py help
python alarm.py version
python alarm.py add "7:30 AM" --label "Wake up"
python alarm.py add 19:05
python alarm.py list
python alarm.py set_tune 1 tune1.mp3
python alarm.py watch
```

The app still runs without installing anything: on Windows MP3 plays via the
built-in `winmm` fallback, and on any platform a missing audio backend falls back
to the terminal beep. `requirements.txt` also installs `pytest` for the tests.

### Running the tests

```powershell
python -m pytest
```

Tunes live in the `alarm_tunes/` folder at the project root; drop additional
`.mp3` files there and they'll show up in `set_tune`.
