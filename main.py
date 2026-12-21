"""Backwards-compatible entry point.

    python main.py                 -> summary of rez.pdf
    python main.py plot --show     -> same as `ubb-admission plot --show`

See README.md for every command.
"""

from ubb_admission.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
