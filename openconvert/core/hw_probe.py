"""Hardware acceleration detection for FFmpeg video encoding.

Probes the installed FFmpeg binary for available hardware encoders and
returns the best available option per software codec. Results are cached
after the first probe so the detection overhead is paid once per session.

Supported hardware families (in priority order):
  - NVIDIA NVENC   (h264_nvenc / hevc_nvenc)
  - AMD AMF        (h264_amf  / hevc_amf)
  - Intel QSV      (h264_qsv  / hevc_qsv)
  - Apple VideoToolbox (h264_videotoolbox / hevc_videotoolbox)
"""

import logging
import shutil
import subprocess
from functools import lru_cache

logger = logging.getLogger(__name__)

# Software codec → ordered list of (hw_encoder, vendor_family, display_label)
_CANDIDATES: dict[str, list[tuple[str, str, str]]] = {
    "libx264": [
        ("h264_nvenc",        "nvenc",        "NVIDIA NVENC"),
        ("h264_amf",          "amf",          "AMD AMF"),
        ("h264_qsv",          "qsv",          "Intel QSV"),
        ("h264_videotoolbox", "videotoolbox", "Apple VideoToolbox"),
    ],
    "libx265": [
        ("hevc_nvenc",        "nvenc",        "NVIDIA NVENC"),
        ("hevc_amf",          "amf",          "AMD AMF"),
        ("hevc_qsv",          "qsv",          "Intel QSV"),
        ("hevc_videotoolbox", "videotoolbox", "Apple VideoToolbox"),
    ],
}


@lru_cache(maxsize=None)
def _available_encoders() -> frozenset[str]:
    """Return the set of encoder names reported by ``ffmpeg -encoders``."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return frozenset()
    try:
        result = subprocess.run(
            [ffmpeg_bin, "-encoders", "-v", "quiet"],
            capture_output=True, text=True, timeout=15,
        )
        encoders: set[str] = set()
        for line in result.stdout.splitlines():
            stripped = line.strip()
            # Encoder lines: " V..... h264_nvenc    NVIDIA NVENC H.264 ..."
            # First char: V=video, A=audio, S=subtitle
            if len(stripped) > 8 and stripped[0] in "VAS":
                parts = stripped.split()
                if len(parts) >= 2:
                    encoders.add(parts[1])
        logger.debug("FFmpeg: found %d encoders", len(encoders))
        return frozenset(encoders)
    except Exception as exc:
        logger.debug("Failed to probe FFmpeg encoders: %s", exc)
        return frozenset()


def _apply_quality(kwargs: dict, family: str, crf: int) -> None:
    """Add vendor-specific quality parameter to *kwargs* in-place."""
    if family == "nvenc":
        # NVENC constant quality — cq maps directly to CRF scale (0–51)
        kwargs["cq"] = crf
    elif family == "amf":
        # AMF constant QP mode: rc=0, per-frame-type QP values
        kwargs.update({"rc": 0, "qp_i": crf, "qp_p": crf, "qp_b": crf})
    elif family == "qsv":
        # QSV global quality (1–51, lower = better, same direction as CRF)
        kwargs["global_quality"] = crf
    elif family == "videotoolbox":
        # VideoToolbox q:v: 1–100, lower = better (inverse of CRF scale)
        kwargs["q:v"] = max(1, min(100, 100 - int(crf * 100 / 51)))


def build_output_kwargs(
    sw_vcodec: str,
    acodec: str,
    crf: int,
    use_hw: bool,
) -> tuple[dict, str]:
    """Return ``(ffmpeg_output_kwargs, acceleration_label)``.

    If hardware acceleration is requested and available, the returned kwargs
    will use a hardware encoder with vendor-appropriate quality settings.
    Otherwise, falls back to the software codec with a standard ``crf`` flag.
    """
    if use_hw:
        available = _available_encoders()
        for hw_enc, family, label in _CANDIDATES.get(sw_vcodec, []):
            if hw_enc not in available:
                continue
            kwargs: dict = {"vcodec": hw_enc, "acodec": acodec}
            _apply_quality(kwargs, family, crf)
            logger.debug("Using HW encoder: %s", hw_enc)
            return kwargs, label

    return {"vcodec": sw_vcodec, "acodec": acodec, "crf": crf}, "CPU"


def has_hw_acceleration() -> bool:
    """Return True if at least one hardware video encoder is available."""
    available = _available_encoders()
    for candidates in _CANDIDATES.values():
        for hw_enc, _family, _label in candidates:
            if hw_enc in available:
                return True
    return False


def hw_acceleration_summary() -> str:
    """Return a human-readable list of available hardware accelerators."""
    available = _available_encoders()
    found: list[str] = []
    seen: set[str] = set()
    for candidates in _CANDIDATES.values():
        for hw_enc, _family, label in candidates:
            if hw_enc in available and label not in seen:
                found.append(label)
                seen.add(label)
    return ", ".join(found) if found else "None (software only)"
