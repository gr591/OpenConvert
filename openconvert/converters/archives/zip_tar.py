"""Archive converter for ZIP, TAR, TAR.GZ, TAR.BZ2 using the Python standard library.

To add a new archive format backed by stdlib:
  1. Add an entry to FORMATS
  2. Add extraction logic in _extract
  3. Add creation logic in _create
"""

import os
import tarfile
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Callable

from openconvert.core.base_converter import BaseConverter, Category, ConversionOption, FormatInfo
from openconvert.core.registry import registry

FORMATS = {
    "zip":     FormatInfo("zip",     "ZIP Archive",       Category.ARCHIVE, "application/zip"),
    "tar":     FormatInfo("tar",     "TAR Archive",       Category.ARCHIVE, "application/x-tar"),
    "tar.gz":  FormatInfo("tar.gz",  "Gzipped TAR",       Category.ARCHIVE, "application/gzip"),
    "tar.bz2": FormatInfo("tar.bz2", "Bzip2 TAR",         Category.ARCHIVE, "application/x-bzip2"),
}

_EXTS = list(FORMATS.keys())


def _detect_ext(path: Path) -> str:
    name = path.name.lower()
    for ext in sorted(FORMATS.keys(), key=lambda e: -len(e)):
        if name.endswith("." + ext):
            return ext
    return path.suffix.lstrip(".").lower()


def _extract(source: Path, ext: str, dest: str):
    if ext == "zip":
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


def _create(source_dir: str, target: Path, ext: str, options: dict):
    files = []
    for root, _, filenames in os.walk(source_dir):
        for f in filenames:
            full = os.path.join(root, f)
            arcname = os.path.relpath(full, source_dir)
            files.append((full, arcname))

    if ext == "zip":
        level = options.get("compression_level", 6)
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=level) as zf:
            for full, arcname in files:
                zf.write(full, arcname)
    elif ext == "tar":
        with tarfile.open(target, "w:") as tf:
            for full, arcname in files:
                tf.add(full, arcname)
    elif ext == "tar.gz":
        with tarfile.open(target, "w:gz") as tf:
            for full, arcname in files:
                tf.add(full, arcname)
    elif ext == "tar.bz2":
        with tarfile.open(target, "w:bz2") as tf:
            for full, arcname in files:
                tf.add(full, arcname)
    else:
        raise ValueError(f"Cannot create: {ext}")


class ZipTarConverter(BaseConverter):
    def name(self) -> str:
        return "Archive Converter (stdlib)"

    def category(self) -> Category:
        return Category.ARCHIVE

    def supported_conversions(self) -> list[tuple[str, str]]:
        return [(s, t) for s in _EXTS for t in _EXTS if s != t]

    def get_options(self, source_ext: str, target_ext: str) -> list[ConversionOption]:
        if target_ext.lower() == "zip":
            return [ConversionOption(name="compression_level", label="Compression Level",
                                     type="int", default=6, min_val=0, max_val=9)]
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
            _extract(source, src_ext, tmpdir)
            if progress:
                progress(0.55, f"Creating {tgt_ext.upper()} archive...")
            _create(tmpdir, target, tgt_ext, options)

        if progress:
            progress(1.0, "Done")
        return target


# ── Registration ─────────────────────────────────────────────────────────────
_converter = ZipTarConverter()
for _ext, _info in FORMATS.items():
    registry.register_format(_ext, _info)
for _src, _tgt in _converter.supported_conversions():
    registry.register(_converter, _src, _tgt)
