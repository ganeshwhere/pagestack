"""CLI entrypoint and orchestration for PageStack."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from pagestack.config import ConfigError, merge_config, load_config
from pagestack.logging_utils import configure_logging
from pagestack.ui import Console
from pagestack.url_utils import default_output_filename, default_title, read_urls, split_valid_urls

if TYPE_CHECKING:
    from pagestack.epub_builder import BuildResult


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    """Construct CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="PageStack: Convert a list of URLs to a single EPUB file.",
    )
    parser.add_argument("urls_file", help="Path to text file with one URL per line")
    parser.add_argument(
        "output",
        nargs="?",
        default=None,
        help="Output EPUB filename (backward-compatible positional argument)",
    )
    parser.add_argument(
        "-o",
        "--output-file",
        dest="output_file",
        default=None,
        help="Output EPUB filename (preferred flag form)",
    )
    parser.add_argument("--title", default=None, help="Book title")
    parser.add_argument("--author", default=None, help="Author metadata in the EPUB")
    parser.add_argument("--timeout", type=int, default=None, help="HTTP request timeout in seconds")
    parser.add_argument("--retries", type=int, default=None, help="Number of retries for failed requests")
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to YAML config file with defaults",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate URLs and show what would be included without writing EPUB",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable detailed processing logs",
    )
    parser.add_argument("--version", action="version", version="pagestack 0.2.0")
    return parser


# ---------------------------------------------------------------------------
# Main CLI flow
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    """CLI main function."""
    parser = build_parser()
    args = parser.parse_args(argv)
    console = Console()
    logger = configure_logging(args.verbose)

    try:
        file_config = load_config(args.config)
        runtime_config = merge_config(
            file_config,
            title=_normalize_optional_str(args.title),
            author=_normalize_optional_str(args.author),
            output=_normalize_optional_str(args.output_file) or _normalize_optional_str(args.output),
            timeout=args.timeout,
            retries=args.retries,
        )
    except ConfigError as exc:
        console.print(f"[bold red]Error:[/] {exc}")
        return 2

    urls_file = Path(args.urls_file)
    if not urls_file.exists():
        console.print(f"[bold red]Error:[/] URLs file not found: {urls_file}")
        return 2

    try:
        raw_urls = read_urls(urls_file)
    except OSError as exc:
        console.print(f"[bold red]Error:[/] Unable to read URL file: {exc}")
        return 2

    if not raw_urls:
        console.print("[bold red]Error:[/] No URLs found in file.")
        return 2

    valid_urls, invalid_urls = split_valid_urls(raw_urls)
    if invalid_urls:
        # Keep going with valid URLs; report bad entries so users can fix inputs.
        console.print(f"[yellow]Warning:[/] {len(invalid_urls)} invalid URL(s) will be skipped.")
        if args.verbose:
            for url, reason in invalid_urls:
                console.print(f"  [yellow]- {url}[/] ({reason})")

    book_title = runtime_config.title or default_title()
    output_name = runtime_config.output or default_output_filename(book_title)
    output_path = Path(output_name)

    _print_plan(
        console=console,
        title=book_title,
        author=runtime_config.author,
        output_path=output_path,
        valid_count=len(valid_urls),
        total_count=len(raw_urls),
        dry_run=args.dry_run,
    )

    if args.dry_run:
        _print_dry_run_details(console=console, valid_urls=valid_urls)
        return 0 if valid_urls else 1

    if not valid_urls:
        console.print("[bold red]Error:[/] No valid URLs to process.")
        return 1

    try:
        # Lazy import keeps `--help`/`--dry-run` usable even when heavy deps
        # like `ebooklib` are not installed in the current environment.
        from pagestack.epub_builder import build_epub

        result = build_epub(
            urls=valid_urls,
            output_path=output_path,
            title=book_title,
            author=runtime_config.author,
            timeout=runtime_config.timeout,
            retries=runtime_config.retries,
            verbose=args.verbose,
            logger=logger,
            console=console,
        )
    except Exception as exc:
        if args.verbose:
            logger.exception("EPUB generation failed")
        console.print(f"[bold red]Error:[/] Failed to generate EPUB: {exc}")
        return 1

    _print_summary(console=console, result=result)
    return 0 if result.succeeded > 0 else 1


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def _normalize_optional_str(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


def _print_plan(
    *,
    console: Console,
    title: str,
    author: str,
    output_path: Path,
    valid_count: int,
    total_count: int,
    dry_run: bool,
) -> None:
    console.print(f"[cyan]Title:[/] {title}")
    console.print(f"[cyan]Author:[/] {author}")
    console.print(f"[cyan]Output:[/] {output_path}")
    console.print(f"[cyan]URLs:[/] {valid_count}/{total_count} valid")
    if dry_run:
        console.print("[bold yellow]Dry run mode enabled. No EPUB file will be generated.[/]")


def _print_dry_run_details(*, console: Console, valid_urls: list[str]) -> None:
    if not valid_urls:
        console.print("[bold red]Dry run result:[/] No valid URLs would be included.")
        return

    console.print("[bold green]Dry run result:[/] The following URLs would be included:")
    for index, url in enumerate(valid_urls, start=1):
        console.print(f"  {index}. {url}")


def _print_summary(*, console: Console, result: BuildResult) -> None:
    console.print("")
    console.print("[bold]Summary[/]")
    console.print(f"Total URLs processed: {result.total_urls}")
    console.print(f"Successful chapters: {result.succeeded}")
    console.print(f"Failed URLs: {len(result.failed_urls)}")
    if result.failed_urls:
        for url in result.failed_urls:
            console.print(f"  [yellow]- {url}[/]")
    if result.output_path:
        console.print(f"[green]Output file:[/] {result.output_path.resolve()}")
    console.print(f"Time taken: {result.elapsed_seconds:.2f}s")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
