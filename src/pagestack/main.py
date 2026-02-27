"""Backward-compatible entrypoint module for PageStack."""

from __future__ import annotations

import sys
from pathlib import Path

# Allow `python src/pagestack/main.py ...` during local development.
if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pagestack.cli import main


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
