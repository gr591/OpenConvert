"""Ebook converter using ebooklib and pypandoc.

Supported: EPUB → TXT, HTML, PDF, DOCX, MD

To add a new ebook format or conversion route, extend _PAIRS and add a
matching branch in the convert() method.
"""

import re
import shutil
from pathlib import Path
from typing import Any, Callable

from openconvert.core.base_converter import BaseConverter, Category, ConversionOption, FormatInfo
from openconvert.core.registry import registry

try:
    import ebooklib
    from ebooklib import epub
    HAS_EBOOKLIB = True
except ImportError:
    ebooklib = epub = None
    HAS_EBOOKLIB = False

try:
    import pypandoc
    HAS_PYPANDOC = True
except ImportError:
    pypandoc = None
    HAS_PYPANDOC = False

HAS_PANDOC = shutil.which("pandoc") is not None

FORMATS = {
    "epub": FormatInfo("epub", "EPUB Ebook", Category.EBOOK, "application/epub+zip"),
    "mobi": FormatInfo("mobi", "MOBI Ebook", Category.EBOOK, "application/x-mobipocket-ebook"),
}

_TAG_RE = re.compile(r"<[^>]+>")

_PAIRS: list[tuple[str, str]] = []
if HAS_EBOOKLIB:
    _PAIRS += [("epub", "txt"), ("epub", "html")]
if HAS_PYPANDOC and HAS_PANDOC:
    _PAIRS += [("epub", "pdf"), ("epub", "docx"), ("epub", "md")]


def _epub_extract_text(source: Path) -> str:
    book = epub.read_epub(str(source))
    parts = []
    for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
        raw = item.get_content().decode("utf-8", errors="replace")
        clean = _TAG_RE.sub("", raw)
        clean = re.sub(r"\s+", " ", clean).strip()
        if clean:
            parts.append(clean)
    return "\n\n".join(parts)


def _epub_extract_html(source: Path) -> str:
    book = epub.read_epub(str(source))
    parts = []
    for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
        parts.append(item.get_content().decode("utf-8", errors="replace"))
    return "<html><body>\n" + "\n".join(parts) + "\n</body></html>"


class EbookConverter(BaseConverter):
    def name(self) -> str:
        return "Ebook Converter (ebooklib)"

    def category(self) -> Category:
        return Category.EBOOK

    def supported_conversions(self) -> list[tuple[str, str]]:
        return _PAIRS

    def validate_dependencies(self) -> tuple[bool, str]:
        if not HAS_EBOOKLIB:
            return False, "Install ebooklib: pip install ebooklib"
        return True, ""

    def convert(
        self,
        source: Path,
        target: Path,
        options: dict[str, Any] | None = None,
        progress: Callable[[float, str], None] | None = None,
    ) -> Path:
        options = options or {}
        tgt_ext = target.suffix.lstrip(".").lower()

        if progress:
            progress(0.2, "Reading ebook...")

        if tgt_ext == "txt":
            target.write_text(_epub_extract_text(source), encoding="utf-8")
        elif tgt_ext == "html":
            target.write_text(_epub_extract_html(source), encoding="utf-8")
        elif HAS_PYPANDOC and HAS_PANDOC:
            if progress:
                progress(0.5, f"Converting to {tgt_ext.upper()} via Pandoc...")
            fmt_map = {"md": "markdown", "txt": "plain", "pdf": "pdf", "docx": "docx", "html": "html"}
            pypandoc.convert_file(str(source), fmt_map.get(tgt_ext, tgt_ext), outputfile=str(target))
        else:
            raise RuntimeError(f"Cannot convert EPUB → {tgt_ext}. Install Pandoc for full support.")

        if progress:
            progress(1.0, "Done")
        return target


# ── Registration ─────────────────────────────────────────────────────────────
_converter = EbookConverter()
for _ext, _info in FORMATS.items():
    registry.register_format(_ext, _info)
for _src, _tgt in _converter.supported_conversions():
    registry.register(_converter, _src, _tgt)
