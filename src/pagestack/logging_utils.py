"""Logging configuration helpers."""

from __future__ import annotations

import logging


# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

def configure_logging(verbose: bool) -> logging.Logger:
    """Configure and return the package logger."""
    logger = logging.getLogger("pagestack")
    logger.handlers.clear()
    logger.propagate = False

    level = logging.DEBUG if verbose else logging.INFO
    logger.setLevel(level)

    try:
        from rich.logging import RichHandler

        # Rich gives level colors and clearer tracebacks for verbose mode.
        handler: logging.Handler = RichHandler(
            show_time=False,
            show_level=True,
            show_path=verbose,
            rich_tracebacks=verbose,
            markup=True,
        )
        handler.setFormatter(logging.Formatter("%(message)s"))
    except ImportError:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))

    handler.setLevel(level)
    logger.addHandler(handler)

    return logger
