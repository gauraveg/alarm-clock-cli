#!/usr/bin/env python
"""Entry point for the terminal alarm clock.

Usage: python alarm.py <command> [arguments]
Run `python alarm.py help` for the full list of commands.
"""

import sys

from alarm_clock.cli import main

if __name__ == "__main__":
    sys.exit(main())
