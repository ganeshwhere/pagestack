"""Configuration loading and merge utilities for PageStack."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


class ConfigError(Exception):
    """Raised when configuration file parsing or validation fails."""


@dataclass(slots=True)
class PageStackConfig:
    """Runtime configuration values for PageStack."""

    title: str | None = None
    author: str = "PageStack"
    output: str | None = None
    timeout: int = 30
    retries: int = 2


# ---------------------------------------------------------------------------
# Public config API
# ---------------------------------------------------------------------------

def load_config(path: Path | None) -> PageStackConfig:
    """Load config from YAML file or return defaults when no path is provided."""
    if path is None:
        return PageStackConfig()

    if not path.exists():
        raise ConfigError(f"Config file not found: {path}")

    try:
        import yaml
    except ImportError as exc:
        raise ConfigError(
            "PyYAML is required for --config support. Install with `pip install pyyaml`."
        ) from exc

    try:
        parsed = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ConfigError(f"Failed to read config file {path}: {exc}") from exc

    if parsed is None:
        parsed = {}
    if not isinstance(parsed, dict):
        raise ConfigError(
            f"Config file {path} must contain a YAML mapping (key/value object)."
        )

    return _parse_config(parsed, path)


def merge_config(
    base: PageStackConfig,
    *,
    title: str | None,
    author: str | None,
    output: str | None,
    timeout: int | None,
    retries: int | None,
) -> PageStackConfig:
    """Merge CLI overrides into loaded config values."""
    merged = PageStackConfig(
        title=title if title is not None else base.title,
        author=author if author is not None else base.author,
        output=output if output is not None else base.output,
        timeout=timeout if timeout is not None else base.timeout,
        retries=retries if retries is not None else base.retries,
    )
    _validate_timeout(merged.timeout, field_name="timeout")
    _validate_retries(merged.retries, field_name="retries")
    if not merged.author.strip():
        raise ConfigError("author cannot be empty.")
    return merged


# ---------------------------------------------------------------------------
# Parsing + validation helpers
# ---------------------------------------------------------------------------

def _parse_config(raw: dict[str, Any], path: Path) -> PageStackConfig:
    allowed = {"title", "author", "output", "timeout", "retries"}
    unknown_keys = sorted(set(raw).difference(allowed))
    if unknown_keys:
        joined = ", ".join(unknown_keys)
        raise ConfigError(f"Unknown key(s) in {path}: {joined}")

    title = _as_optional_str(raw.get("title"), "title")
    author = _as_optional_str(raw.get("author"), "author") or "PageStack"
    output = _as_optional_str(raw.get("output"), "output")
    timeout = _as_int(raw.get("timeout"), "timeout", default=30)
    retries = _as_int(raw.get("retries"), "retries", default=2)

    _validate_timeout(timeout, field_name="timeout")
    _validate_retries(retries, field_name="retries")
    if not author.strip():
        raise ConfigError(f"Invalid value for 'author' in {path}: cannot be empty.")

    return PageStackConfig(
        title=title,
        author=author,
        output=output,
        timeout=timeout,
        retries=retries,
    )


def _as_optional_str(value: Any, field_name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ConfigError(f"Config field '{field_name}' must be a string.")
    stripped = value.strip()
    return stripped if stripped else None


def _as_int(value: Any, field_name: str, default: int) -> int:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"Config field '{field_name}' must be an integer.")
    return value


def _validate_timeout(value: int, field_name: str) -> None:
    if value <= 0:
        raise ConfigError(f"{field_name} must be > 0.")


def _validate_retries(value: int, field_name: str) -> None:
    if value < 0:
        raise ConfigError(f"{field_name} must be >= 0.")
