"""Main window — branded header + panel orchestration."""

from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from openconvert.config import (
    APP_NAME, APP_VERSION,
    ACCENT, ACCENT_SUBTLE, ACCENT_TEXT,
    HEADER_BG, CARD_BORDER, DIVIDER,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED,
)
from openconvert.core.conversion_task import ConversionTask
from openconvert.core.registry import registry
from openconvert.gui.file_panel import FilePanel
from openconvert.gui.conversion_panel import ConversionPanel
from openconvert.gui.progress_panel import ProgressPanel


class MainWindow(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self._source_path: Path | None = None
        self._task: ConversionTask | None = None

        self._build_header()
        ctk.CTkFrame(self, height=1, fg_color=DIVIDER).pack(fill="x")
        self._build_content()

    # ── Header ────────────────────────────────────────────────────────────────

    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color=HEADER_BG, corner_radius=0)
        header.pack(fill="x")

        inner = ctk.CTkFrame(header, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=13)

        # Left: logo + name + tagline
        left = ctk.CTkFrame(inner, fg_color="transparent")
        left.pack(side="left")

        ctk.CTkLabel(
            left,
            text="⚡",
            font=ctk.CTkFont(size=20),
        ).pack(side="left")

        ctk.CTkLabel(
            left,
            text=APP_NAME,
            font=ctk.CTkFont(size=19, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left", padx=(6, 10))

        ctk.CTkLabel(
            left,
            text="Universal File Converter",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
        ).pack(side="left", pady=(3, 0))

        # Right: version badge + format count
        right = ctk.CTkFrame(inner, fg_color="transparent")
        right.pack(side="right")

        n_formats = len(registry.get_all_supported_extensions())
        if n_formats:
            ctk.CTkLabel(
                right,
                text=f"{n_formats} formats",
                font=ctk.CTkFont(size=11),
                fg_color=("gray88", "gray25"),
                text_color=TEXT_SECONDARY,
                corner_radius=10,
                padx=8,
                pady=3,
            ).pack(side="right", padx=(6, 0))

        ctk.CTkLabel(
            right,
            text=f"v{APP_VERSION}",
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color=ACCENT_SUBTLE,
            text_color=ACCENT_TEXT,
            corner_radius=10,
            padx=8,
            pady=3,
        ).pack(side="right")

    # ── Content ───────────────────────────────────────────────────────────────

    def _build_content(self):
        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=24, pady=20)

        self.file_panel = FilePanel(content, on_file_selected=self._on_file_selected)
        self.file_panel.pack(fill="x", pady=(0, 12))

        self.conversion_panel = ConversionPanel(
            content, on_settings_changed=self._on_settings_changed
        )
        self.conversion_panel.pack(fill="x", pady=(0, 12))

        self.progress_panel = ProgressPanel(content, on_convert=self._start_conversion)
        self.progress_panel.pack(fill="x")

    # ── Callbacks ─────────────────────────────────────────────────────────────

    def _on_file_selected(self, path: Path):
        self._source_path = path
        self.progress_panel.reset()

        ext = registry.detect_extension(path.name) or path.suffix.lstrip(".").lower()
        if ext:
            self.conversion_panel.update_for_file(ext)
            targets = registry.get_target_formats(ext)
            self.progress_panel.set_ready(bool(targets))
        else:
            self.conversion_panel.reset()
            self.progress_panel.set_ready(False)

    def _on_settings_changed(self):
        pass

    def _start_conversion(self):
        if not self._source_path:
            return

        source_ext = (
            registry.detect_extension(self._source_path.name)
            or self._source_path.suffix.lstrip(".").lower()
        )
        target_ext = self.conversion_panel.get_target_ext()
        converter = registry.get_converter(source_ext, target_ext)

        if not converter:
            self.progress_panel.set_error(
                ValueError(f"No converter for {source_ext} → {target_ext}")
            )
            return

        ok, msg = converter.validate_dependencies()
        if not ok:
            self.progress_panel.set_error(RuntimeError(msg))
            return

        target_path = self._source_path.with_suffix("." + target_ext)
        if target_path.exists():
            save_path = filedialog.asksaveasfilename(
                defaultextension=f".{target_ext}",
                initialfile=target_path.name,
                initialdir=str(target_path.parent),
                filetypes=[
                    (f"{target_ext.upper()} file", f"*.{target_ext}"),
                    ("All files", "*.*"),
                ],
            )
            if not save_path:
                return
            target_path = Path(save_path)

        self.progress_panel.start_conversion()

        self._task = ConversionTask(
            converter=converter,
            source=self._source_path,
            target=target_path,
            options=self.conversion_panel.get_options(),
            on_progress=self.progress_panel.update_progress,
            on_complete=self.progress_panel.conversion_complete,
            on_error=self.progress_panel.set_error,
        )
        self._task.start(self.winfo_toplevel())
