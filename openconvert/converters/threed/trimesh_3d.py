"""3D model format converter using trimesh.

Supported formats: STL, OBJ, PLY, GLB, GLTF, OFF, 3MF

To add a new 3D format:
  1. Add an entry to FORMATS
  2. Add the extension to _EXTS
  3. Handle any special export kwargs in convert() if needed
"""

from pathlib import Path
from typing import Any, Callable

import trimesh

from openconvert.core.base_converter import BaseConverter, Category, ConversionOption, FormatInfo
from openconvert.core.registry import registry

FORMATS = {
    "stl":  FormatInfo("stl",  "STL Model",   Category.THREED, "model/stl"),
    "obj":  FormatInfo("obj",  "OBJ Model",   Category.THREED, "model/obj"),
    "ply":  FormatInfo("ply",  "PLY Model",   Category.THREED, "model/ply"),
    "glb":  FormatInfo("glb",  "GLB Model",   Category.THREED, "model/gltf-binary"),
    "gltf": FormatInfo("gltf", "GLTF Model",  Category.THREED, "model/gltf+json"),
    "off":  FormatInfo("off",  "OFF Model",   Category.THREED, "model/off"),
    "3mf":  FormatInfo("3mf",  "3MF Model",   Category.THREED, "model/3mf"),
}

_EXTS = list(FORMATS.keys())

# Formats that don't preserve materials/textures
_SIMPLE_MESH = {"stl", "ply", "off"}


class TrimeshConverter(BaseConverter):
    def name(self) -> str:
        return "3D Model Converter (trimesh)"

    def category(self) -> Category:
        return Category.THREED

    def supported_conversions(self) -> list[tuple[str, str]]:
        return [(s, t) for s in _EXTS for t in _EXTS if s != t]

    def get_options(self, source_ext: str, target_ext: str) -> list[ConversionOption]:
        if target_ext.lower() in ("stl", "ply"):
            return [ConversionOption(name="encoding", label="Encoding", type="choice",
                                     default="binary", choices=["binary", "ascii"])]
        return []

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
            progress(0.2, "Loading 3D model...")

        mesh = trimesh.load(str(source))

        if progress:
            progress(0.6, f"Exporting as {tgt_ext.upper()}...")

        # Flatten Scene to a single mesh for simple formats
        if isinstance(mesh, trimesh.Scene) and tgt_ext in _SIMPLE_MESH:
            meshes = [g for g in mesh.geometry.values() if isinstance(g, trimesh.Trimesh)]
            if meshes:
                mesh = trimesh.util.concatenate(meshes)

        export_kwargs: dict[str, Any] = {"file_type": tgt_ext}

        encoding = options.get("encoding", "binary")
        if tgt_ext == "stl" and encoding == "ascii":
            export_kwargs["file_type"] = "stl_ascii"

        mesh.export(str(target), **export_kwargs)

        if progress:
            progress(1.0, "Done")
        return target


# ── Registration ─────────────────────────────────────────────────────────────
_converter = TrimeshConverter()
for _ext, _info in FORMATS.items():
    registry.register_format(_ext, _info)
for _src, _tgt in _converter.supported_conversions():
    registry.register(_converter, _src, _tgt)
