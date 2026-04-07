"""Threaded conversion wrapper for running conversions without blocking the GUI."""

import threading
from pathlib import Path
from typing import Any, Callable

from openconvert.core.base_converter import BaseConverter


class ConversionTask:
    def __init__(
        self,
        converter: BaseConverter,
        source: Path,
        target: Path,
        options: dict[str, Any] | None,
        on_progress: Callable[[float, str], None],
        on_complete: Callable[[Path], None],
        on_error: Callable[[Exception], None],
    ):
        self.converter = converter
        self.source = source
        self.target = target
        self.options = options
        self.on_progress = on_progress
        self.on_complete = on_complete
        self.on_error = on_error
        self._root = None
        self._thread = None

    def start(self, root):
        self._root = root
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        try:
            result = self.converter.convert(
                self.source,
                self.target,
                self.options,
                progress=self._progress_wrapper,
            )
            self._root.after(0, self.on_complete, result)
        except Exception as e:
            self._root.after(0, self.on_error, e)

    def _progress_wrapper(self, percent: float, message: str):
        self._root.after(0, self.on_progress, percent, message)
