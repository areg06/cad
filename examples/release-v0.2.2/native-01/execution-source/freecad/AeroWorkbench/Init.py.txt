"""Register known persisted proxy classes for GUI and console document restore."""

import sys
from pathlib import Path

import FreeCAD as App

workbench_dir = Path(App.getUserAppDataDir()) / "Mod" / "AeroWorkbench"
workbench_root = workbench_dir.resolve()
source_dir = workbench_root / "src"
if not (source_dir / "aeroworkbench").is_dir():
    source_dir = workbench_root.parents[1] / "src"
if str(source_dir) not in sys.path:
    sys.path.insert(0, str(source_dir))

from aeroworkbench.adapters.freecad.durability import register_proxy_types  # noqa: E402

register_proxy_types()
