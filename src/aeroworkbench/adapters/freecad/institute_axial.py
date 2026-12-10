"""Memory-conscious native grouping for the separate-part institute model."""

from .engine_print_kit import PrintableEngineProxy
from .host import ensure_main_thread


class InstituteEngineProxy(PrintableEngineProxy):
    """Keep actual parts selectable without building a duplicate display solid."""

    def execute(self, obj):
        ensure_main_thread()
        if not 1 <= len(obj.PhysicalParts) <= 512:
            raise ValueError("Institute assembly supports 1–512 physical parts")
        # PhysicalParts contains every real solid. This hidden organizer has no
        # aggregate Shape, avoiding a second tessellation of the entire engine.


def core_nozzle_quarter(spec):
    """Convergent outer tailpipe, with existing flange pitch and an open exit."""
    import Part

    import FreeCAD as App
    from aeroworkbench.domain.engine_printing import CaseModule
    from aeroworkbench.domain.institute_axial import teaching_definition

    from .engine_print_geometry import case_quarter
    from .print_geometry import valid_solid

    ensure_main_thread()
    nozzle = teaching_definition(spec)["core_nozzle"]
    start, end = nozzle["start_mm"], nozzle["exit_mm"]
    extension = 2.4
    slope = (nozzle["exit_radius_mm"] - nozzle["inlet_radius_mm"]) / (end - start)
    module = CaseModule(
        "CoreNozzle",
        start / spec.length_mm,
        (end + extension) / spec.length_mm,
        nozzle["inlet_radius_mm"],
        nozzle["exit_radius_mm"] + slope * extension,
        3.0,
    )
    # The generic quarter has two axial flanges. Trim away its aft flange;
    # leave a smooth open nozzle lip at the requested exit radius.
    shape = case_quarter(module, spec, ())
    clip = Part.makeBox(
        end - start + 0.01, 400, 400, App.Vector(start - 0.01, -200, -200)
    )
    return valid_solid(shape.common(clip).removeSplitter())


def install_revision(
    doc, source, expected_sha256, native_result, reopen_result, backup, target
):
    """Replace only this project's owned v1 engine, retaining its chat and backup."""
    import hashlib
    from pathlib import Path

    import FreeCADGui as Gui

    import FreeCAD as App
    from aeroworkbench.domain.model import Project
    from aeroworkbench.domain.private_jet_kit import (
        DOCUMENT_NAME,
        INITIAL_REVISION,
        PROJECT_ID,
        TERMINAL_ID,
    )

    from . import project_terminals
    from .engine_print_kit import initialise_print_view
    from .execution import native_command
    from .workspace import current_workspace
    from .workspace_document import _reference_budget

    ensure_main_thread()
    manager = project_terminals._manager
    if (
        App.ActiveDocument is not doc
        or doc.Name != DOCUMENT_NAME
        or manager is None
        or manager.context().key != TERMINAL_ID
        or doc.getObject("AeroPrivateJetKit") is None
        or len(doc.PrintableEngine.PhysicalParts) != 128
    ):
        raise ValueError("Reinspect this exact revision1 project before replacement")
    original_json = doc.AeroProject.ProjectJSON
    original = Project.from_json(original_json)
    if original.id != PROJECT_ID or original.geometry.id != INITIAL_REVISION:
        raise ValueError("Original project identity/revision changed")
    if hashlib.sha256(Path(source).read_bytes()).hexdigest() != expected_sha256:
        raise ValueError("Accepted institute source changed")
    if (
        native_result.get("status") != "PASS"
        or native_result.get("native_sha256") != expected_sha256
        or reopen_result.get("status") != "PASS"
        or reopen_result.get("source_sha256") != expected_sha256
    ):
        raise ValueError("Native construction and fresh reopen must both pass")
    if Path(backup).exists() or Path(target).exists():
        raise ValueError("Use fresh preservation and revision paths")
    workspace = current_workspace()
    panel = manager.sessions[TERMINAL_ID][1]
    terminal = panel.terminal
    pids = (terminal.value("pid"), terminal.value("foreground")) if terminal else None
    with native_command(), _reference_budget():
        Path(backup).parent.mkdir(parents=True, exist_ok=True)
        doc.saveCopy(str(backup))
        workspace.motion_controls.close()
        workspace.airflow_controls.close()
        workspace.exploded_view.clear()
        Gui.Selection.clearSelection()
        old_root = doc.PrintableEngine
        owned = tuple(old_root.OwnedFeatures)
        doc.openTransaction("Institute axial teaching revision2")
        try:
            old_root.PhysicalParts = []
            old_root.OwnedFeatures = []
            for obj in owned:
                doc.removeObject(obj.Name)
            doc.removeObject(old_root.Name)
            doc.removeObject("AeroPrivateJetKit")
            doc.mergeProject(str(source))
            doc.recompute()
            if (
                doc.getObject("AeroInstituteKit") is None
                or len(doc.PrintableEngine.PhysicalParts) != 434
                or doc.AeroProject.ProjectJSON != original_json
                or not doc.PrintableEngine.Shape.isNull()
            ):
                raise ValueError("Separate-part institute installation differs")
            initialise_print_view(doc)
            for obj in doc.PrintableEngine.PhysicalParts:
                if obj.PrintPart.endswith("-quarter"):
                    index = int(obj.Label.rsplit(" ", 1)[-1])
                    obj.ViewObject.Visibility = index not in (1, 2)
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        doc.Label = "Aviation Institute - Axial Engine v2"
        doc.saveAs(str(target))
        if terminal is not None:
            assert panel.terminal is terminal
            assert (terminal.value("pid"), terminal.value("foreground")) == pids
        assert manager.context().key == TERMINAL_ID
        manager.context_file(manager.context())
    return {
        "status": "PASS",
        "kind": "actual same-project axial revision installation",
        "parts": 434,
        "same_terminal_id": TERMINAL_ID,
        "project_metadata_preserved": doc.AeroProject.ProjectJSON == original_json,
        "original_shell_pid": pids[0] if pids else None,
        "original_foreground_pid": pids[1] if pids else None,
        "backup": str(backup),
        "target": str(target),
        "source_sha256": expected_sha256,
        "duplicate_aggregate_shape": False,
    }
