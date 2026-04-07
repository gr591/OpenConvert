"""Image format converter using Pillow.

Supported formats: PNG, JPG, BMP, TIFF, WEBP, ICO, GIF

To add a new image format:
  1. Add an entry to FORMATS
  2. Add the extension to _EXTENSIONS
  3. Handle any special save kwargs in _build_save_kwargs if needed
"""

import concurrent.futures
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageSequence

from openconvert.core.base_converter import BaseConverter, Category, ConversionOption, FormatInfo
from openconvert.core.registry import registry

FORMATS = {
    "png":  FormatInfo("png",  "PNG Image",   Category.IMAGE, "image/png"),
    "jpg":  FormatInfo("jpg",  "JPEG Image",  Category.IMAGE, "image/jpeg"),
    "jpeg": FormatInfo("jpeg", "JPEG Image",  Category.IMAGE, "image/jpeg"),
    "bmp":  FormatInfo("bmp",  "BMP Image",   Category.IMAGE, "image/bmp"),
    "tiff": FormatInfo("tiff", "TIFF Image",  Category.IMAGE, "image/tiff"),
    "webp": FormatInfo("webp", "WebP Image",  Category.IMAGE, "image/webp"),
    "ico":  FormatInfo("ico",  "ICO Icon",    Category.IMAGE, "image/x-icon"),
    "gif":  FormatInfo("gif",  "GIF Image",   Category.IMAGE, "image/gif"),
}

_EXTENSIONS = ["png", "jpg", "bmp", "tiff", "webp", "ico", "gif"]

# Formats that cannot carry an alpha channel
_NO_ALPHA = {"jpg", "jpeg", "bmp", "tiff"}


def _flatten_alpha(img: Image.Image, background: tuple = (255, 255, 255)) -> Image.Image:
    """Composite an image with transparency onto a solid background.

    Handles all Pillow modes correctly, eliminating the artifact-causing bug
    of using raw palette indices as an alpha mask.
    """
    mode = img.mode

    if mode == "RGB":
        return img

    # Palette mode: check whether it actually carries transparency
    if mode == "P":
        if img.info.get("transparency") is not None:
            img = img.convert("RGBA")
        else:
            return img.convert("RGB")

    # At this point, any mode with an alpha channel is handled via RGBA
    if mode in ("RGBA", "LA", "PA") or img.mode == "RGBA":
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, background)
        # getchannel("A") is safe and explicit — no more split()[-1] guessing
        bg.paste(rgba, mask=rgba.getchannel("A"))
        return bg

    # CMYK and other exotic modes
    return img.convert("RGB")


def _save_animated_gif(img: Image.Image, target: Path):
    frames = list(ImageSequence.Iterator(img))
    frames[0].save(
        target,
        save_all=True,
        append_images=frames[1:],
        loop=img.info.get("loop", 0),
        duration=img.info.get("duration", 100),
        optimize=False,
    )


# Number of threads for parallel frame processing (I/O-bound PIL ops benefit
# from threads even with the GIL because of C-extension release points)
_FRAME_WORKERS = 4


def _build_save_kwargs(img: Image.Image, target_ext: str, options: dict) -> dict:
    kwargs: dict[str, Any] = {}
    if target_ext in ("jpg", "jpeg"):
        kwargs["quality"] = options.get("quality", 85)
        kwargs["optimize"] = True
    elif target_ext == "webp":
        kwargs["quality"] = options.get("quality", 85)
    elif target_ext == "png":
        kwargs["compress_level"] = options.get("compress_level", 6)
        kwargs["optimize"] = True
    elif target_ext == "ico":
        kwargs["sizes"] = [(16, 16), (32, 32), (48, 48), (256, 256)]
    # Avoid forcing tiff_deflate — let Pillow use its default (lzw) to prevent
    # compatibility artifacts with some TIFF readers
    return kwargs


def _pillow_accel_label() -> str:
    """Return a label indicating active Pillow acceleration features."""
    try:
        from PIL import features
        parts = []
        if features.check_feature("libjpeg_turbo"):
            parts.append("libjpeg-turbo")
        if features.check_feature("avif"):
            parts.append("libavif")
        return f"Pillow [{', '.join(parts)}]" if parts else "Pillow"
    except Exception:
        return "Pillow"


class PillowImageConverter(BaseConverter):
    def name(self) -> str:
        return f"Image Converter ({_pillow_accel_label()})"

    def category(self) -> Category:
        return Category.IMAGE

    def supported_conversions(self) -> list[tuple[str, str]]:
        pairs = [(s, t) for s in _EXTENSIONS for t in _EXTENSIONS if s != t]
        # jpeg is a source alias for jpg
        for tgt in _EXTENSIONS:
            if tgt != "jpg":
                pairs.append(("jpeg", tgt))
        return pairs

    def get_options(self, source_ext: str, target_ext: str) -> list[ConversionOption]:
        opts = []
        tgt = target_ext.lower()
        if tgt in ("jpg", "jpeg", "webp"):
            opts.append(ConversionOption(
                name="quality", label="Quality", type="int",
                default=85, min_val=1, max_val=100,
            ))
        if tgt == "png":
            opts.append(ConversionOption(
                name="compress_level", label="Compression", type="int",
                default=6, min_val=0, max_val=9,
            ))
        return opts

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
            progress(0.1, "Opening image...")

        img = Image.open(source)

        # Animated GIF → GIF: preserve all frames
        if src_ext == "gif" and tgt_ext == "gif":
            _save_animated_gif(img, target)
            if progress:
                progress(1.0, "Done")
            return target

        # Animated GIF → WEBP: convert all frames in parallel, save animated WEBP
        if src_ext == "gif" and tgt_ext == "webp" and getattr(img, "n_frames", 1) > 1:
            raw_frames = []
            for frame in ImageSequence.Iterator(img):
                raw_frames.append(frame.copy())

            n = len(raw_frames)
            if progress:
                progress(0.3, f"Converting {n} frames in parallel...")

            def _convert_frame(f: Image.Image) -> Image.Image:
                return f.convert("RGBA")

            with concurrent.futures.ThreadPoolExecutor(max_workers=_FRAME_WORKERS) as pool:
                converted = list(pool.map(_convert_frame, raw_frames))

            duration_ms = img.info.get("duration", 100)
            converted[0].save(
                target, save_all=True, append_images=converted[1:],
                loop=img.info.get("loop", 0), duration=duration_ms,
                quality=options.get("quality", 85),
            )
            if progress:
                progress(1.0, "Done")
            return target

        # Animated GIF → non-animated format: extract first frame
        if src_ext == "gif" and getattr(img, "n_frames", 1) > 1:
            img.seek(0)
            img = img.copy()

        if progress:
            progress(0.4, "Converting...")

        # Flatten alpha for formats that don't support it
        if tgt_ext in _NO_ALPHA:
            img = _flatten_alpha(img)
        elif tgt_ext == "ico":
            # ICO supports RGBA — preserve alpha, just normalise mode
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGBA")
        elif tgt_ext == "gif":
            # GIF needs palette mode; convert via RGBA to avoid dither artifacts
            img = img.convert("RGBA").convert("P", palette=Image.ADAPTIVE, dither=Image.Dither.NONE)
        elif img.mode not in ("RGB", "RGBA", "L", "P"):
            img = img.convert("RGBA")

        if progress:
            progress(0.7, "Saving...")

        save_kwargs = _build_save_kwargs(img, tgt_ext, options)
        img.save(target, **save_kwargs)

        if progress:
            progress(1.0, "Done")

        return target


# ── Registration ─────────────────────────────────────────────────────────────
_converter = PillowImageConverter()
for _ext, _info in FORMATS.items():
    registry.register_format(_ext, _info)
for _src, _tgt in _converter.supported_conversions():
    registry.register(_converter, _src, _tgt)
