"""7-Zip archive converter using py7zr.

Handles conversions between 7Z and other archive formats.

Requires: pip install py7zr

To add another 7Z-backed format, extend this file.
"""

import os
import tarfile
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Callable

import py7zr

from openconvert.core.base_converter import BaseConverter, Category, ConversionOption, FormatInfo
from openconvert.core.registry import registry

FORMATS = {
    "7z": FormatInfo("7z", "7-Zip Archive", Category.ARCHIVE, "application/x-7z-compressed"),
}

# Cross-format pairs involving 7z
_OTHER_EXTS = ["zip", "tar", "tar.gz", "tar.bz2"]


def _detect_ext(path: Path) -> str:
    name = path.name.lower()
    for ext in ["tar.bz2", "tar.gz", "tar", "zip", "7z"]:
        if name.endswith("." + ext):
            return ext
    return path.suffix.lstrip(".").lower()


def _extract_any(source: Path, ext: str, dest: str):
    if ext == "7z":
        with py7zr.SevenZipFile(source, "r") as sz:
            sz.extractall(dest)
    elif ext == "zip":
        with zipfile.ZipFile(source, "r") as zf:
            zf.extractall(dest)
    elif ext == "tar":
        with tarfile.open(source, "r:") as tf:
            tf.extractall(dest, filter="data")
    elif ext == "tar.gz":
        with tarfile.open(source, "r:gz") as tf:
            tf.extractall(dest, filter="data")
    elif ext == "tar.bz2":
        with tarfile.open(source, "r:bz2") as tf:
            tf.extractall(dest, filter="data")
    else:
        raise ValueError(f"Cannot extract: {ext}")


def _create_7z(source_dir: str, target: Path, options: dict):
    level = options.get("compression_level", 6)
    filters = [{"id": py7zr.FILTER_LZMA2, "preset": level}]
    with py7zr.SevenZipFile(target, "w", filters=filters) as sz:
        for root, _, filenames in os.walk(source_dir):
            for f in filenames:
                full = os.path.join(root, f)
                arcname = os.path.relpath(full, source_dir)
                sz.write(full, arcname)


class SevenZipConverter(BaseConverter):
    def name(self) -> str:
        return "Archive Converter (7-Zip)"

    def category(self) -> Category:
        return Category.ARCHIVE

    def supported_conversions(self) -> list[tuple[str, str]]:
        pairs = []
        for other in _OTHER_EXTS:
            pairs.append(("7z", other))
            pairs.append((other, "7z"))
        return pairs

    def get_options(self, source_ext: str, target_ext: str) -> list[ConversionOption]:
        if target_ext.lower() == "7z":
            return [ConversionOption(name="compression_level", label="Compression Level",
                                     type="int", default=6, min_val=1, max_val=9)]
        return []

    def convert(
        self,
        source: Path,
        target: Path,
        options: dict[str, Any] | None = None,
        progress: Callable[[float, str], None] | None = None,
    ) -> Path:
        options = options or {}
        src_ext = _detect_ext(source)
        tgt_ext = _detect_ext(target)

        if progress:
            progress(0.1, "Extracting archive...")

        with tempfile.TemporaryDirectory() as tmpdir:
            _extract_any(source, src_ext, tmpdir)
            if progress:
                progress(0.55, f"Creating {tgt_ext.upper()} archive...")
            if tgt_ext == "7z":
                _create_7z(tmpdir, target, options)
            else:
                # Repack into stdlib format
                from openconvert.converters.archives.zip_tar import _create
                _create(tmpdir, target, tgt_ext, options)

        if progress:
            progress(1.0, "Done")
        return target


# ── Registration ─────────────────────────────────────────────────────────────
_converter = SevenZipConverter()
for _ext, _info in FORMATS.items():
    registry.register_format(_ext, _info)
for _src, _tgt in _converter.supported_conversions():
    registry.register(_converter, _src, _tgt)
