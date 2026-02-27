"""HTTP fetching and HTML extraction/cleaning logic."""

from __future__ import annotations

import hashlib
import io
import logging
import mimetypes
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup, Comment, Tag
from ebooklib import epub
from readability import Document
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

try:
    from PIL import Image

    HAS_PIL = True
except ImportError:
    HAS_PIL = False


# ---------------------------------------------------------------------------
# HTTP headers and cleanup rules
# ---------------------------------------------------------------------------

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

_UNWANTED_TAGS = {
    "script",
    "style",
    "noscript",
    "iframe",
    "object",
    "embed",
    "form",
    "button",
    "input",
    "select",
    "textarea",
    "nav",
    "aside",
    "footer",
    "header",
    "advertisement",
}

_UNWANTED_ATTRS = {
    "onclick",
    "onload",
    "onerror",
    "class",
    "id",
    "style",
    "data-src-retina",
    "data-original",
    "loading",
    "decoding",
    "fetchpriority",
    "sizes",
    "crossorigin",
    "referrerpolicy",
}

_ALLOWED_TAG_ATTRS = {
    "src",
    "href",
    "alt",
    "title",
    "colspan",
    "rowspan",
    "width",
    "height",
}


# ---------------------------------------------------------------------------
# Fetch + parse pipeline
# ---------------------------------------------------------------------------

class PageFetcher:
    """Fetches and parses article content from URLs."""

    def __init__(self, *, timeout: int, retries: int, logger: logging.Logger) -> None:
        self.timeout = timeout
        self.logger = logger
        self.session = self._make_session(retries=retries)

    def close(self) -> None:
        """Close the underlying HTTP session."""
        self.session.close()

    def fetch_page(self, url: str) -> tuple[str, str]:
        """Fetch a URL and return `(html, final_url)` after redirects."""
        response = self.session.get(url, timeout=self.timeout, allow_redirects=True)
        response.raise_for_status()
        response.encoding = response.apparent_encoding
        return response.text, str(response.url)

    def fetch_binary(self, url: str) -> tuple[bytes, str] | None:
        """Fetch a binary resource and return `(bytes, mime_type)` when available."""
        try:
            response = self.session.get(url, timeout=self.timeout, allow_redirects=True)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "").split(";")[0].strip()
            if not content_type:
                ext = Path(urlparse(url).path).suffix.lower()
                content_type = mimetypes.types_map.get(ext, "image/jpeg")
            return response.content, content_type
        except Exception as exc:
            self.logger.debug("Image download failed for %s: %s", url, exc)
            return None

    @staticmethod
    def extract_article(html: str, url: str) -> tuple[str, str]:
        """Extract article title and main body HTML using readability."""
        doc = Document(html)
        title = doc.short_title() or doc.title() or urlparse(url).netloc
        body = doc.summary(html_partial=True)
        return title.strip(), body

    def clean_html(
        self,
        raw_html: str,
        *,
        base_url: str,
        book: epub.EpubBook,
        image_cache: dict[str, str],
    ) -> str:
        """Sanitize article HTML and inline/normalize images for EPUB."""
        soup = BeautifulSoup(raw_html, "lxml")

        # Remove comments and noisy tags before rewriting media/links.
        for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
            comment.extract()

        for tag in soup.find_all(_UNWANTED_TAGS):
            tag.decompose()

        for img in soup.find_all("img"):
            srcset = img.get("srcset", "")
            if srcset and not img.get("src"):
                # Keep the highest-resolution candidate from srcset.
                candidates = [item.strip().split()[0] for item in srcset.split(",") if item.strip()]
                if candidates:
                    img["src"] = candidates[-1]
            if "srcset" in img.attrs:
                del img.attrs["srcset"]

        self._process_images(soup=soup, base_url=base_url, book=book, image_cache=image_cache)

        for anchor in soup.find_all("a", href=True):
            anchor["href"] = urljoin(base_url, anchor["href"])

        for tag in soup.find_all(True):
            if tag.name == "img":
                continue
            for attr in list(tag.attrs.keys()):
                if attr in _UNWANTED_ATTRS:
                    del tag.attrs[attr]

        for tag in soup.find_all(["p", "div", "span"]):
            if not tag.get_text(strip=True) and not tag.find("img"):
                tag.decompose()

        body = soup.find("body")
        # Return body-inner HTML to avoid nested <body> tags in chapter content.
        return body.decode_contents() if body else str(soup)

    def _process_images(
        self,
        *,
        soup: BeautifulSoup,
        base_url: str,
        book: epub.EpubBook,
        image_cache: dict[str, str],
    ) -> None:
        for img in soup.find_all("img"):
            src = (
                img.get("data-src")
                or img.get("data-lazy-src")
                or img.get("data-original")
                or img.get("src", "")
            ).strip()

            if not src:
                img.decompose()
                continue

            if _is_tracking_pixel(img):
                img.decompose()
                continue

            if src.startswith("data:"):
                continue

            absolute_url = urljoin(base_url, src)
            if absolute_url in image_cache:
                # Reuse already-downloaded image resources across chapters.
                img["src"] = image_cache[absolute_url]
                _sanitize_tag_attrs(img)
                continue

            binary_result = self.fetch_binary(absolute_url)
            if binary_result is None:
                img.decompose()
                continue

            data, mime_type = binary_result
            data = _resize_image_if_needed(data, mime_type)

            image_name = _image_epub_path(absolute_url=absolute_url, mime_type=mime_type)
            image_item = epub.EpubItem(
                uid=f"img_{hashlib.md5(absolute_url.encode('utf-8')).hexdigest()[:10]}",
                file_name=image_name,
                media_type=mime_type,
                content=data,
            )
            book.add_item(image_item)
            image_cache[absolute_url] = image_name

            img["src"] = image_name
            _sanitize_tag_attrs(img)
            _wrap_with_figure(soup, img)

    @staticmethod
    def _make_session(retries: int) -> requests.Session:
        session = requests.Session()
        session.headers.update(HEADERS)

        # Retry only idempotent methods and common transient HTTP failures.
        retry_policy = Retry(
            total=retries,
            read=retries,
            connect=retries,
            backoff_factor=0.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET", "HEAD"}),
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry_policy, pool_connections=20, pool_maxsize=20)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session


# ---------------------------------------------------------------------------
# HTML/image utility helpers
# ---------------------------------------------------------------------------

def _sanitize_tag_attrs(tag: Tag) -> None:
    for attr in list(tag.attrs.keys()):
        if attr not in _ALLOWED_TAG_ATTRS:
            del tag.attrs[attr]


def _is_tracking_pixel(img: Tag) -> bool:
    width = img.get("width", "")
    height = img.get("height", "")
    try:
        return int(width) <= 2 or int(height) <= 2
    except (TypeError, ValueError):
        return False


def _resize_image_if_needed(data: bytes, mime_type: str) -> bytes:
    if not HAS_PIL or mime_type not in {"image/jpeg", "image/png", "image/gif"}:
        return data

    try:
        image = Image.open(io.BytesIO(data))
        max_dimension = 1600
        if image.width <= max_dimension and image.height <= max_dimension:
            return data

        # Downscale very large images to reduce EPUB size and device issues.
        image.thumbnail((max_dimension, max_dimension), Image.LANCZOS)
        buffer = io.BytesIO()
        output_format = "JPEG" if mime_type == "image/jpeg" else image.format or "PNG"
        image.save(buffer, format=output_format)
        return buffer.getvalue()
    except Exception:
        return data


def _image_epub_path(*, absolute_url: str, mime_type: str) -> str:
    url_hash = hashlib.md5(absolute_url.encode("utf-8")).hexdigest()[:10]
    ext = mimetypes.guess_extension(mime_type) or ".jpg"
    if ext in {".jpe", ".jpeg"}:
        ext = ".jpg"
    return f"images/{url_hash}{ext}"


def _wrap_with_figure(soup: BeautifulSoup, img: Tag) -> None:
    parent_name = img.parent.name if img.parent else None
    if parent_name in {"figure", "p", "a"}:
        return

    figure = soup.new_tag("figure")
    img.replace_with(figure)
    figure.append(img)

    alt_text = img.get("alt", "").strip()
    if not alt_text:
        return

    caption = soup.new_tag("figcaption")
    caption.string = alt_text
    figure.append(caption)
