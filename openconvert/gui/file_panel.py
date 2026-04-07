"""File drop zone panel — hover effects, file badge, format detection."""

import os
from pathlib import Path
from tkinter import filedialog
from typing import Callable

import customtkinter as ctk

from openconvert.config import (
    ACCENT, ACCENT_HOVER, ACCENT_SUBTLE, ACCENT_TEXT,
    CARD_BG, CARD_BORDER, DROP_BG, DROP_HOVER,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED,
    CATEGORY_ICONS,
)
from openconvert.core.registry import registry


class FilePanel(ctk.CTkFrame):
    """Large drop zone with hover effects and file info display."""

    def __init__(self, master, on_file_selected: Callable[[Path], None], **kwargs):
        super().__init__(
            master,
            fg_color=DROP_BG,
            border_width=2,
            border_color=CARD_BORDER,
            corner_radius=14,
            **kwargs,
        )
        self.on_file_selected = on_file_selected
        self.selected_file: Path | None = None
        self._is_hovering = False

        self._build_idle_state()
        self._bind_clicks()
        self._setup_dnd()

    # ── Build ──────────────────────────────────────────────────────────────────

    def _build_idle_state(self):
        """Central content for the idle (no file) state."""
        self._idle_frame = ctk.CTkFrame(self, fg_color="transparent")
        self._idle_frame.pack(fill="both", expand=True, padx=30, pady=26)

        self._icon_lbl = ctk.CTkLabel(
            self._idle_frame,
            text="⬆",
            font=ctk.CTkFont(size=32),
            text_color=ACCENT,
        )
        self._icon_lbl.pack(pady=(6, 6))

        self._primary_lbl = ctk.CTkLabel(
            self._idle_frame,
            text="Drop your file here",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=TEXT_PRIMARY,
        )
        self._primary_lbl.pack()

        self._secondary_lbl = ctk.CTkLabel(
            self._idle_frame,
            text="or click to browse",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_SECONDARY,
        )
        self._secondary_lbl.pack(pady=(2, 0))

        n = len(registry.get_all_supported_extensions())
        hint_text = f"{n} formats supported across images, video, audio, documents & more"
        self._hint_lbl = ctk.CTkLabel(
            self._idle_frame,
            text=hint_text,
            font=ctk.CTkFont(size=11),
            text_color=TEXT_MUTED,
        )
        self._hint_lbl.pack(pady=(10, 4))

    def _build_selected_state(self, path: Path):
        """Compact info row for when a file is loaded."""
        # Remove idle content
        self._idle_frame.pack_forget()

        self._selected_frame = ctk.CTkFrame(self, fg_color="transparent")
        self._selected_frame.pack(fill="both", expand=True, padx=24, pady=18)

        # File type badge
        ext = (registry.detect_extension(path.name) or path.suffix.lstrip(".") or "?").upper()
        cat = registry.get_category(path.suffix.lstrip(".").lower())
        icon = CATEGORY_ICONS.get(cat.value, "📄") if cat else "📄"

        left = ctk.CTkFrame(self._selected_frame, fg_color="transparent")
        left.pack(side="left", fill="y")

        ctk.CTkLabel(
            left,
            text=icon,
            font=ctk.CTkFont(size=30),
        ).pack(anchor="center", pady=(4, 0))

        ctk.CTkLabel(
            left,
            text=ext,
            font=ctk.CTkFont(size=10, weight="bold"),
            fg_color=ACCENT,
            text_color=("white", "white"),
            corner_radius=5,
            padx=6,
            pady=2,
        ).pack(anchor="center", pady=(4, 0))

        # File name + path
        mid = ctk.CTkFrame(self._selected_frame, fg_color="transparent")
        mid.pack(side="left", fill="both", expand=True, padx=16)

        ctk.CTkLabel(
            mid,
            text=path.name,
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(anchor="w")

        size_str = _format_size(path.stat().st_size)
        ctk.CTkLabel(
            mid,
            text=str(path.parent),
            font=ctk.CTkFont(size=11),
            text_color=TEXT_MUTED,
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))

        ctk.CTkLabel(
            mid,
            text=size_str,
            font=ctk.CTkFont(size=11),
            text_color=TEXT_SECONDARY,
            anchor="w",
        ).pack(anchor="w")

        # "Change file" button
        ctk.CTkButton(
            self._selected_frame,
            text="Change",
            font=ctk.CTkFont(size=12),
            width=80,
            height=30,
            corner_radius=8,
            fg_color=("gray88", "gray28"),
            hover_color=("gray80", "gray35"),
            text_color=TEXT_PRIMARY,
            command=self._browse,
        ).pack(side="right", anchor="center")

    # ── Interaction ────────────────────────────────────────────────────────────

    def _bind_clicks(self):
        for w in self.winfo_children():
            self._bind_recursive(w)
        self.bind("<Button-1>", self._on_click)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _bind_recursive(self, widget):
        if isinstance(widget, ctk.CTkButton):
            # CTkButton has its own command — don't override click, but still track hover
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)
            return
        widget.bind("<Button-1>", self._on_click)
        widget.bind("<Enter>", self._on_enter)
        widget.bind("<Leave>", self._on_leave)
        for child in widget.winfo_children():
            self._bind_recursive(child)

    def _on_click(self, event=None):
        self._browse()

    def _on_enter(self, event=None):
        if not self._is_hovering:
            self._is_hovering = True
            self.configure(
                fg_color=DROP_HOVER,
                border_color=ACCENT,
            )

    def _on_leave(self, event=None):
        # Only leave if the mouse truly exited the top-level widget
        x, y = self.winfo_pointerxy()
        wx, wy = self.winfo_rootx(), self.winfo_rooty()
        ww, wh = self.winfo_width(), self.winfo_height()
        if not (wx <= x < wx + ww and wy <= y < wy + wh):
            self._is_hovering = False
            self.configure(
                fg_color=DROP_BG if self.selected_file is None else CARD_BG,
                border_color=CARD_BORDER,
            )

    def _setup_dnd(self):
        try:
            import tkinterdnd2  # noqa: F401
            self.drop_target_register("DND_Files")
            self.dnd_bind("<<Drop>>", self._on_drop)
        except Exception:
            pass

    def _on_drop(self, event):
        path = event.data.strip("{}")
        if os.path.isfile(path):
            self._set_file(Path(path))

    def _browse(self, event=None):
        extensions = registry.get_all_supported_extensions()
        filetypes = [("All supported", " ".join(f"*.{e}" for e in extensions))]
        filetypes.append(("All files", "*.*"))
        path = filedialog.askopenfilename(filetypes=filetypes)
        if path:
            self._set_file(Path(path))

    def _set_file(self, path: Path):
        self.selected_file = path
        # Tear down idle state, build selected state
        if hasattr(self, "_selected_frame"):
            self._selected_frame.destroy()
        self._build_selected_state(path)
        # Re-bind new children for hover
        self._bind_clicks()
        # Keep a tighter background for "loaded" state
        self.configure(fg_color=CARD_BG, border_color=CARD_BORDER)
        self.on_file_selected(path)

    def reset(self):
        self.selected_file = None
        if hasattr(self, "_selected_frame"):
            self._selected_frame.destroy()
        if not self._idle_frame.winfo_ismapped():
            self._idle_frame.pack(fill="both", expand=True, padx=30, pady=26)
        self.configure(fg_color=DROP_BG, border_color=CARD_BORDER)
        self._bind_clicks()


# ── Helpers ────────────────────────────────────────────────────────────────────

def _format_size(size_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"
