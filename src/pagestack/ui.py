"""Terminal UI helpers with graceful fallback when rich is unavailable."""

from __future__ import annotations

import re
from contextlib import contextmanager
from typing import Iterator

_RICH_MARKUP_PATTERN = re.compile(r"\[(?:/?[a-zA-Z0-9 _=-]+|/)\]")


# ---------------------------------------------------------------------------
# Rich console or plain fallback
# ---------------------------------------------------------------------------

try:
    from rich.console import Console  # type: ignore
except ImportError:

    class Console:  # type: ignore[no-redef]
        """Minimal Console fallback with `print` and `status` compatibility."""

        def print(self, *objects: object, **_: object) -> None:
            # Strip simple Rich markup tokens when Rich is not installed.
            rendered = " ".join(str(obj) for obj in objects)
            print(_RICH_MARKUP_PATTERN.sub("", rendered))

        @contextmanager
        def status(self, status: str, spinner: str | None = None) -> Iterator[None]:
            del spinner
            self.print(status)
            yield
