"""Owned headless OpenVSP3.56/VSPAERO7.2.2 API worker, without FreeCAD or Qt."""

import argparse
import ctypes
import hashlib
import json
import math
import os
import platform
import resource
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

from aeroworkbench.adapters.job_store import read_json, write_json
from aeroworkbench.adapters.openvsp import (
    FILES,
    VspDistribution,
    compare_geometry,
    parse_sticks,
)
from aeroworkbench.adapters.xfoil import coordinate_text
from aeroworkbench.domain.aerodynamics import VspaeroSettings, wing_references
from aeroworkbench.domain.airfoil import naca4
from aeroworkbench.domain.airfoil_analysis import AirfoilConditions
from aeroworkbench.domain.jobs import JobSpec, canonical, geometry_digest
from aeroworkbench.domain.model import Project
from aeroworkbench.domain.validation import fields, number


def emit(fraction, message):
    print(
        json.dumps({"type": "progress", "fraction": fraction, "message": message}),
        flush=True,
    )


@contextmanager
def native_output(path):
    # C++ writes directly to file descriptors, outside contextlib.redirect_stdout.
    libc = ctypes.CDLL(None)
    sys.stdout.flush()
    sys.stderr.flush()
    libc.fflush(None)
    saved = [os.dup(fd) for fd in (1, 2)]
    with Path(path).open("ab") as log:
        try:
            for fd in (1, 2):
                os.dup2(log.fileno(), fd)
            yield
        finally:
            sys.stdout.flush()
            sys.stderr.flush()
            libc.fflush(None)
            for fd, original in zip((1, 2), saved):
                os.dup2(original, fd)
                os.close(original)


def load_api(folder):
    # The shipped SWIG module explicitly supports its standalone import branch.
    # It loads the non-graphics _vsp extension without optional helper packages.
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    import numpy

    sys.path.insert(0, str(Path(folder) / "python/openvsp/openvsp"))
    import vsp

    if {"FreeCAD", "FreeCADGui", "PySide", "PySide6", "_vsp_g"}.intersection(
        sys.modules
    ):
        raise ValueError("Native worker unexpectedly loaded host/GUI modules")

    vsp.VSPCheckSetup()
    vsp.VSPRenew()
    if vsp.GetVSPVersion() != "OpenVSP 3.56.0" or platform.machine() != "arm64":
        raise ValueError("OpenVSP version/architecture mismatch")
    if not vsp.SetVSPAEROPath(str(folder)):
        raise ValueError("Required VSPAERO executables are unavailable")
    return vsp, numpy.__version__


def api_errors(vsp):
    manager = vsp.ErrorMgrSingleton.getInstance()
    errors = []
    while manager.GetNumTotalErrors():
        errors.append(manager.PopLastError().GetErrorString())
    if errors:
        raise ValueError("OpenVSP API: " + "; ".join(errors)[:800])


def probe(folder, output):
    if platform.python_version_tuple()[:2] != ("3", "13"):
        raise ValueError("Python3.13 ABI required")
    output = Path(output)
    with native_output(output.with_suffix(".native.log")):
        vsp, numpy_version = load_api(folder)
        version = subprocess.run(
            [str(Path(folder) / "vspaero"), "-version"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        # The pinned source intentionally exits1 for its version-only query.
        if version.returncode != 1 or version.stdout.strip() != "VSPAERO 7.2.2":
            raise ValueError("Unexpected native solver version")
        hashes = {
            field: hashlib.sha256((Path(folder) / relative).read_bytes()).hexdigest()
            for field, relative in FILES.items()
        }
        distribution = VspDistribution(
            str(Path(folder).resolve()),
            **hashes,
            python_version=platform.python_version(),
            numpy_version=numpy_version,
        )
        names = list(vsp.ListAnalysis())
        inputs = {}
        for name in ("VSPAEROComputeGeometry", "VSPAEROSweep", "DegenGeom"):
            if name not in names:
                raise ValueError("Required analysis is unavailable: " + name)
            vsp.SetAnalysisInputDefaults(name)
            inputs[name] = {}
            for field in vsp.GetAnalysisInputNames(name):
                kind = vsp.GetAnalysisInputType(name, field)
                if kind == vsp.INT_DATA:
                    values = list(vsp.GetIntAnalysisInput(name, field))
                elif kind == vsp.DOUBLE_DATA:
                    values = list(vsp.GetDoubleAnalysisInput(name, field))
                elif kind == vsp.STRING_DATA:
                    values = list(vsp.GetStringAnalysisInput(name, field))
                else:
                    values = []
                inputs[name][field] = {
                    "type": kind,
                    "default": values,
                    "documentation": vsp.GetAnalysisInputDoc(name, field),
                }
        api_errors(vsp)
    write_json(
        output,
        {
            "status": "PASS",
            "distribution": asdict(distribution),
            "analysis_names": names,
            "inputs": inputs,
            "configuration": "shipped standalone SWIG vsp.py; "
            "non-graphics; no facade; one thread",
            "solver_version_query_exit_code": version.returncode,
        },
    )


def build_wing(vsp, component, settings, work):
    p = component.parameters
    wing = vsp.AddGeom("WING")
    vsp.SetGeomName(wing, "AeroWorkbench_wing")
    vsp.InsertXSec(wing, 1, vsp.XS_FILE_AIRFOIL)
    vsp.SetParmVal(wing, "Sym_Planar_Flag", "Sym", vsp.SYM_XZ)
    vsp.SetParmVal(wing, "RotateAirfoilMatchDideralFlag", "WingGeom", 0)
    vsp.SetParmVal(wing, "TwistAllInXZPlaneFlag", "WingGeom", 1)
    vsp.SetParmVal(wing, "Tess_W", "Shape", settings.tess_w)
    for index in (1, 2):
        group = f"XSec_{index}"
        start = (index - 1) / 2
        end = index / 2
        vsp.SetDriverGroup(
            wing,
            index,
            vsp.SPAN_WSECT_DRIVER,
            vsp.ROOTC_WSECT_DRIVER,
            vsp.TIPC_WSECT_DRIVER,
        )
        values = {
            "Span": p.total_span_mm / 4000 / math.cos(math.radians(p.dihedral_deg)),
            "Root_Chord": (p.root_chord_mm + start * (p.tip_chord_mm - p.root_chord_mm))
            / 1000,
            "Tip_Chord": (p.root_chord_mm + end * (p.tip_chord_mm - p.root_chord_mm))
            / 1000,
            "Sweep": math.degrees(
                math.atan(
                    math.tan(math.radians(p.sweep_deg))
                    * math.cos(math.radians(p.dihedral_deg))
                )
            ),
            "Sweep_Location": 0,
            "Twist": end * p.twist_deg,
            "Twist_Location": 0.25,
            "TwistInXZPlaneFlag": 1,
            "RotateMatchDideralFlag": 0,
            "Dihedral": p.dihedral_deg,
            "SectTess_U": settings.span_nodes_per_section,
        }
        for name, value in values.items():
            vsp.SetParmVal(wing, name, group, value)
    surface = vsp.GetXSecSurf(wing, 0)
    if vsp.GetNumXSec(surface) != 3:
        raise ValueError("Root/mid/tip sections not created")
    for index in range(3):
        vsp.ChangeXSecShape(surface, index, vsp.XS_FILE_AIRFOIL)
        vsp.ReadFileAirfoil(
            vsp.GetXSec(surface, index), str(work.parent / "inputs/airfoil.dat")
        )
    vsp.Update()
    api_errors(vsp)
    vsp.SetVSP3FileName(str(work / "model.vsp3"))
    vsp.WriteVSPFile(str(work / "model.vsp3"), vsp.SET_ALL)
    vsp.SetComputationFileName(vsp.DEGEN_GEOM_CSV_TYPE, str(work / "geometry.csv"))
    vsp.SetAnalysisInputDefaults("DegenGeom")
    vsp.SetIntAnalysisInput("DegenGeom", "Set", [vsp.SET_ALL])
    vsp.SetIntAnalysisInput("DegenGeom", "WriteMFileFlag", [0])
    if not vsp.ExecAnalysis("DegenGeom"):
        raise ValueError("No exported aerodynamic geometry")
    api_errors(vsp)


def solve(vsp, conditions, settings, references, work):
    vsp.SetAnalysisInputDefaults("VSPAEROComputeGeometry")
    for name, value in {
        "GeomSet": vsp.SET_NONE,
        "ThinGeomSet": vsp.SET_ALL,
        "Symmetry": 0,
        "NRef": 0,
    }.items():
        vsp.SetIntAnalysisInput("VSPAEROComputeGeometry", name, [value])
    if not vsp.ExecAnalysis("VSPAEROComputeGeometry"):
        raise ValueError("VSPAERO mesh generation failed")
    name = "VSPAEROSweep"
    vsp.SetAnalysisInputDefaults(name)
    integers = {
        "GeomSet": vsp.SET_NONE,
        "ThinGeomSet": vsp.SET_ALL,
        "Symmetry": 0,
        "NCPU": 1,
        "AlphaNpts": len(settings.angles_deg),
        "MachNpts": 1,
        "BetaNpts": 1,
        "ReCrefNpts": 1,
        "RefFlag": vsp.MANUAL_REF,
        "StallModel": 0,
        "FixedWakeFlag": 0,
        "WakeNumIter": settings.wake_iterations,
        "NumWakeNodes": settings.wake_nodes,
    }
    xyz = references["moment_reference_m"]
    doubles = {
        "AlphaStart": settings.angles_deg[0],
        "AlphaEnd": settings.angles_deg[-1],
        "MachStart": conditions.mach,
        "MachEnd": conditions.mach,
        "BetaStart": 0,
        "BetaEnd": 0,
        "ReCref": conditions.reynolds,
        "ReCrefEnd": conditions.reynolds,
        "Rho": conditions.atmosphere.density_kg_m3,
        "Vinf": conditions.speed_m_s,
        "Sref": references["area_m2"],
        "bref": references["span_m"],
        "cref": references["mac_m"],
        "Xcg": xyz[0],
        "Ycg": xyz[1],
        "Zcg": xyz[2],
        "Clo2D": 0,
    }
    for field, value in integers.items():
        vsp.SetIntAnalysisInput(name, field, [value])
    for field, value in doubles.items():
        vsp.SetDoubleAnalysisInput(name, field, [value])
    vsp.SetStringAnalysisInput(name, "RedirectFile", [str(work / "solver.log")])
    api_errors(vsp)
    started = time.monotonic()
    result_id = vsp.ExecAnalysis(name)
    api_errors(vsp)
    if not result_id:
        raise ValueError("VSPAERO returned no analysis result")
    result = {}
    for name in ("VSPAERO_History", "VSPAERO_Load", "VSPAERO_Polar"):
        entries = []
        for index in range(vsp.GetNumResults(name)):
            rid = vsp.FindResultsID(name, index)
            entry = {}
            unavailable = {}
            for field in vsp.GetAllDataNames(rid):
                kind = vsp.GetResultsType(rid, field)
                if kind == vsp.DOUBLE_DATA:
                    values = list(vsp.GetDoubleResults(rid, field))
                    indices = [
                        i for i, value in enumerate(values) if not math.isfinite(value)
                    ]
                    if indices:
                        unavailable[field] = indices
                    entry[field] = [
                        value if math.isfinite(value) else None for value in values
                    ]
                elif kind == vsp.INT_DATA:
                    entry[field] = list(vsp.GetIntResults(rid, field))
            # Auxiliary metrics such as efficiency at zero lift can be undefined.
            # Preserve that fact; mandatory coefficients/loads are checked below.
            if unavailable:
                entry["unavailable_nonfinite_field_indices"] = unavailable
            entries.append(entry)
        result[name] = entries
    return result, {
        "result_id": result_id,
        "analysis_duration_s": time.monotonic() - started,
        "worker_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "native_children_peak_rss_bytes": resource.getrusage(
            resource.RUSAGE_CHILDREN
        ).ru_maxrss,
        "native_exit_code": None,
        "native_exit_basis": "not exposed by this API; expected outputs verified",
        "analysis_inputs": {"int": integers, "double": doubles},
    }


def verify_inputs(spec, job):
    config = json.loads(spec.settings_json)
    fields(
        config,
        (
            "distribution",
            "component_id",
            "conditions",
            "settings",
            "references",
            "method",
        ),
        "VSPAERO config",
    )
    distribution = VspDistribution(**config["distribution"])
    distribution.adapter.validate_spec(spec)
    distribution.verify_files()
    project = Project.from_dict(read_json(job / "inputs/project.json"))
    if (
        project.id != spec.geometry.project_id
        or project.geometry.id != spec.geometry.revision_id
        or geometry_digest(project.geometry) != spec.geometry.sha256
        or canonical(project.geometry.to_dict()).encode()
        != (job / "inputs/geometry.json").read_bytes()
    ):
        raise ValueError("Canonical source geometry mismatch")
    if (
        spec.geometry.representation,
        spec.geometry.length_unit,
        spec.geometry.frame,
        spec.geometry.angle_unit,
        spec.mesh,
    ) != ("canonical_project_geometry", "mm", "aircraft_frd", "deg", None):
        raise ValueError("Unsupported canonical source/mesh conventions")
    component = next(
        (c for c in project.geometry.components if c.id == config["component_id"]), None
    )
    references = wing_references(component)
    if references != config["references"] or spec.frame != "openvsp_aft_right_up":
        raise ValueError("Reference/frame mismatch")
    if config["method"] != (
        "unified_thin_lifting_surface;thick_set=none;thin_set=all;full_geometry"
    ):
        raise ValueError("Unsupported aerodynamic method")
    conditions = AirfoilConditions.from_dict(config["conditions"])
    if (
        conditions.atmosphere is None
        or conditions.speed_m_s is None
        or abs(conditions.chord_m - references["mac_m"]) > 1e-12
    ):
        raise ValueError("MAC and sourced dimensional conditions required")
    if spec.material_sources != (conditions.atmosphere.source,):
        raise ValueError("Fluid provenance mismatch")
    expected = {
        "Mach": (conditions.mach, "1"),
        "Re_MAC": (conditions.reynolds, "1"),
        "speed": (conditions.speed_m_s, "m/s"),
    }
    if {q.name: (q.value, q.unit) for q in spec.operating_conditions} != expected:
        raise ValueError("Operating provenance mismatch")
    if {q.name: (q.value, q.unit) for q in spec.reference_quantities} != {
        "Sref": (references["area_m2"], "m^2"),
        "bref": (references["span_m"], "m"),
        "cref": (references["mac_m"], "m"),
    }:
        raise ValueError("Reference provenance mismatch")
    if (job / "inputs/airfoil.dat").read_bytes() != coordinate_text(
        naca4(component.parameters.airfoil)
    ).encode():
        raise ValueError("Airfoil differs from canonical wing")
    native = read_json(job / "inputs/native-geometry.json")
    if (
        native["geometry_sha256"] != spec.geometry.sha256
        or native["component"] != component.to_dict()
    ):
        raise ValueError("Native geometry provenance mismatch")
    return (
        distribution,
        component,
        conditions,
        VspaeroSettings.from_dict(config["settings"]),
        references,
        native,
    )


def package_points(raw, settings):
    polars = raw["VSPAERO_Polar"]
    if len(polars) != 1:
        raise ValueError("Expected one single-Mach polar")
    polar = polars[0]
    points = []
    checks = []
    required = ("CLi", "CLtot", "CDi", "CDiw", "CDo", "CDtot", "CMytot")
    if len(polar.get("Alpha", [])) != len(settings.angles_deg) or any(
        len(polar.get(k, [])) != len(settings.angles_deg) for k in required
    ):
        raise ValueError("Solver polar is missing requested flight conditions")
    for index, alpha in enumerate(settings.angles_deg):
        if abs(polar["Alpha"][index] - alpha) > 1e-7:
            raise ValueError("Unexpected solver angle sequence")
        history = next(
            (h for h in raw["VSPAERO_History"] if abs(h["FC_AoA_"][0] - alpha) < 1e-7),
            None,
        )
        load = next(
            (h for h in raw["VSPAERO_Load"] if abs(h["FC_AoA_"][0] - alpha) < 1e-7),
            None,
        )
        if history is None or load is None:
            raise ValueError("Missing per-condition native history/load data")
        for field in required:
            number(polar[field][index], "mandatory finite " + field)
        fields = (
            "Yavg",
            "Xavg",
            "Zavg",
            "Chord",
            "cl",
            "cdi",
            "cdo",
            "dSpan",
            "dArea",
            "VortexSheet",
        )
        size = len(load["Yavg"])
        if not 2 <= size <= 1000 or any(len(load[k]) != size for k in fields):
            raise ValueError("Spanwise arrays differ")
        for field in fields:
            for value in load[field]:
                number(value, "mandatory finite spanwise " + field)
        for value in history["CLtot"]:
            number(value, "mandatory finite wake CL")
        delta = (
            abs(history["CLtot"][-1] - history["CLtot"][-2])
            if len(history["CLtot"]) > 1
            else None
        )
        stability = (
            "not_run" if delta is None else "passed" if delta <= 0.001 else "failed"
        )
        checks.append(
            {
                "name": f"Finite coefficients/spanwise arrays at alpha={alpha:g}",
                "status": "passed",
            }
        )
        checks.append(
            {
                "name": "Finite outputs and last-step CL change<=0.001 "
                f"at alpha={alpha:g}",
                "status": stability,
            }
        )
        points.append(
            {
                "alpha_deg": alpha,
                **{k: polar[k][index] for k in required},
                "spanwise": {k: load[k] for k in fields},
                "history": history,
                "last_step_cl_change": delta,
                "numerical_status": stability,
                "stability_qualification": "one history sample; comparison unavailable"
                if delta is None
                else "last two recorded CL values only",
            }
        )
    return points, checks


def run_job(job):
    job = Path(job).resolve()
    spec = JobSpec.from_dict(read_json(job / "spec.json"))
    work = job / "work"
    distribution, component, conditions, settings, references, native = verify_inputs(
        spec, job
    )
    emit(0, "OpenVSP: checking actual CAD and aerodynamic geometry before solver")
    os.chdir(work)
    with native_output(work / "api.log"):
        vsp, numpy_version = load_api(distribution.root)
        if (
            platform.python_version() != distribution.python_version
            or numpy_version != distribution.numpy_version
        ):
            raise ValueError("Worker Python/NumPy changed; re-probe isolated runtime")
        build_wing(vsp, component, settings, work)
        geometry = compare_geometry(
            parse_sticks((work / "geometry.csv").read_text()), native, references
        )
    emit(0.35, "OpenVSP: native CAD/station/area agreement passed; running one CPU")
    with native_output(work / "api.log"):
        raw, execution = solve(vsp, conditions, settings, references, work)
    points, checks = package_points(raw, settings)
    mesh = work / "model.vspgeom"
    data = {
        "schema_version": 1,
        "data_class": "analysis",
        "label": "Single-wing thin-surface VSPAERO; no aircraft/stall validation",
        "source_geometry": spec.to_dict()["geometry"],
        "component_id": component.id,
        "component": component.to_dict(),
        "fingerprint": spec.fingerprint,
        "distribution": asdict(distribution),
        "geometry_check": geometry,
        "references": references,
        "conditions": conditions.to_dict(),
        "settings": settings.to_dict(),
        "points": points,
        "execution": execution,
        "derived_mesh": {
            "file": mesh.name,
            "sha256": hashlib.sha256(mesh.read_bytes()).hexdigest(),
            "bytes": mesh.stat().st_size,
        },
        "drag_definition": {
            "CDi": "reported near-field induced component",
            "CDiw": "reported wake-plane induced component",
            "CDo": "solver empirical local turbulent-friction/lift-dependent "
            "correction; not XFOIL profile data",
            "CDtot": "solver-reported total; "
            "no other aircraft/parasite components added",
        },
        "numerical_qualification": "last-step CL stability check is not "
        "complete mesh/wake convergence proof",
        "physical_validation": "not_validated",
        "scope": "one canonical-origin wing; "
        "mechanics excluded; full span; no stall model",
    }
    write_json(work / "vspaero-results.json", data)
    write_json(work / "api-results.json", raw)
    files = sorted(
        path
        for path in work.iterdir()
        if path.is_file() and not path.name.startswith(".")
    )
    artifacts = [
        {
            "name": path.name,
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for path in files
    ]
    values = [
        {
            "name": f"{field}_alpha_{point['alpha_deg']:g}_deg",
            "value": point[field],
            "unit": "1",
            "data_class": "analysis",
        }
        for point in points
        for field in ("CLi", "CLtot", "CDi", "CDiw", "CDo", "CDtot", "CMytot")
    ]
    write_json(
        work / "worker-result.json",
        {
            "schema_version": 1,
            "job_id": spec.id,
            "fingerprint": spec.fingerprint,
            "data_class": "analysis",
            "adapter_id": spec.adapter_id,
            "adapter_version": spec.adapter_version,
            "solver_name": spec.solver_name,
            "solver_version": spec.solver_version,
            "numerical_checks": {
                "status": "failed"
                if any(c["status"] == "failed" for c in checks)
                else "not_run"
                if any(c["status"] == "not_run" for c in checks)
                else "passed",
                "checks": checks,
            },
            "physical_validation": {"status": "not_validated", "evidence": []},
            "values": values,
            "artifacts": artifacts,
            "label": data["label"],
        },
    )
    emit(
        1,
        "VSPAERO: actual coefficients/spanwise outputs stored; "
        "physical validation unestablished",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--probe", type=Path)
    group.add_argument("--job", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        if args.probe:
            if args.output is None:
                raise ValueError("Probe output path required")
            probe(args.probe, args.output)
        else:
            run_job(args.job)
    except Exception as exc:
        print(
            json.dumps(
                {"type": "log", "message": f"{type(exc).__name__}: {str(exc)[:800]}"}
            ),
            flush=True,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
