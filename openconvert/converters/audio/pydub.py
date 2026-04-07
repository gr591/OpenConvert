"""Audio format converter using pydub (FFmpeg backend).

Supported formats: MP3, WAV, FLAC, OGG, AAC, WMA, M4A, AIFF

Requires FFmpeg to be installed and on PATH.

To add a new audio format:
  1. Add an entry to FORMATS
  2. Add the extension to _EXTS
  3. Add the pydub format name to _PYDUB_FMT if it differs from the extension
"""

import shutil
import warnings
from pathlib import Path
from typing import Any, Callable

with warnings.catch_warnings():
    warnings.simplefilter("ignore", RuntimeWarning)
    from pydub import AudioSegment

from openconvert.core.base_converter import BaseConverter, Category, ConversionOption, FormatInfo
from openconvert.core.registry import registry

FORMATS = {
    "mp3":  FormatInfo("mp3",  "MP3 Audio",   Category.AUDIO, "audio/mpeg"),
    "wav":  FormatInfo("wav",  "WAV Audio",   Category.AUDIO, "audio/wav"),
    "flac": FormatInfo("flac", "FLAC Audio",  Category.AUDIO, "audio/flac"),
    "ogg":  FormatInfo("ogg",  "OGG Audio",   Category.AUDIO, "audio/ogg"),
    "aac":  FormatInfo("aac",  "AAC Audio",   Category.AUDIO, "audio/aac"),
    "wma":  FormatInfo("wma",  "WMA Audio",   Category.AUDIO, "audio/x-ms-wma"),
    "m4a":  FormatInfo("m4a",  "M4A Audio",   Category.AUDIO, "audio/mp4"),
    "aiff": FormatInfo("aiff", "AIFF Audio",  Category.AUDIO, "audio/aiff"),
}

_EXTS = list(FORMATS.keys())

_PYDUB_FMT = {
    "mp3": "mp3", "wav": "wav", "flac": "flac", "ogg": "ogg",
    "aac": "adts", "wma": "wma", "m4a": "mp4", "aiff": "aiff",
}


class PydubAudioConverter(BaseConverter):
    def name(self) -> str:
        return "Audio Converter (pydub)"

    def category(self) -> Category:
        return Category.AUDIO

    def supported_conversions(self) -> list[tuple[str, str]]:
        return [(s, t) for s in _EXTS for t in _EXTS if s != t]

    def get_options(self, source_ext: str, target_ext: str) -> list[ConversionOption]:
        opts = []
        tgt = target_ext.lower()
        if tgt in ("mp3", "aac", "wma", "m4a", "ogg"):
            opts.append(ConversionOption(
                name="bitrate", label="Bitrate", type="choice",
                default="192k", choices=["128k", "192k", "256k", "320k"],
            ))
        opts.append(ConversionOption(
            name="sample_rate", label="Sample Rate", type="choice",
            default="44100", choices=["22050", "44100", "48000"],
        ))
        opts.append(ConversionOption(
            name="channels", label="Channels", type="choice",
            default="2", choices=["1", "2"],
        ))
        return opts

    def validate_dependencies(self) -> tuple[bool, str]:
        if not shutil.which("ffmpeg"):
            return False, "FFmpeg is required for audio conversion. Install from https://ffmpeg.org"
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
            progress(0.1, "Loading audio...")

        audio = AudioSegment.from_file(str(source), format=_PYDUB_FMT.get(src_ext, src_ext))

        if progress:
            progress(0.4, "Converting...")

        export_params: dict[str, Any] = {"format": _PYDUB_FMT.get(tgt_ext, tgt_ext)}
        if bitrate := options.get("bitrate"):
            export_params["bitrate"] = bitrate

        ffmpeg_params = []
        if sr := options.get("sample_rate"):
            ffmpeg_params += ["-ar", str(sr)]
        if ch := options.get("channels"):
            ffmpeg_params += ["-ac", str(ch)]
        if ffmpeg_params:
            export_params["parameters"] = ffmpeg_params

        if progress:
            progress(0.6, f"Saving {tgt_ext.upper()}...")

        audio.export(str(target), **export_params)

        if progress:
            progress(1.0, "Done")
        return target


# ── Registration ─────────────────────────────────────────────────────────────
_converter = PydubAudioConverter()
for _ext, _info in FORMATS.items():
    registry.register_format(_ext, _info)
for _src, _tgt in _converter.supported_conversions():
    registry.register(_converter, _src, _tgt)
