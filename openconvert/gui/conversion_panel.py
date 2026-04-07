"""Conversion settings panel — visual format selector and dynamic options."""

from typing import Any, Callable

import customtkinter as ctk

from openconvert.config import (
    ACCENT, ACCENT_SUBTLE, ACCENT_TEXT,
    CARD_BG, CARD_BORDER, DIVIDER,
    TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED,
    CATEGORY_ICONS,
)
from openconvert.core.base_converter import ConversionOption
from openconvert.core.registry import registry


class ConversionPanel(ctk.CTkFrame):
    """Card showing source → target format with auto-generated option widgets."""

    def __init__(self, master, on_settings_changed: Callable[[], None], **kwargs):
        super().__init__(
            master,
            fg_color=CARD_BG,
            border_width=1,
            border_color=CARD_BORDER,
            corner_radius=14,
            **kwargs,
        )
        self.on_settings_changed = on_settings_changed
        self._source_ext: str = ""
        self._option_vars: dict[str, Any] = {}
        self._current_options: list[ConversionOption] = []

        self._build()

    # ── Build ──────────────────────────────────────────────────────────────────

    def _build(self):
        self._inner = ctk.CTkFrame(self, fg_color="transparent")
        self._inner.pack(fill="both", expand=True, padx=22, pady=18)

        # ── Top row: category chip + format selector ───────────────────────────
        top = ctk.CTkFrame(self._inner, fg_color="transparent")
        top.pack(fill="x")

        # Category chip (left)
        self._category_chip = ctk.CTkLabel(
            top,
            text="—",
            font=ctk.CTkFont(size=12),
            fg_color=("gray88", "gray25"),
            text_color=TEXT_SECONDARY,
            corner_radius=10,
            padx=10,
            pady=4,
        )
        self._category_chip.pack(side="left")

        # Format arrow row (center-ish, right of chip)
        fmt_row = ctk.CTkFrame(top, fg_color="transparent")
        fmt_row.pack(side="left", padx=(20, 0))

        # Source badge
        self._source_badge = ctk.CTkLabel(
            fmt_row,
            text="?",
            font=ctk.CTkFont(size=16, weight="bold"),
            fg_color=ACCENT,
            text_color=("white", "white"),
            corner_radius=8,
            padx=14,
            pady=7,
            width=70,
        )
        self._source_badge.pack(side="left")

        ctk.CTkLabel(
            fmt_row,
            text="  →  ",
            font=ctk.CTkFont(size=18),
            text_color=TEXT_MUTED,
        ).pack(side="left")

        # Target dropdown
        self._target_var = ctk.StringVar(value="")
        self._target_dropdown = ctk.CTkComboBox(
            fmt_row,
            variable=self._target_var,
            values=[""],
            command=self._on_target_changed,
            state="disabled",
            width=150,
            height=38,
            font=ctk.CTkFont(size=14, weight="bold"),
            border_color=CARD_BORDER,
            button_color=ACCENT,
            button_hover_color=("gray75", "gray40"),
            corner_radius=8,
        )
        self._target_dropdown.pack(side="left")

        # ── Options area (shown below a divider when options exist) ────────────
        self._options_wrapper = ctk.CTkFrame(self._inner, fg_color="transparent")
        # Packed dynamically by _build_option_widgets

    # ── Public API ─────────────────────────────────────────────────────────────

    def update_for_file(self, source_ext: str):
        self._source_ext = source_ext.lower()
        upper = source_ext.upper()

        # Category chip
        cat = registry.get_category(source_ext)
        if cat:
            icon = CATEGORY_ICONS.get(cat.value, "")
            self._category_chip.configure(text=f"{icon}  {cat.value}")
        else:
            self._category_chip.configure(text="Unknown")

        # Source badge
        self._source_badge.configure(text=upper)

        # Populate targets
        targets = registry.get_target_formats(source_ext)
        if targets:
            display = [t.upper() for t in targets]
            self._target_dropdown.configure(values=display, state="normal")
            self._target_var.set(display[0])
            self._on_target_changed(display[0])
        else:
            self._target_dropdown.configure(values=["No conversions"], state="disabled")
            self._target_var.set("No conversions")
            self._clear_options()

    def get_target_ext(self) -> str:
        return self._target_var.get().lower()

    def get_options(self) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for opt in self._current_options:
            var = self._option_vars.get(opt.name)
            if var is None:
                result[opt.name] = opt.default
            elif isinstance(var, tuple):
                slider, opt_type, min_v, max_v = var
                actual = min_v + slider.get() * (max_v - min_v)
                result[opt.name] = int(round(actual)) if opt_type == "int" else actual
            elif isinstance(var, ctk.BooleanVar):
                result[opt.name] = var.get()
            else:
                result[opt.name] = var.get()
        return result

    def reset(self):
        self._source_ext = ""
        self._category_chip.configure(text="—")
        self._source_badge.configure(text="?")
        self._target_dropdown.configure(values=[""], state="disabled")
        self._target_var.set("")
        self._clear_options()

    # ── Internal ───────────────────────────────────────────────────────────────

    def _on_target_changed(self, value: str):
        target_ext = value.lower()
        converter = registry.get_converter(self._source_ext, target_ext)
        self._clear_options()
        if converter:
            opts = converter.get_options(self._source_ext, target_ext)
            self._current_options = opts
            self._build_option_widgets(opts)
        self.on_settings_changed()

    def _clear_options(self):
        for w in self._options_wrapper.winfo_children():
            w.destroy()
        self._option_vars.clear()
        self._current_options = []
        self._options_wrapper.pack_forget()

    def _build_option_widgets(self, options: list[ConversionOption]):
        if not options:
            return

        # Divider + label
        ctk.CTkFrame(self._options_wrapper, height=1, fg_color=DIVIDER).pack(
            fill="x", pady=(14, 12)
        )

        for opt in options:
            row = ctk.CTkFrame(self._options_wrapper, fg_color="transparent")
            row.pack(fill="x", pady=4)

            ctk.CTkLabel(
                row,
                text=opt.label,
                font=ctk.CTkFont(size=13),
                text_color=TEXT_SECONDARY,
                width=160,
                anchor="w",
            ).pack(side="left")

            if opt.type == "choice" and opt.choices:
                var = ctk.StringVar(value=str(opt.default))
                ctk.CTkComboBox(
                    row,
                    variable=var,
                    values=[str(c) for c in opt.choices],
                    width=160,
                    height=32,
                    corner_radius=7,
                    border_color=CARD_BORDER,
                ).pack(side="left")
                self._option_vars[opt.name] = var

            elif opt.type in ("int", "float"):
                min_v = opt.min_val if opt.min_val is not None else 0
                max_v = opt.max_val if opt.max_val is not None else 100
                default = opt.default if opt.default is not None else min_v

                val_lbl = ctk.CTkLabel(
                    row,
                    text=str(int(default) if opt.type == "int" else round(default, 2)),
                    font=ctk.CTkFont(size=13, weight="bold"),
                    text_color=TEXT_PRIMARY,
                    width=42,
                )

                def _make_cmd(lbl, otype, lo, hi):
                    def cmd(v):
                        actual = lo + v * (hi - lo)
                        actual = int(round(actual)) if otype == "int" else round(actual, 2)
                        lbl.configure(text=str(actual))
                    return cmd

                slider = ctk.CTkSlider(
                    row,
                    from_=0,
                    to=1,
                    number_of_steps=int(max_v - min_v) if opt.type == "int" else 100,
                    command=_make_cmd(val_lbl, opt.type, min_v, max_v),
                    width=220,
                    button_color=ACCENT,
                    button_hover_color=("gray55", "gray70"),
                    progress_color=ACCENT,
                )
                initial = (default - min_v) / (max_v - min_v) if max_v != min_v else 0
                slider.set(initial)
                slider.pack(side="left", padx=(0, 8))
                val_lbl.pack(side="left")
                self._option_vars[opt.name] = (slider, opt.type, min_v, max_v)

            elif opt.type == "bool":
                var = ctk.BooleanVar(value=bool(opt.default))
                ctk.CTkSwitch(
                    row,
                    text="",
                    variable=var,
                    onvalue=True,
                    offvalue=False,
                    progress_color=ACCENT,
                ).pack(side="left")
                self._option_vars[opt.name] = var

        self._options_wrapper.pack(fill="x")
