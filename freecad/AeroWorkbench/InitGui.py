"""Developer workbench entry point installed under the host's discovered Mod path."""

import sys
from pathlib import Path

import FreeCAD as App

# Resolve the developer symlink rather than assuming a platform-specific repo path.
workbench_dir = Path(App.getUserAppDataDir()) / "Mod" / "AeroWorkbench"
workbench_root = workbench_dir.resolve()
source_dir = workbench_root / "src"
if not (source_dir / "aeroworkbench").is_dir():
    source_dir = workbench_root.parents[1] / "src"
if str(source_dir) not in sys.path:
    sys.path.insert(0, str(source_dir))

from aeroworkbench.adapters.freecad.workbench import register_workbench  # noqa: E402

register_workbench()
