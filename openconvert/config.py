"""Application configuration, constants, and design tokens."""

APP_NAME    = "OpenConvert"
APP_VERSION = "1.0.0"

WINDOW_WIDTH  = 860
WINDOW_HEIGHT = 640
MIN_WIDTH     = 720
MIN_HEIGHT    = 540

# ── Design tokens — (light-mode value, dark-mode value) ───────────────────────

# Brand / accent
ACCENT         = ("#2563EB", "#4F91F9")
ACCENT_HOVER   = ("#1D4ED8", "#3B82F6")
ACCENT_SUBTLE  = ("#EFF6FF", "#1E2A45")
ACCENT_TEXT    = ("#1E40AF", "#93C5FD")

# Surfaces
HEADER_BG   = ("#F1F5F9", "#0D0D1A")
CARD_BG     = ("#FFFFFF",  "#161625")
CARD_BORDER = ("#E2E8F0",  "#2A2A3E")
DROP_BG     = ("#F8FAFC",  "#111120")
DROP_HOVER  = ("#EFF6FF",  "#161E35")
DIVIDER     = ("#E2E8F0",  "#232334")

# Status
SUCCESS = ("#16A34A", "#4ADE80")
ERROR   = ("#DC2626", "#F87171")

# Text
TEXT_PRIMARY   = ("#0F172A", "#F1F5F9")
TEXT_SECONDARY = ("#475569", "#94A3B8")
TEXT_MUTED     = ("#94A3B8", "#4B5563")

# ── Category → display icon ────────────────────────────────────────────────────
CATEGORY_ICONS: dict[str, str] = {
    "Image":            "🖼",
    "Document":         "📄",
    "Audio":            "🎵",
    "Video":            "🎬",
    "Data/Spreadsheet": "📊",
    "Archive":          "📦",
    "Font":             "🔤",
    "Ebook":            "📚",
    "3D Model":         "🎲",
}
