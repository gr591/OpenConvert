"""Converter registry — maps (source_ext, target_ext) pairs to converter instances."""

from openconvert.core.base_converter import BaseConverter, Category, FormatInfo


class ConverterRegistry:
    def __init__(self):
        self._converters: dict[tuple[str, str], BaseConverter] = {}
        self._format_info: dict[str, FormatInfo] = {}
        self._known_extensions: list[str] = []

    def register(self, converter: BaseConverter, source_ext: str, target_ext: str):
        key = (source_ext.lower(), target_ext.lower())
        self._converters[key] = converter
        for ext in (source_ext.lower(), target_ext.lower()):
            if ext not in self._known_extensions:
                self._known_extensions.append(ext)
                self._known_extensions.sort(key=lambda e: -len(e))

    def register_format(self, ext: str, info: FormatInfo):
        self._format_info[ext.lower()] = info

    def get_category(self, ext: str) -> Category | None:
        info = self._format_info.get(ext.lower())
        return info.category if info else None

    def get_target_formats(self, source_ext: str) -> list[str]:
        src = source_ext.lower()
        return sorted({tgt for (s, tgt) in self._converters if s == src})

    def get_converter(self, source_ext: str, target_ext: str) -> BaseConverter | None:
        return self._converters.get((source_ext.lower(), target_ext.lower()))

    def get_all_supported_extensions(self) -> list[str]:
        return list(self._known_extensions)

    def get_format_info(self, ext: str) -> FormatInfo | None:
        return self._format_info.get(ext.lower())

    def detect_extension(self, filename: str) -> str | None:
        name = filename.lower()
        for ext in self._known_extensions:
            if name.endswith("." + ext):
                return ext
        return None

    def get_all_source_extensions(self) -> list[str]:
        return sorted({src for (src, _) in self._converters})


registry = ConverterRegistry()
