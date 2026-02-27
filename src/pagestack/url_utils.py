"""URL and file utility helpers for PageStack."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

_FILENAME_SANITIZE_PATTERN = re.compile(r"[^\w\-.]")


# ---------------------------------------------------------------------------
# URL file + validation helpers
# ---------------------------------------------------------------------------

def read_urls(path: Path) -> list[str]:
    """Read URLs from a text file, skipping blank/commented lines."""
    lines = path.read_text(encoding="utf-8").splitlines()
    urls: list[str] = []
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        urls.append(line)
    return urls


def validate_url(url: str) -> tuple[bool, str | None]:
    """Validate URL format for HTTP(S) fetchability."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return False, "URL must start with http:// or https://"
    if not parsed.netloc:
        return False, "URL is missing a hostname"
    return True, None


def split_valid_urls(urls: Iterable[str]) -> tuple[list[str], list[tuple[str, str]]]:
    """Split a URL list into valid URLs and invalid entries with reasons."""
    valid: list[str] = []
    invalid: list[tuple[str, str]] = []
    for url in urls:
        ok, reason = validate_url(url)
        if ok:
            valid.append(url)
            continue
        invalid.append((url, reason or "Invalid URL"))
    return valid, invalid


# ---------------------------------------------------------------------------
# Naming defaults
# ---------------------------------------------------------------------------

def default_title() -> str:
    """Generate default book title."""
    return f"Web Articles — {datetime.now().strftime('%Y-%m-%d')}"


def default_output_filename(title: str) -> str:
    """Generate a filesystem-safe output filename from title."""
    safe_name = _FILENAME_SANITIZE_PATTERN.sub("_", title)
    if not safe_name.endswith(".epub"):
        safe_name += ".epub"
    return safe_name
