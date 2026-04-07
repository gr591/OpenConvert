"""Document format converter using pypandoc, python-docx, and fpdf2.

Supported formats: DOCX, PDF, HTML, MD, TXT, RTF, ODT, RST, TEX, EPUB

To add a new document format:
  1. Add an entry to FORMATS
  2. Add the extension to _ALL_EXTS
  3. Add the Pandoc format name to _PANDOC_FMT
  4. Optionally add a fallback path to _FALLBACK_PAIRS / _fallback_convert
"""

import shutil
from pathlib import Path
from typing import Any, Callable

from openconvert.core.base_converter import BaseConverter, Category, ConversionOption, FormatInfo
from openconvert.core.registry import registry

HAS_PANDOC = shutil.which("pandoc") is not None

try:
    import pypandoc
    HAS_PYPANDOC = True
except ImportError:
    pypandoc = None
    HAS_PYPANDOC = False

try:
    import docx
    HAS_DOCX = True
except ImportError:
    docx = None
    HAS_DOCX = False

try:
    from fpdf import FPDF
    HAS_FPDF = True
except ImportError:
    FPDF = None
    HAS_FPDF = False

try:
    import markdown as md_lib
    HAS_MARKDOWN = True
except ImportError:
    md_lib = None
    HAS_MARKDOWN = False

FORMATS = {
    "docx": FormatInfo("docx", "Word Document",       Category.DOCUMENT, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    "pdf":  FormatInfo("pdf",  "PDF Document",        Category.DOCUMENT, "application/pdf"),
    "html": FormatInfo("html", "HTML Document",       Category.DOCUMENT, "text/html"),
    "md":   FormatInfo("md",   "Markdown",            Category.DOCUMENT, "text/markdown"),
    "txt":  FormatInfo("txt",  "Plain Text",          Category.DOCUMENT, "text/plain"),
    "rtf":  FormatInfo("rtf",  "Rich Text Format",    Category.DOCUMENT, "application/rtf"),
    "odt":  FormatInfo("odt",  "OpenDocument Text",   Category.DOCUMENT, "application/vnd.oasis.opendocument.text"),
    "rst":  FormatInfo("rst",  "reStructuredText",    Category.DOCUMENT, "text/x-rst"),
    "tex":  FormatInfo("tex",  "LaTeX Document",      Category.DOCUMENT, "application/x-tex"),
    "epub": FormatInfo("epub", "EPUB Document",       Category.DOCUMENT, "application/epub+zip"),
}

_ALL_EXTS = list(FORMATS.keys())

_PANDOC_FMT = {
    "docx": "docx", "pdf": "pdf", "html": "html",
    "md": "markdown", "txt": "plain", "rtf": "rtf",
    "odt": "odt", "rst": "rst", "tex": "latex", "epub": "epub",
}

# Fallback pairs that work without Pandoc
_FALLBACK_PAIRS: set[tuple[str, str]] = set()
if HAS_DOCX:
    _FALLBACK_PAIRS |= {("docx", "txt"), ("docx", "md")}
    if HAS_FPDF:
        _FALLBACK_PAIRS |= {("docx", "pdf"), ("txt", "pdf"), ("md", "pdf")}
if HAS_FPDF:
    _FALLBACK_PAIRS.add(("txt", "pdf"))
if HAS_MARKDOWN:
    _FALLBACK_PAIRS.add(("md", "html"))


def _pandoc_convert(source, target, src_ext, tgt_ext, options):
    src_fmt = _PANDOC_FMT.get(src_ext, src_ext)
    tgt_fmt = _PANDOC_FMT.get(tgt_ext, tgt_ext)
    extra = []
    if tgt_ext == "pdf":
        extra.append(f"--variable=geometry:margin={options.get('margin', '1in')}")
    pypandoc.convert_file(str(source), tgt_fmt, format=src_fmt,
                          outputfile=str(target), extra_args=extra)


def _fallback_convert(source, target, src_ext, tgt_ext, options):
    if src_ext == "docx" and HAS_DOCX:
        doc = docx.Document(str(source))
        text = "\n".join(p.text for p in doc.paragraphs)
    elif src_ext in ("txt", "md"):
        text = source.read_text(encoding="utf-8")
    else:
        raise ValueError(f"No fallback for {src_ext} → {tgt_ext}. Install Pandoc.")

    if tgt_ext in ("txt", "md"):
        target.write_text(text, encoding="utf-8")
    elif tgt_ext == "html" and src_ext == "md" and HAS_MARKDOWN:
        target.write_text(md_lib.markdown(text), encoding="utf-8")
    elif tgt_ext == "pdf" and HAS_FPDF:
        pdf = FPDF()
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.set_font("Helvetica", size=int(options.get("font_size", 12)))
        for line in text.split("\n"):
            pdf.multi_cell(0, 6, line)
        pdf.output(str(target))
    else:
        raise ValueError(f"No fallback for {src_ext} → {tgt_ext}. Install Pandoc.")


class PandocDocumentConverter(BaseConverter):
    def name(self) -> str:
        return "Document Converter (Pandoc)"

    def category(self) -> Category:
        return Category.DOCUMENT

    def supported_conversions(self) -> list[tuple[str, str]]:
        pairs = []
        for src in _ALL_EXTS:
            for tgt in _ALL_EXTS:
                if src == tgt:
                    continue
                if HAS_PYPANDOC and HAS_PANDOC:
                    pairs.append((src, tgt))
                elif (src, tgt) in _FALLBACK_PAIRS:
                    pairs.append((src, tgt))
        return pairs

    def get_options(self, source_ext: str, target_ext: str) -> list[ConversionOption]:
        if target_ext.lower() == "pdf":
            return [ConversionOption(
                name="font_size", label="Font Size", type="int",
                default=12, min_val=8, max_val=24,
            )]
        return []

    def validate_dependencies(self) -> tuple[bool, str]:
        if not HAS_PYPANDOC and not _FALLBACK_PAIRS:
            return False, "Install pypandoc and Pandoc for document conversion"
        return True, ""

    def convert(
        self,
        source: Path,
        target: Path,
        options: dict[str, Any] | None = None,
        progress: Callable[[float, str], None] | None = None,
    ) -> Path:
        options = options or {}
        src_ext = source.suffix.lstrip(".").lower()
        tgt_ext = target.suffix.lstrip(".").lower()

        if progress:
            progress(0.2, f"Converting {src_ext.upper()} → {tgt_ext.upper()}...")

        if HAS_PYPANDOC and HAS_PANDOC:
            try:
                _pandoc_convert(source, target, src_ext, tgt_ext, options)
            except Exception:
                if (src_ext, tgt_ext) in _FALLBACK_PAIRS:
                    _fallback_convert(source, target, src_ext, tgt_ext, options)
                else:
                    raise
        elif (src_ext, tgt_ext) in _FALLBACK_PAIRS:
            _fallback_convert(source, target, src_ext, tgt_ext, options)
        else:
            raise RuntimeError(f"Cannot convert {src_ext} → {tgt_ext}. Install Pandoc.")

        if progress:
            progress(1.0, "Done")
        return target


# ── Registration ─────────────────────────────────────────────────────────────
_converter = PandocDocumentConverter()
for _ext, _info in FORMATS.items():
    registry.register_format(_ext, _info)
for _src, _tgt in _converter.supported_conversions():
    registry.register(_converter, _src, _tgt)
