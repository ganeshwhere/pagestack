# PageStack

PageStack converts a list of URLs into a single EPUB so you can read web content offline on your e-reader.

## Install

```bash
pip install pagestack
```

Or from source:

```bash
pip install -r requirements.txt
pip install -e .
```

## Docker

Make sure Docker Desktop is running first.

Build image:

```bash
docker build -t pagestack:latest .
```

Run (mount current folder so input/output files are shared):

```bash
docker run --rm -v "$(pwd)":/work -w /work pagestack:latest examples/urls.txt output.epub
```

Dry run in Docker:

```bash
docker run --rm -v "$(pwd)":/work -w /work pagestack:latest examples/urls.txt --dry-run
```

If your network uses a custom corporate/proxy CA, pass your cert bundle path:

```bash
docker run --rm \
  -e REQUESTS_CA_BUNDLE=/path/to/ca.pem \
  -e SSL_CERT_FILE=/path/to/ca.pem \
  -v "$(pwd)":/work -w /work pagestack:latest examples/urls.txt output.epub
```

## Makefile Shortcuts

```bash
make install
make dry-run
make run OUTPUT=my-book.epub
make docker-build
make docker-dry-run
make docker-run OUTPUT=my-book.epub
make compose-build
make compose-dry-run
make compose-run OUTPUT=my-book.epub
make best-build
make best-dry-run
make best OUTPUT=my-book.epub
```

## Recommended (Best)

```bash
make best-build
make best-dry-run
make best OUTPUT=my-book.epub ARGS="--config examples/config.yaml --verbose"
```

## Docker Compose

Build compose service:

```bash
docker compose build pagestack
```

Run dry-run:

```bash
docker compose run --rm pagestack examples/urls.txt --dry-run
```

Generate EPUB:

```bash
docker compose run --rm pagestack examples/urls.txt output.epub
```

## Usage

Basic usage (backward-compatible):

```bash
pagestack examples/urls.txt
pagestack examples/urls.txt my-reading-list.epub
```

Using modern output flag form:

```bash
pagestack examples/urls.txt -o my-reading-list.epub
```

With metadata overrides:

```bash
pagestack examples/urls.txt uber-schemaless.epub \
  --title "Uber Schemaless - Blogs" \
  --author "Uber Engineering"
```

Dry run (validate + preview, no EPUB generated):

```bash
pagestack examples/urls.txt --dry-run
```

Verbose mode:

```bash
pagestack examples/urls.txt --verbose
```

Use config defaults:

```bash
pagestack examples/urls.txt --config examples/config.yaml
```

## CLI Options

```text
positional:
  urls_file                 Path to text file containing URLs
  output                    Optional output EPUB filename (legacy positional)

optional:
  -o, --output-file PATH   Preferred output EPUB filename flag
  --title TEXT              Book title
  --author TEXT             Author metadata
  --timeout INT             HTTP timeout in seconds
  --retries INT             HTTP retries
  --config PATH             YAML config path
  --dry-run                 Validate and preview inputs only
  --verbose                 Enable detailed logs
```

## Example Config

See [`examples/config.yaml`](examples/config.yaml):

```yaml
title: "Engineering Weekly"
author: "PageStack"
output: "engineering-weekly.epub"
timeout: 30
retries: 2
```

## Project Structure

```text
src/pagestack/
  cli.py            # argparse entrypoint and orchestration
  config.py         # YAML config parsing and validation
  fetcher.py        # HTTP fetch, readability extract, HTML/image cleaning
  epub_builder.py   # EPUB assembly, progress flow, final write spinner
  logging_utils.py  # rich logging setup
  url_utils.py      # URL loading/validation/default naming
  main.py           # backward-compatible entrypoint wrapper
```

## Output Summary

After each run, PageStack prints:

- Total URLs processed
- Successful chapters
- Failed URLs
- Output file location
- Total time taken

## License

MIT
