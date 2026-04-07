"""Video format converter using ffmpeg-python.

Supported formats: MP4, AVI, MKV, MOV, WMV, FLV, WEBM

Requires FFmpeg to be installed and on PATH.

Hardware acceleration is attempted automatically using the best available
encoder (NVIDIA NVENC → AMD AMF → Intel QSV → Apple VideoToolbox → CPU).
If hardware encoding fails the converter retries transparently with software.

To add a new video format:
  1. Add an entry to FORMATS
  2. Add the extension to _EXTS
  3. Add codec defaults to _DEFAULT_CODECS
"""

import logging
import re
import shutil
from pathlib import Path
from typing import Any, Callable

import ffmpeg

from openconvert.core.base_converter import BaseConverter, Category, ConversionOption, FormatInfo
from openconvert.core.hw_probe import build_output_kwargs, has_hw_acceleration
from openconvert.core.registry import registry

logger = logging.getLogger(__name__)

FORMATS = {
    "mp4":  FormatInfo("mp4",  "MP4 Video",   Category.VIDEO, "video/mp4"),
    "avi":  FormatInfo("avi",  "AVI Video",   Category.VIDEO, "video/x-msvideo"),
    "mkv":  FormatInfo("mkv",  "MKV Video",   Category.VIDEO, "video/x-matroska"),
    "mov":  FormatInfo("mov",  "MOV Video",   Category.VIDEO, "video/quicktime"),
    "wmv":  FormatInfo("wmv",  "WMV Video",   Category.VIDEO, "video/x-ms-wmv"),
    "flv":  FormatInfo("flv",  "FLV Video",   Category.VIDEO, "video/x-flv"),
    "webm": FormatInfo("webm", "WebM Video",  Category.VIDEO, "video/webm"),
}

_EXTS = list(FORMATS.keys())

# Software codec defaults per container
_DEFAULT_CODECS = {
    "mp4":  {"vcodec": "libx264",    "acodec": "aac"},
    "avi":  {"vcodec": "libx264",    "acodec": "mp3"},
    "mkv":  {"vcodec": "libx264",    "acodec": "aac"},
    "mov":  {"vcodec": "libx264",    "acodec": "aac"},
    "wmv":  {"vcodec": "wmv2",       "acodec": "wmav2"},
    "flv":  {"vcodec": "libx264",    "acodec": "aac"},
    "webm": {"vcodec": "libvpx-vp9", "acodec": "libopus"},
}

_RESOLUTION_MAP = {
    "Keep original": None,
    "480p":  "854:480",
    "720p":  "1280:720",
    "1080p": "1920:1080",
    "4K":    "3840:2160",
}

_TIME_RE = re.compile(r"time=(\d{2}):(\d{2}):(\d{2})\.(\d{2})")


def _run_stream(
    stream,
    target: Path,
    output_kwargs: dict,
    duration: float,
    progress: Callable[[float, str], None] | None,
    progress_start: float = 0.1,
) -> tuple[int, bytes]:
    """Run the FFmpeg stream, return (returncode, stderr_bytes)."""
    process = (
        stream
        .output(str(target), **output_kwargs)
        .overwrite_output()
        .run_async(pipe_stderr=True)
    )

    stderr_buf = b""
    while True:
        chunk = process.stderr.read(4096)
        if not chunk:
            break
        stderr_buf += chunk
        if duration > 0 and progress:
            m = _TIME_RE.search(chunk.decode("utf-8", errors="replace"))
            if m:
                h, mn, s, cs = m.groups()
                current = int(h) * 3600 + int(mn) * 60 + int(s) + int(cs) / 100
                pct = min(progress_start + (current / duration) * (0.98 - progress_start), 0.98)
                progress(pct, f"Converting... {int(pct * 100)}%")

    process.wait()
    return process.returncode, stderr_buf


class FFmpegVideoConverter(BaseConverter):
    def name(self) -> str:
        return "Video Converter (FFmpeg)"

    def category(self) -> Category:
        return Category.VIDEO

    def supported_conversions(self) -> list[tuple[str, str]]:
        return [(s, t) for s in _EXTS for t in _EXTS if s != t]

    def get_options(self, source_ext: str, target_ext: str) -> list[ConversionOption]:
        hw_available = has_hw_acceleration()
        return [
            ConversionOption(
                name="hw_accel", label="Hardware Acceleration", type="bool",
                default=hw_available,
            ),
            ConversionOption(
                name="crf", label="Quality (CRF)", type="int",
                default=23, min_val=0, max_val=51,
            ),
            ConversionOption(
                name="resolution", label="Resolution", type="choice",
                default="Keep original",
                choices=["Keep original", "480p", "720p", "1080p", "4K"],
            ),
        ]

    def validate_dependencies(self) -> tuple[bool, str]:
        if not shutil.which("ffmpeg"):
            return False, "FFmpeg is required for video conversion. Install from https://ffmpeg.org"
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
        use_hw = bool(options.get("hw_accel", True))
        crf = int(options.get("crf", 23))

        if progress:
            progress(0.05, "Probing video...")

        try:
            probe = ffmpeg.probe(str(source))
            duration = float(probe["format"].get("duration", 0))
        except Exception:
            duration = 0

        codecs = _DEFAULT_CODECS.get(tgt_ext, {"vcodec": "libx264", "acodec": "aac"})
        sw_vcodec = codecs["vcodec"]
        acodec = codecs["acodec"]

        # Build the input stream (with optional scale filter)
        stream = ffmpeg.input(str(source))
        scale = _RESOLUTION_MAP.get(options.get("resolution", "Keep original"))
        if scale:
            stream = stream.filter("scale", scale)

        # Attempt hardware-accelerated encoding first
        output_kwargs, hw_label = build_output_kwargs(sw_vcodec, acodec, crf, use_hw)

        if progress:
            accel_desc = f"with {hw_label}" if hw_label != "CPU" else "(CPU)"
            progress(0.1, f"Encoding {accel_desc}...")

        returncode, stderr_buf = _run_stream(stream, target, output_kwargs, duration, progress)

        # If HW encoding failed, silently retry with software
        if returncode != 0 and hw_label != "CPU":
            logger.warning(
                "Hardware encoding failed (%s), retrying with software", hw_label
            )
            target.unlink(missing_ok=True)
            if progress:
                progress(0.1, "HW encoder failed — retrying with CPU...")
            sw_kwargs, _ = build_output_kwargs(sw_vcodec, acodec, crf, use_hw=False)
            returncode, stderr_buf = _run_stream(stream, target, sw_kwargs, duration, progress)

        if returncode != 0:
            raise RuntimeError(
                f"FFmpeg failed:\n{stderr_buf.decode('utf-8', errors='replace')[-800:]}"
            )

        if progress:
            progress(1.0, "Done")
        return target


# ── Registration ─────────────────────────────────────────────────────────────
_converter = FFmpegVideoConverter()
for _ext, _info in FORMATS.items():
    registry.register_format(_ext, _info)
for _src, _tgt in _converter.supported_conversions():
    registry.register(_converter, _src, _tgt)
