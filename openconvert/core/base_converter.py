"""Base converter class and supporting types."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable


class Category(str, Enum):
    IMAGE = "Image"
    DOCUMENT = "Document"
    AUDIO = "Audio"
    VIDEO = "Video"
    DATA = "Data/Spreadsheet"
    ARCHIVE = "Archive"
    FONT = "Font"
    EBOOK = "Ebook"
    THREED = "3D Model"


@dataclass
class ConversionOption:
    name: str
    label: str
    type: str  # "int", "float", "choice", "bool"
    default: Any
    choices: list | None = None
    min_val: float | None = None
    max_val: float | None = None


@dataclass
class FormatInfo:
    extension: str
    display_name: str
    category: Category
    mime_type: str = ""


class BaseConverter(ABC):
    @abstractmethod
    def name(self) -> str:
        ...

    @abstractmethod
    def category(self) -> Category:
        ...

    @abstractmethod
    def supported_conversions(self) -> list[tuple[str, str]]:
        ...

    def get_options(self, source_ext: str, target_ext: str) -> list[ConversionOption]:
        return []

    @abstractmethod
    def convert(
        self,
        source: Path,
        target: Path,
        options: dict[str, Any] | None = None,
        progress: Callable[[float, str], None] | None = None,
    ) -> Path:
        ...

    def validate_dependencies(self) -> tuple[bool, str]:
        return True, ""
