"""Main application class."""

import customtkinter as ctk

from openconvert.config import APP_NAME, WINDOW_WIDTH, WINDOW_HEIGHT, MIN_WIDTH, MIN_HEIGHT

# Trigger converter auto-registration
import openconvert.converters  # noqa: F401

from openconvert.gui.main_window import MainWindow


class OpenConvertApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(MIN_WIDTH, MIN_HEIGHT)

        ctk.set_appearance_mode("system")
        ctk.set_default_color_theme("blue")

        self.main_window = MainWindow(self)
        self.main_window.pack(fill="both", expand=True)
