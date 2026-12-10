"""Copy the current native state without changing its path or unsaved flag."""

import json
from pathlib import Path

import FreeCADGui as Gui

import FreeCAD as App
from aeroworkbench.adapters.freecad.host import ensure_main_thread
from aeroworkbench.adapters.freecad.workspace import current_workspace

ensure_main_thread()
folder = Path(__file__).resolve().parent / "evidence"
doc = App.ActiveDocument
assert doc is not None and doc.getObject("CourseworkMechanism") is not None
gui = Gui.getDocument(doc.Name)
workspace = current_workspace()
controls = workspace.mechanism_controls
record = {
    "kind": "live native GUI API snapshot, original document unchanged",
    "name": doc.Name,
    "label": doc.Label,
    "file": doc.FileName,
    "modified": bool(gui.Modified),
    "revision": doc.CourseworkMechanism.DesignRevision,
    "parts": len(doc.CourseworkMechanism.Group),
    "angle_deg": controls.view.phi,
    "playing": controls.playing,
    "exploded": controls.view.exploded,
    "host_version": App.Version(),
    "save_copy_api": App.ActiveDocument.saveCopy.__doc__,
}
try:
    doc.saveCopy(str(folder / "live-before.FCStd"))
finally:
    gui.Modified = record["modified"]
assert doc.FileName == record["file"] and bool(gui.Modified) == record["modified"]
(folder / "live-before.json").write_text(json.dumps(record, indent=2) + "\n")
print("LOW_METAL_SNAPSHOT", record["revision"], record["parts"], record["modified"])
