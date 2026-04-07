"""Font format converter using fonttools.

Supported formats: TTF, OTF, WOFF, WOFF2

Note: TTF ↔ OTF conversion (CFF outline conversion) is not supported — those
require specialized tools. Flavor changes (TTF/OTF ↔ WOFF/WOFF2) work fully.

To add a new font format, add it to FORMATS and map it in _FLAVOR_MAP.
"""

from pathlib import Path
from typing import Any, Callable

from fontTools.ttLib import TTFont

from openconvert.core.base_converter import BaseConverter, Category, ConversionOption, FormatInfo
from openconvert.core.registry import registry

FORMATS = {
    "ttf":   FormatInfo("ttf",   "TrueType Font",  Category.FONT, "font/ttf"),
    "otf":   FormatInfo("otf",   "OpenType Font",  Category.FONT, "font/otf"),
    "woff":  FormatInfo("woff",  "WOFF Font",      Category.FONT, "font/woff"),
    "woff2": FormatInfo("woff2", "WOFF2 Font",     Category.FONT, "font/woff2"),
}

_EXTS = list(FORMATS.keys())

# fonttools flavor values: None = binary (TTF/OTF), "woff", "woff2"
_FLAVOR_MAP = {"ttf": None, "otf": None, "woff": "woff", "woff2": "woff2"}


class FontToolsConverter(BaseConverter):
    def name(self) -> str:
        return "Font Converter (fonttools)"

    def category(self) -> Category:
        return Category.FONT

    def supported_conversions(self) -> list[tuple[str, str]]:
        pairs = []
        for src in _EXTS:
            for tgt in _EXTS:
                if src == tgt:
                    continue
                # TTF ↔ OTF requires CFF conversion — skip
                if {src, tgt} == {"ttf", "otf"}:
                    continue
                pairs.append((src, tgt))
        return pairs

    def convert(
        self,
        source: Path,
        target: Path,
        options: dict[str, Any] | None = None,
        progress: Callable[[float, str], None] | None = None,
    ) -> Path:
        if progress:
            progress(0.2, "Loading font...")

        font = TTFont(source)
        tgt_ext = target.suffix.lstrip(".").lower()

        if progress:
            progress(0.6, "Converting...")

        font.flavor = _FLAVOR_MAP.get(tgt_ext)
        font.save(target)
        font.close()

        if progress:
            progress(1.0, "Done")
        return target


# ── Registration ─────────────────────────────────────────────────────────────
_converter = FontToolsConverter()
for _ext, _info in FORMATS.items():
    registry.register_format(_ext, _info)
for _src, _tgt in _converter.supported_conversions():
    registry.register(_converter, _src, _tgt)
