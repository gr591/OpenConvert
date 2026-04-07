"""Auto-discover and register converter modules.

The discovery process scans every subdirectory that contains an __init__.py
(i.e. every sub-package) and imports all .py modules within it.

To add a brand-new converter:
  1. Create a new file inside any category subfolder (e.g. converters/images/heif.py)
     OR create a new category subfolder with an __init__.py
  2. In that file, define a BaseConverter subclass and register it at module level
  3. That's it — this loader picks it up automatically on next launch
"""

import importlib
import logging
import os
import pkgutil

logger = logging.getLogger(__name__)

_pkg_dir = os.path.dirname(os.path.abspath(__file__))

for _entry in sorted(os.listdir(_pkg_dir)):
    _subdir = os.path.join(_pkg_dir, _entry)
    if not os.path.isdir(_subdir):
        continue
    if not os.path.exists(os.path.join(_subdir, "__init__.py")):
        continue

    _pkg = f"openconvert.converters.{_entry}"
    for _finder, _mod_name, _ispkg in pkgutil.iter_modules([_subdir]):
        _full_name = f"{_pkg}.{_mod_name}"
        try:
            importlib.import_module(_full_name)
        except ImportError as e:
            logger.debug("Could not load %s (missing dependency): %s", _full_name, e)
        except Exception as e:
            logger.warning("Error loading %s: %s", _full_name, e)
