"""Independent polygon pressure closure on retained actual SU2 case artifacts."""
# ruff: noqa: E402 -- standalone source bootstrap

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.adapters.su2 import verify_case
from aeroworkbench.adapters.su2_data import parse_history, parse_surface
from aeroworkbench.domain.jobs import JobSpec


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_case(folder):
    spec = JobSpec.from_dict(json.loads((folder / "spec.json").read_text()))
    _, _, mesh = verify_case(spec, folder / "inputs")
    history_path, surface_path = (
        folder / "artifacts/history.csv",
        folder / "artifacts/surface_flow.csv",
    )
    history = parse_history(history_path.read_bytes())
    surface = parse_surface(surface_path.read_bytes(), mesh)
    points = [mesh.points[i] for i in mesh.wall_node_ids]
    signed_area = (
        math.fsum(
            a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])
        )
        / 2
    )
    orientation = 1 if signed_area > 0 else -1
    cp = {r["PointID"]: r["Pressure_Coefficient"] for r in surface}
    refs = {q.name: q.value for q in spec.reference_quantities}
    angle = math.radians(
        next(q.value for q in spec.operating_conditions if q.name == "alpha")
    )
    pieces = []
    for j, node in enumerate(mesh.wall_node_ids):
        x, y = mesh.points[node]
        before, after = points[j - 1], points[(j + 1) % len(points)]
        # Outward polygon normal, opposite pressure force, explicit1m span.
        fx = -cp[node] * (after[1] - before[1]) * 0.5 * orientation / refs["area"]
        fy = cp[node] * (after[0] - before[0]) * 0.5 * orientation / refs["area"]
        moment = (
            (x - refs["moment_origin_x"]) * fy - (y - refs["moment_origin_y"]) * fx
        ) / refs["chord"]
        pieces.append((fx, fy, moment))
    fx, fy, moment = [math.fsum(p[k] for p in pieces) for k in range(3)]
    integrated = {
        "CFx": fx,
        "CFy": fy,
        "CMz": moment,
        "CL": -fx * math.sin(angle) + fy * math.cos(angle),
        "CD": fx * math.cos(angle) + fy * math.sin(angle),
    }
    checks = []
    for name, value in integrated.items():
        native = history[-1][name]
        # COutput's default OUTPUT_PRECISION10 gives ten significant digits.
        # One writer quantum is a formatting bound, not physical uncertainty.
        quantum = 10 ** (math.floor(math.log10(abs(native))) - 9)
        error = abs(value - native)
        checks.append(
            {
                "name": name,
                "integrated": value,
                "native": native,
                "absolute_error": error,
                "native_writer_quantum": quantum,
                "status": "PASS" if error <= quantum else "FAIL",
            }
        )
    tail = history[-101:]
    return {
        "case": folder.name,
        "job_id": spec.id,
        "mesh_sha256": mesh.sha256,
        "history_sha256": checksum(history_path),
        "surface_sha256": checksum(surface_path),
        "signed_wall_area_m2": signed_area,
        "unit_span_m": 1,
        "checks": checks,
        "last101_printed_coefficients": {
            name: {
                "min": min(r[name] for r in tail),
                "max": max(r[name] for r in tail),
                "distinct_values": len({r[name] for r in tail}),
            }
            for name in ("CL", "CD", "CMz")
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path, nargs="+")
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    if len(args.cases) > 2 or args.evidence.exists():
        raise SystemExit("Use at most2 case folders and a new evidence path")
    cases = [check_case(folder) for folder in args.cases]
    passed = all(c["status"] == "PASS" for row in cases for c in row["checks"])
    report = {
        "status": "PASS" if passed else "FAIL",
        "kind": "independent scripted pressure-to-force/moment closure on native data",
        "method": "oriented closed polygon, node-averaged segment normals,1m span",
        "reference_area_m2": 1,
        "reference_chord_m": 1,
        "source_sha256": checksum(Path(__file__)),
        "cases": cases,
        "physical_validation": "not_validated",
        "independent_flow_solver_comparison": False,
    }
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(json.dumps(report, indent=2) + "\n")
    print("SU2_SURFACE_CLOSURE " + report["status"])
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
