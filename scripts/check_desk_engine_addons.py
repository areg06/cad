"""Small native console check, separate from the user's running CAD document."""

import json
import sys
import time
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "src"), str(root / "scripts")]
sys.path.append(str(Path(sys.executable).resolve().parents[1] / "lib"))
report = {
    "status": "FAIL",
    "kind": "actual native console geometry/mesh; not live UI or physical validation",
}
start = time.monotonic()
try:
    from check_structural_beam import _heavy_lease

    from aeroworkbench.adapters.process_metrics import own_process_memory
    from aeroworkbench.adapters.simulation_process import memory_pressure_flag

    report["pressure_before"] = memory_pressure_flag()
    if report["pressure_before"] != 1:
        report["status"] = "BLOCKED"
        raise ValueError("Native work requires normal memory pressure1")
    with _heavy_lease():
        import FreeCAD as App
        from aeroworkbench.adapters.freecad.desk_engine import (
            addon_shapes,
            export_addons,
        )
        from aeroworkbench.adapters.freecad.host import diagnostics
        from aeroworkbench.adapters.freecad.print_geometry import valid_solid

        assert not App.GuiUp
        shapes = addon_shapes()
        for shape in shapes.values():
            valid_solid(shape)
        exports = export_addons(shapes)
        report.update(
            host=diagnostics(),
            exports=exports,
            native_solids=len(shapes),
            physical="PENDING",
            source_documents_opened=False,
            pressure=memory_pressure_flag(),
            memory=own_process_memory(),
            elapsed_s=time.monotonic() - start,
        )
        assert report["pressure"] == 1
        assert report["memory"]["rss_bytes"] < 1024**3
        assert report["elapsed_s"] < 120
        report["status"] = "PASS"
except Exception:
    report["error"] = traceback.format_exc()
out = root / "projects/desk-engine/evidence/native-addons.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({k: v for k, v in report.items() if k not in ("exports",)}))
raise SystemExit(0 if report["status"] == "PASS" else 1)
