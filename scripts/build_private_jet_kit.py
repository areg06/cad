#!/usr/bin/env python3
"""Prepare a candidate definition or run resource-gated native kit acceptance.

--prepare never imports CAD. --native requires the pinned bundled Python.
Failed/blocked runs retain their own evidence; no installer is run here.
"""
# ruff: noqa: E402

import argparse
import fcntl
import hashlib
import json
import math
import os
import sys
import time
import traceback
from dataclasses import asdict
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

from aeroworkbench.domain.private_jet_kit import plan

PROJECT = ROOT / "projects/private-jet-trainer"


def print_mesh(shape, target, fmt, label):
    """Canonicalize OCCT seam noise on a .001 mm grid, then validate bytes.

    native-05 retains four triangles whose shortest edge was ~1.9e-14 mm.
    The native 3MF writer uses six significant digits and can merge tiny edges
    at this model's size. A .001 mm grid is representable in both output formats
    and is much finer than the .08 mm tessellation tolerance. Collapsed facets
    are removed before export; manifold/degeneracy checks remain unchanged.
    """
    import Mesh
    import MeshPart

    from aeroworkbench.domain.export_validation import check_mesh, parse_mesh

    raw = MeshPart.meshFromShape(
        Shape=shape,
        LinearDeflection=0.08,
        AngularDeflection=math.radians(10),
        Relative=False,
    )
    points, faces = raw.Topology
    points = [tuple(round(float(value), 3) for value in point) for point in points]
    triangles = [tuple(points[i] for i in face) for face in faces]
    kept = [t for t in triangles if len(set(t)) == 3]
    mesh = Mesh.Mesh(kept)
    mesh.write(str(target), "3MF" if fmt == "3mf" else "STL", label)
    checked = check_mesh(parse_mesh(target.read_bytes(), fmt), expected_components=1)
    if not checked.passed:
        raise ValueError(
            "Canonicalized print mesh still fails: " + str(asdict(checked))
        )
    error = sum(checked.signed_volumes_mm3) - shape.Volume
    if abs(error) > max(0.02, shape.Volume * 0.01):
        raise ValueError("Print mesh volume differs from native solid by more than 1%")
    b = shape.optimalBoundingBox(False, False)
    native_bounds = ((b.XMin, b.YMin, b.ZMin), (b.XMax, b.YMax, b.ZMax))
    if any(
        abs(a - c) > 0.16
        for native, parsed in zip(native_bounds, checked.bounds_mm)
        for a, c in zip(native, parsed)
    ):
        raise ValueError(
            "Print mesh bounds differ from native solid by more than .16 mm"
        )
    return {
        **asdict(checked),
        "passed": True,
        "self_intersection_checked": False,
        "coordinate_grid_mm": 0.001,
        "removed_numerical_degenerates": len(triangles) - len(kept),
        "volume_error_mm3": error,
        "volume_relative_tolerance": 0.01,
        "bounds_tolerance_mm": 0.16,
    }


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def prepare():
    value = plan()
    write_json(PROJECT / "design-plan.json", value)
    return value


def native(folder):
    from aeroworkbench.adapters.process_metrics import own_process_memory
    from aeroworkbench.adapters.simulation_process import memory_pressure_flag

    folder = Path(folder).resolve()
    if folder.exists():
        raise ValueError("Use a new run folder to preserve earlier evidence")
    folder.mkdir(parents=True)
    start = time.monotonic()
    report = {
        "status": "FAIL",
        "kind": "actual resource admission; native only if admitted",
        "pid": os.getpid(),
        "native_started": False,
        "physical_fit": "PENDING",
    }
    documents = []
    try:
        report["pressure_before"] = memory_pressure_flag()
        if report["pressure_before"] != 1:
            report["status"] = "BLOCKED"
            raise ValueError("Native generation requires memory pressure1(normal)")
        lock_path = ROOT / "tmp/prompt32/native-heavy.lock"
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        if lock_path.is_symlink():
            raise ValueError("Linked heavy-worker lease refused")
        with lock_path.open("a+b") as lease:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if "FreeCAD" not in sys.modules:
                raise ValueError(
                    "Use scripts/run_private_jet_native.py with the initialized "
                    "FreeCAD console; direct extension import is unsupported"
                )
            import FreeCAD as App
            from aeroworkbench.adapters.freecad.host import diagnostics
            from aeroworkbench.adapters.freecad.print_geometry import (
                bounds,
                valid_solid,
            )
            from aeroworkbench.adapters.freecad.private_jet_kit import bed_shape, build

            assert not App.GuiUp, "Acceptance must not mutate the user's live host"
            report.update(native_started=True, host=diagnostics())
            samples = []

            def checkpoint(name):
                memory = own_process_memory()
                sample = {
                    "part": name,
                    "elapsed_s": time.monotonic() - start,
                    "pressure": memory_pressure_flag(),
                    "memory": memory,
                }
                samples.append(sample)
                if sample["pressure"] != 1 or memory["rss_bytes"] > 1024**3:
                    raise ValueError("Native resource gate stopped work")
                if sample["elapsed_s"] > 120:
                    raise ValueError("Native 120 second phase limit reached")
                print(name, flush=True)

            parts = build(checkpoint=checkpoint)
            report["samples"] = samples
            by_name = {p["definition"].name: p for p in parts}
            from aeroworkbench.adapters.freecad import engine_print_geometry as g
            from aeroworkbench.domain.private_jet_kit import rows

            interfaces = []
            for row in rows():
                checkpoint(row.name + " repeated-interface proof")
                blade = by_name[row.name + "-blade"]["shape"]
                disc = by_name[row.name + "-disc"]["shape"]
                neighbor = blade.copy(True, False)
                neighbor.rotate(
                    App.Vector(), App.Vector(1, 0, 0), 360 / row.blade_count
                )
                envelope = g.cylinder_x(
                    row.tip_radius_mm + 20, 80, -40, 720 / row.blade_count
                )
                envelope.rotate(
                    App.Vector(), App.Vector(1, 0, 0), -360 / row.blade_count
                )
                ring = by_name[row.name + "-retainer"]["shape"].copy(True, False)
                half = row.root_length_mm / 2 + 0.2
                ring.translate(App.Vector(half, 0, 0))
                rear = blade.common(ring).Volume
                ring.translate(
                    App.Vector(-2 * half - (2.4 if row.role == "fan" else 1.6), 0, 0)
                )
                values = {
                    "row": row.name,
                    "hub_blade_mm3": blade.common(disc).Volume,
                    "adjacent_blade_mm3": blade.common(neighbor).Volume,
                    "outside_two_pitch_sector_mm3": blade.cut(envelope).Volume,
                    "front_retainer_blade_mm3": blade.common(ring).Volume,
                    "rear_retainer_blade_mm3": rear,
                }
                if any(v > 1e-5 for key, v in values.items() if key != "row"):
                    raise ValueError(
                        "Repeated rotor interface collision: " + str(values)
                    )
                # Outside the inner holes, the disc has N identical root slots.
                # Its three bolt holes are entirely below the blade root radius.
                assert row.hub_radius_mm * 0.55 + 1.7 < row.hub_radius_mm - 3
                interfaces.append(values)
            report["repeated_interface_proofs"] = interfaces
            doc = App.newDocument("PrivateJetUniqueParts")
            assembly = App.newDocument("PrivateJetAssembly")
            documents.extend([doc.Name, assembly.Name])
            records, solids, radial, rotor_members = [], [], {}, {}
            from aeroworkbench.domain.private_jet_kit import FRAMES, rows

            row_map = {r.name: r for r in rows()}
            frame_map = {name: bore for name, _, bore, _, _ in FRAMES}

            def radial_envelope(part):
                # These are bounds of the CSG primitives used by the builder,
                # invariant under its X-axis placements; not mesh sampling.
                p = part["definition"]
                name = p.name
                if name.endswith("-blade"):
                    row = row_map[name.removesuffix("-blade")]
                    box = part["shape"].BoundBox
                    return row.hub_radius_mm - 3, math.hypot(
                        max(abs(box.YMin), abs(box.YMax)),
                        max(abs(box.ZMin), abs(box.ZMax)),
                    )
                if name.endswith("-disc"):
                    row = row_map[name.removesuffix("-disc")]
                    return (8.2 if row.role == "hpt" else 3.8), row.hub_radius_mm
                if name.endswith("-retainer"):
                    row = row_map[name.removesuffix("-retainer")]
                    return (
                        11.2 if row.role == "hpt" else 6.2
                    ), row.hub_radius_mm + 0.15
                if name in frame_map:
                    return frame_map[name], 86.3
                return {
                    "Centrifugal-impeller": (8.2, 45),
                    "LP-shaft-front": (0, 4),
                    "LP-shaft-rear": (0, 4),
                    "HP-hollow-shaft": (4.4, 9),
                    "LP-locking-collar": (3.8, 10),
                    "HP-locking-collar": (8.2, 15),
                    "Spinner": (0, 24),
                    "Intake-fan-case-half": (84, 104.1),
                    "Compressor-case-half": (84, 104.1),
                    "Combustor-case-half": (84, 104.1),
                    "Turbine-exhaust-case-half": (84, 104.1),
                    "Folded-annular-combustor-half": (27, 85),
                    "Fuel-slinger-demonstrator": (9.2, 18),
                    "Display-cradle": (88.8, 154),
                }[name]

            for i, part in enumerate(parts):
                p = part["definition"]
                checkpoint(p.stem)
                shape = bed_shape(part)
                unique = doc.addObject("Part::Feature", p.id)
                unique.Label, unique.Shape = p.stem, shape
                unique.addProperty("App::PropertyInteger", "PrintQuantity", "Kit")
                unique.PrintQuantity = p.quantity
                # STEP round-trip accuracy failed in native-04 (retained).
                # Deliver native CAD and independently checked print meshes.
                # No STEP file is part of this acceptance or supplier package.
                exports = {}
                for fmt in ("3mf", "stl"):
                    target = folder / (p.stem + "." + fmt)
                    exports[fmt] = print_mesh(shape, target, fmt, p.stem)
                for n, pose in enumerate(part["placements"]):
                    obj = assembly.addObject("Part::Feature", f"{p.id}_{n + 1:02d}")
                    obj.Label = f"{p.name} {n + 1:02d}"
                    obj.Shape = part["shape"].copy(True, False)
                    obj.Placement = pose.multiply(part["shape"].Placement)
                    for key, text in (("PrintPart", p.stem), ("ModelRole", p.group)):
                        obj.addProperty("App::PropertyString", key, "Kit")
                        setattr(obj, key, text)
                    solids.append(obj)
                    radial[obj.Name] = radial_envelope(part)
                    for row_name in row_map:
                        if p.name in (
                            row_name + "-blade",
                            row_name + "-disc",
                            row_name + "-retainer",
                        ):
                            rotor_members[obj.Name] = (
                                row_name,
                                p.name.endswith("-blade"),
                            )
                records.append(
                    {
                        **asdict(p),
                        "bed_bounds": bounds(shape),
                        "volume_mm3": shape.Volume,
                        "exports": exports,
                    }
                )
            checkpoint("assembly pair checks")
            collisions = []
            analytic_exclusions = 0
            exact_checks = 0
            repeated_exclusions = 0
            for i, a in enumerate(solids):
                for b in solids[i + 1 :]:
                    if a.Shape.BoundBox.intersect(b.Shape.BoundBox):
                        am, bm = rotor_members.get(a.Name), rotor_members.get(b.Name)
                        if am and bm and am[0] == bm[0] and (am[1] or bm[1]):
                            repeated_exclusions += 1
                            continue
                        ar, br = radial[a.Name], radial[b.Name]
                        if min(ar[1], br[1]) < max(ar[0], br[0]) - 1e-7:
                            analytic_exclusions += 1
                            continue
                        exact_checks += 1
                        volume = a.Shape.common(b.Shape).Volume
                        if volume > 1e-5:
                            collisions.append(
                                {"a": a.Label, "b": b.Label, "volume_mm3": volume}
                            )
                checkpoint(f"pair checks {i + 1}/{len(solids)}")
            report["collisions"] = collisions
            report["collision_method"] = {
                "method": "AABB then construction-derived radial bounds "
                "then exact CSG common",
                "radial_exclusions": analytic_exclusions,
                "exact_checks": exact_checks,
                "repeated_interface_exclusions": repeated_exclusions,
                "intersection_tolerance_mm3": 1e-5,
            }
            if collisions:
                raise ValueError("Candidate assembly has solid intersections")
            from aeroworkbench.adapters.freecad.engine_print_kit import (
                PrintableEngineProxy,
            )

            root = assembly.addObject("PartDesign::FeaturePython", "PrintableEngine")
            root.Label = "Private jet - separate-part educational trainer"
            root.addProperty("App::PropertyLinkList", "PhysicalParts", "Print kit")
            root.addProperty("App::PropertyLinkList", "OwnedFeatures", "Print kit")
            root.PhysicalParts = solids
            root.OwnedFeatures = solids
            root.Proxy = PrintableEngineProxy()
            marker = assembly.addObject("App::FeaturePython", "AeroPrivateJetKit")
            marker.addProperty("App::PropertyString", "DefinitionJSON", "Print kit")
            marker.DefinitionJSON = json.dumps(plan())
            for obj in solids:
                box = obj.Shape.optimalBoundingBox(False, False)
                obj.addProperty("App::PropertyFloat", "RadialMaximum", "Print kit")
                obj.RadialMaximum = math.hypot(
                    max(abs(box.YMin), abs(box.YMax)),
                    max(abs(box.ZMin), abs(box.ZMax)),
                )
            doc.recompute()
            assembly.recompute()
            paths = (
                folder / "private-jet-unique-parts.FCStd",
                folder / "private-jet-assembly.FCStd",
            )
            for document, path in zip((doc, assembly), paths):
                document.saveAs(str(path))
                name = document.Name
                App.closeDocument(name)
                documents.remove(name)
                reopened = App.openDocument(str(path))
                documents.append(reopened.Name)
                for obj in reopened.Objects:
                    if hasattr(obj, "PrintPart") or hasattr(obj, "PrintQuantity"):
                        valid_solid(obj.Shape)
                name = reopened.Name
                App.closeDocument(name)
                documents.remove(name)
            checkpoint("completed")
            report.update(
                status="PASS",
                parts=records,
                native_reopen_verified=True,
                unique_designs=len(parts),
                assembly_pieces=len(solids),
                reopen_kind="same isolated console process, not fresh-process evidence",
                samples=samples,
            )
    except Exception:
        report["error"] = traceback.format_exc()
    finally:
        if documents:
            import FreeCAD as App

            for name in documents:
                App.closeDocument(name)
        report["elapsed_s"] = time.monotonic() - start
        report["source_hashes"] = {
            str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (
                Path(__file__),
                ROOT / "src/aeroworkbench/domain/private_jet_kit.py",
                ROOT / "src/aeroworkbench/adapters/freecad/private_jet_kit.py",
            )
        }
        write_json(folder / "result.json", report)
        print(
            json.dumps(
                {k: report[k] for k in ("status", "native_started", "elapsed_s")}
            )
        )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--prepare", action="store_true")
    group.add_argument("--native", metavar="NEW_RUN_FOLDER")
    args = parser.parse_args()
    if args.prepare:
        value = prepare()
        print(
            json.dumps(
                {
                    k: value[k]
                    for k in (
                        "status",
                        "unique_print_designs",
                        "assembled_printed_pieces",
                        "test_pieces",
                    )
                }
            )
        )
    else:
        result = native(args.native)
        raise SystemExit(0 if result["status"] == "PASS" else 1)
