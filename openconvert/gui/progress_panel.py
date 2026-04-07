"""Progress panel — persistent progress bar, Convert CTA, result actions."""

import os
import subprocess
import sys
from pathlib import Path
from typing import Callable

import customtkinter as ctk

from openconvert.config import (
    ACCENT, ACCENT_HOVER, ACCENT_SUBTLE, ACCENT_TEXT,
    CARD_BG, CARD_BORDER,
    SUCCESS, ERROR,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED,
)


class ProgressPanel(ctk.CTkFrame):
    """
    Layout (always visible):

        ██████████████████░░░░  73%  Converting with NVENC...
        [          ⚡  Convert          ]
        [ 📄 Open File ]    [ 📁 Open Folder ]    (post-conversion only)
    """

    def __init__(self, master, on_convert: Callable[[], None], **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.on_convert = on_convert
        self._result_path: Path | None = None

        self._build()

    # ── Build ──────────────────────────────────────────────────────────────────

    def _build(self):
        # ── Progress row ──────────────────────────────────────────────────────
        progress_row = ctk.CTkFrame(self, fg_color="transparent")
        progress_row.pack(fill="x", pady=(0, 10))

        self._progress_bar = ctk.CTkProgressBar(
            progress_row,
            height=8,
            corner_radius=4,
            progress_color=ACCENT,
            fg_color=("gray88", "gray25"),
        )
        self._progress_bar.set(0)
        self._progress_bar.pack(side="left", fill="x", expand=True, padx=(0, 12))

        self._pct_label = ctk.CTkLabel(
            progress_row,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=TEXT_SECONDARY,
            width=38,
            anchor="e",
        )
        self._pct_label.pack(side="left")

        # ── Status message ─────────────────────────────────────────────────────
        self._status_label = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
            anchor="w",
        )
        self._status_label.pack(fill="x", pady=(0, 12))

        # ── Convert button ─────────────────────────────────────────────────────
        self._convert_btn = ctk.CTkButton(
            self,
            text="⚡   Convert",
            font=ctk.CTkFont(size=15, weight="bold"),
            height=46,
            corner_radius=12,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color=("white", "white"),
            command=self.on_convert,
            state="disabled",
        )
        self._convert_btn.pack(fill="x")

        # ── Post-conversion action buttons (hidden until done) ─────────────────
        self._action_row = ctk.CTkFrame(self, fg_color="transparent")
        # Packed on success only

        self._open_file_btn = ctk.CTkButton(
            self._action_row,
            text="📄  Open File",
            font=ctk.CTkFont(size=12),
            height=34,
            corner_radius=8,
            fg_color=("gray90", "gray22"),
            hover_color=("gray83", "gray30"),
            text_color=TEXT_PRIMARY,
            border_width=1,
            border_color=CARD_BORDER,
            command=self._open_file,
        )
        self._open_file_btn.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self._open_folder_btn = ctk.CTkButton(
            self._action_row,
            text="📁  Open Folder",
            font=ctk.CTkFont(size=12),
            height=34,
            corner_radius=8,
            fg_color=("gray90", "gray22"),
            hover_color=("gray83", "gray30"),
            text_color=TEXT_PRIMARY,
            border_width=1,
            border_color=CARD_BORDER,
            command=self._open_folder,
        )
        self._open_folder_btn.pack(side="left", fill="x", expand=True)

    # ── Public API ─────────────────────────────────────────────────────────────

    def set_ready(self, ready: bool):
        self._convert_btn.configure(state="normal" if ready else "disabled")

    def start_conversion(self):
        self._result_path = None
        self._action_row.pack_forget()
        self._progress_bar.set(0)
        self._pct_label.configure(text="0%")
        self._status_label.configure(text="Starting…", text_color=TEXT_MUTED)
        self._convert_btn.configure(state="disabled")

    def update_progress(self, percent: float, message: str):
        self._progress_bar.set(percent)
        pct_int = int(percent * 100)
        self._pct_label.configure(text=f"{pct_int}%")
        self._status_label.configure(text=message, text_color=TEXT_SECONDARY)

    def conversion_complete(self, result_path: Path):
        self._result_path = result_path
        self._progress_bar.set(1.0)
        self._pct_label.configure(text="100%")
        self._status_label.configure(
            text=f"✓  {result_path.name}",
            text_color=SUCCESS,
        )
        self._convert_btn.configure(state="normal")
        self._action_row.pack(fill="x", pady=(10, 0))

    def set_error(self, error: Exception):
        self._progress_bar.set(0)
        self._pct_label.configure(text="")
        self._status_label.configure(
            text=f"✗  {error}",
            text_color=ERROR,
        )
        self._convert_btn.configure(state="normal")
        self._action_row.pack_forget()

    def reset(self):
        self._result_path = None
        self._progress_bar.set(0)
        self._pct_label.configure(text="")
        self._status_label.configure(text="", text_color=TEXT_MUTED)
        self._convert_btn.configure(state="disabled")
        self._action_row.pack_forget()

    # ── File/folder openers ────────────────────────────────────────────────────

    def _open_file(self):
        if self._result_path and self._result_path.exists():
            _open_path(self._result_path)

    def _open_folder(self):
        if self._result_path and self._result_path.parent.exists():
            _open_path(self._result_path.parent)


def _open_path(path: Path):
    if sys.platform == "win32":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.run(["open", str(path)])
    else:
        subprocess.run(["xdg-open", str(path)])
