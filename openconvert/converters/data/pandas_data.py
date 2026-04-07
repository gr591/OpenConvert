"""Data/spreadsheet format converter using pandas and standard library.

Supported formats: CSV, TSV, JSON, YAML, TOML, XML, XLSX, INI

To add a new data format:
  1. Add an entry to FORMATS
  2. Add the extension to _ALL_EXTS
  3. Add read logic in _read_source
  4. Add write logic in _write_target
"""

import configparser
import json
from pathlib import Path
from typing import Any, Callable

import pandas as pd
import yaml

try:
    import toml as toml_lib
    HAS_TOML = True
except ImportError:
    toml_lib = None
    HAS_TOML = False

try:
    import openpyxl  # noqa: F401
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

from openconvert.core.base_converter import BaseConverter, Category, ConversionOption, FormatInfo
from openconvert.core.registry import registry

FORMATS = {
    "csv":  FormatInfo("csv",  "CSV File",            Category.DATA, "text/csv"),
    "tsv":  FormatInfo("tsv",  "TSV File",            Category.DATA, "text/tab-separated-values"),
    "json": FormatInfo("json", "JSON File",           Category.DATA, "application/json"),
    "yaml": FormatInfo("yaml", "YAML File",           Category.DATA, "application/x-yaml"),
    "yml":  FormatInfo("yml",  "YAML File",           Category.DATA, "application/x-yaml"),
    "toml": FormatInfo("toml", "TOML File",           Category.DATA, "application/toml"),
    "xml":  FormatInfo("xml",  "XML File",            Category.DATA, "application/xml"),
    "xlsx": FormatInfo("xlsx", "Excel Spreadsheet",   Category.DATA, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    "ini":  FormatInfo("ini",  "INI Config",          Category.DATA, "text/plain"),
}

_ALL_EXTS = ["csv", "tsv", "json", "yaml", "toml", "xml", "xlsx", "ini"]


def _read_source(source: Path, ext: str) -> Any:
    text = source.read_text(encoding="utf-8")
    if ext == "csv":
        return pd.read_csv(source)
    if ext == "tsv":
        return pd.read_csv(source, sep="\t")
    if ext == "xlsx":
        return pd.read_excel(source)
    if ext == "json":
        return json.loads(text)
    if ext in ("yaml", "yml"):
        return yaml.safe_load(text)
    if ext == "toml":
        if not HAS_TOML:
            raise ImportError("toml package required: pip install toml")
        return toml_lib.loads(text)
    if ext == "xml":
        return pd.read_xml(source)
    if ext == "ini":
        cp = configparser.ConfigParser()
        cp.read_string(text)
        return {s: dict(cp[s]) for s in cp.sections()}
    raise ValueError(f"Unsupported source format: {ext}")


def _to_dataframe(data: Any) -> pd.DataFrame:
    if isinstance(data, pd.DataFrame):
        return data
    if isinstance(data, list):
        return pd.DataFrame(data)
    if isinstance(data, dict):
        try:
            return pd.DataFrame.from_dict(data, orient="index")
        except (ValueError, TypeError):
            return pd.DataFrame([data])
    return pd.DataFrame([{"value": str(data)}])


def _to_dict(data: Any) -> Any:
    if isinstance(data, pd.DataFrame):
        return data.to_dict(orient="records")
    return data


def _write_target(data: Any, target: Path, ext: str, options: dict):
    if ext == "csv":
        _to_dataframe(data).to_csv(target, sep=options.get("delimiter", ","), index=False, encoding="utf-8")
    elif ext == "tsv":
        _to_dataframe(data).to_csv(target, sep="\t", index=False, encoding="utf-8")
    elif ext == "xlsx":
        _to_dataframe(data).to_excel(target, sheet_name=options.get("sheet_name", "Sheet1"), index=False)
    elif ext == "json":
        target.write_text(json.dumps(_to_dict(data), indent=int(options.get("indent", 2)),
                                     default=str, ensure_ascii=False), encoding="utf-8")
    elif ext in ("yaml", "yml"):
        target.write_text(yaml.dump(_to_dict(data), default_flow_style=False,
                                    indent=int(options.get("indent", 2)), allow_unicode=True), encoding="utf-8")
    elif ext == "toml":
        if not HAS_TOML:
            raise ImportError("toml package required: pip install toml")
        d = _to_dict(data)
        if isinstance(d, list):
            d = {"data": d}
        target.write_text(toml_lib.dumps(d), encoding="utf-8")
    elif ext == "xml":
        _to_dataframe(data).to_xml(target, index=False)
    elif ext == "ini":
        d = _to_dict(data)
        cp = configparser.ConfigParser()
        if isinstance(d, dict) and all(isinstance(v, dict) for v in d.values()):
            for section, values in d.items():
                cp[str(section)] = {str(k): str(v) for k, v in values.items()}
        elif isinstance(d, list):
            for i, row in enumerate(d):
                cp[f"item_{i}"] = {str(k): str(v) for k, v in row.items()}
        else:
            cp["default"] = {str(k): str(v) for k, v in d.items()}
        with open(target, "w", encoding="utf-8") as f:
            cp.write(f)
    else:
        raise ValueError(f"Unsupported target format: {ext}")


class PandasDataConverter(BaseConverter):
    def name(self) -> str:
        return "Data Converter (pandas)"

    def category(self) -> Category:
        return Category.DATA

    def supported_conversions(self) -> list[tuple[str, str]]:
        pairs = [(s, t) for s in _ALL_EXTS for t in _ALL_EXTS if s != t]
        for tgt in _ALL_EXTS:
            if tgt not in ("yaml", "yml"):
                pairs.append(("yml", tgt))
        return pairs

    def get_options(self, source_ext: str, target_ext: str) -> list[ConversionOption]:
        opts = []
        tgt = target_ext.lower()
        if tgt in ("json", "yaml", "yml"):
            opts.append(ConversionOption(name="indent", label="Indent", type="int",
                                         default=2, min_val=0, max_val=8))
        if tgt == "csv":
            opts.append(ConversionOption(name="delimiter", label="Delimiter", type="choice",
                                         default=",", choices=[",", ";", "|", "\\t"]))
        if tgt == "xlsx":
            opts.append(ConversionOption(name="sheet_name", label="Sheet Name", type="choice",
                                         default="Sheet1", choices=["Sheet1", "Data", "Export"]))
        return opts

    def convert(
        self,
        source: Path,
        target: Path,
        options: dict[str, Any] | None = None,
        progress: Callable[[float, str], None] | None = None,
    ) -> Path:
        options = options or {}
        src_ext = source.suffix.lstrip(".").lower()
        tgt_ext = target.suffix.lstrip(".").lower()
        if src_ext == "yml":
            src_ext = "yaml"

        if progress:
            progress(0.2, f"Reading {src_ext.upper()}...")
        data = _read_source(source, src_ext)

        if progress:
            progress(0.6, f"Writing {tgt_ext.upper()}...")
        _write_target(data, target, tgt_ext, options)

        if progress:
            progress(1.0, "Done")
        return target


# ── Registration ─────────────────────────────────────────────────────────────
_converter = PandasDataConverter()
for _ext, _info in FORMATS.items():
    registry.register_format(_ext, _info)
for _src, _tgt in _converter.supported_conversions():
    registry.register(_converter, _src, _tgt)
