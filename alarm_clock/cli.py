"""Argparse wiring: parse the subcommand and dispatch to a handler."""

from __future__ import annotations

import argparse

from . import commands
from . import watch as watch_mod
from .storage import Storage


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="alarm",
        description="A terminal-only daily alarm clock.",
    )
    parser.add_argument(
        "-V", "--version", action="store_true",
        help="Show the app version and exit.",
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("help", help="Show all commands.")
    sub.add_parser("version", help="Show the app version.")
    sub.add_parser("list", help="List all alarms.")

    p_add = sub.add_parser("add", help="Add an alarm (12h or 24h time).")
    p_add.add_argument("time", help="Time, e.g. 07:30, 19:05, '7:30 AM'.")
    p_add.add_argument("--label", default="", help="Optional label.")

    p_remove = sub.add_parser("remove", help="Remove an alarm by id.")
    p_remove.add_argument("id", type=int)

    p_clear = sub.add_parser("clear", help="Remove all alarms.")
    p_clear.add_argument("--yes", action="store_true", help="Skip confirmation.")

    p_enable = sub.add_parser("enable", help="Enable an alarm by id.")
    p_enable.add_argument("id", type=int)

    p_disable = sub.add_parser("disable", help="Disable an alarm by id.")
    p_disable.add_argument("id", type=int)

    p_tune = sub.add_parser("set_tune", help="Set an alarm's tune.")
    p_tune.add_argument("id", type=int)
    p_tune.add_argument("tune", nargs="?", help="Tune filename or list number.")
    p_tune.add_argument("--beep", action="store_true", help="Reset to terminal beep.")

    p_edit = sub.add_parser("edit", help="Edit an alarm's time/label.")
    p_edit.add_argument("id", type=int)
    p_edit.add_argument("--time", help="New time (12h or 24h).")
    p_edit.add_argument("--label", help="New label.")

    p_preview = sub.add_parser("preview", help="Play an alarm's tune now.")
    p_preview.add_argument("id", type=int)

    p_watch = sub.add_parser("watch", help="Run the live clock and ring alarms.")
    p_watch.add_argument("--snooze", type=int, default=9,
                         help="Snooze length in minutes (default 9).")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    storage = Storage()
    command = args.command

    if args.version:
        print(commands.cmd_version())
    elif command in (None, "help"):
        print(commands.cmd_help())
    elif command == "version":
        print(commands.cmd_version())
    elif command == "list":
        print(commands.cmd_list(storage))
    elif command == "add":
        print(commands.cmd_add(storage, args.time, args.label))
    elif command == "remove":
        print(commands.cmd_remove(storage, args.id))
    elif command == "clear":
        if not args.yes:
            reply = input("Remove ALL alarms? [y/N] ").strip().lower()
            if reply not in ("y", "yes"):
                print("Cancelled.")
                return 0
        print(commands.cmd_clear(storage))
    elif command == "enable":
        print(commands.cmd_set_enabled(storage, args.id, True))
    elif command == "disable":
        print(commands.cmd_set_enabled(storage, args.id, False))
    elif command == "set_tune":
        print(commands.cmd_set_tune(storage, args.id, args.tune, args.beep))
    elif command == "edit":
        print(commands.cmd_edit(storage, args.id, args.time, args.label))
    elif command == "preview":
        print(commands.cmd_preview(storage, args.id))
    elif command == "watch":
        watch_mod.watch(storage, args.snooze)

    return 0
