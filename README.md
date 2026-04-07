# ⚡ OpenConvert

A beautiful, fast, Python-powered desktop file converter supporting **54+ formats** across 9 categories — with hardware-accelerated video encoding and an extensible converter plugin architecture.

![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-blue)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

---

## Features

- **9 format categories** — Images, Documents, Audio, Video, Data, Archives, Fonts, Ebooks, 3D Models
- **54+ supported formats** — PNG, JPG, WEBP, PDF, DOCX, MP3, MP4, MKV, CSV, XLSX, ZIP, 7Z, TTF, EPUB, STL, and many more
- **Hardware-accelerated video** — Automatically uses NVIDIA NVENC, AMD AMF, or Intel QSV when available, with silent CPU fallback
- **Beautiful native GUI** — CustomTkinter with dark/light mode, hover effects, real-time progress
- **Extensible** — Drop a `.py` file into a converter category folder and it's auto-discovered on next launch
- **Graceful degradation** — Missing optional dependencies (FFmpeg, Pandoc) just disable their category; the app always starts

---

## Screenshots

> _Drop a file → pick a format → convert. That's it._

---

## Installation

### Option 1 — Download the installer (Windows)

Grab the latest `OpenConvert-Setup.exe` from the [Releases](../../releases) page.

### Option 2 — Run from source

**Requirements:** Python 3.10+

```bash
git clone https://github.com/gr591/OpenConvert.git
cd OpenConvert
pip install -r requirements.txt
python main.py
```

**Optional external tools** (enable more categories):
- [FFmpeg](https://ffmpeg.org/download.html) — Audio & Video conversion
- [Pandoc](https://pandoc.org/installing.html) — Document & Ebook conversion

---

## Supported Formats

| Category       | Formats |
|----------------|---------|
| 🖼 Image        | PNG, JPG, JPEG, BMP, TIFF, WEBP, ICO, GIF |
| 📄 Document     | PDF, DOCX, HTML, MD, TXT, RTF, ODT, RST, TEX, EPUB |
| 🎵 Audio        | MP3, WAV, FLAC, OGG, AAC, WMA, M4A, AIFF |
| 🎬 Video        | MP4, AVI, MKV, MOV, WMV, FLV, WEBM |
| 📊 Data         | CSV, TSV, JSON, YAML, TOML, XML, XLSX, INI |
| 📦 Archive      | ZIP, TAR, TAR.GZ, TAR.BZ2, 7Z |
| 🔤 Font         | TTF, OTF, WOFF, WOFF2 |
| 📚 Ebook        | EPUB → TXT, HTML, PDF, DOCX, MD |
| 🎲 3D Model     | STL, OBJ, PLY, GLB, GLTF, OFF, 3MF |

---

## Adding a New Converter

1. Create a `.py` file in the appropriate `openconvert/converters/<category>/` folder
2. Define a class that inherits `BaseConverter` and registers itself at module level
3. That's it — OpenConvert auto-discovers it on next launch

See any existing converter (e.g. [`openconvert/converters/images/pillow.py`](openconvert/converters/images/pillow.py)) for the pattern.

---

## Hardware Acceleration

Video conversions automatically probe for the best available encoder:

| GPU          | Encoder Used   |
|--------------|----------------|
| NVIDIA       | h264_nvenc / hevc_nvenc |
| AMD          | h264_amf / hevc_amf |
| Intel        | h264_qsv / hevc_qsv |
| Apple Silicon| h264_videotoolbox |
| Fallback     | libx264 (CPU) |

If hardware encoding fails for any reason, OpenConvert silently retries with the CPU encoder.

---

## License

MIT — see [LICENSE](LICENSE)
