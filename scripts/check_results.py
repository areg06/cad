"""Actual two-wing sweep and independent raw polar/report acceptance for26."""
# ruff: noqa: E402 -- bootstrap before package imports

import argparse
import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.adapters.analysis_report import export_comparison
from aeroworkbench.adapters.analysis_results import (
    comparison,
    load_study,
    source_status,
)
from aeroworkbench.adapters.openvsp import VspDistribution, capture_case
from aeroworkbench.domain.aerodynamics import VspaeroSettings
from aeroworkbench.domain.airfoil_analysis import AirfoilConditions
from aeroworkbench.domain.model import Project
from aeroworkbench.workers.manager import JobManager


def raw_vspaero(path):
    """Independently read native text table, without the adapter/API result parser."""
    lines = path.read_text().splitlines()
    header = next(
        i for i, line in enumerate(lines) if "AoA" in line and "CLtot" in line
    )
    names = lines[header].split()
    return [
        dict(zip(names, map(float, line.split())))
        for line in lines[header + 1 :]
        if line.strip()
    ]


def raw_xfoil(path):
    lines = path.read_text().splitlines()
    start = next(i for i, line in enumerate(lines) if "------" in line)
    return {
        float(v[0]): tuple(map(float, v[1:5]))
        for line in lines[start + 1 :]
        if len(v := line.split()) >= 5
    }


def verify_bundle(path, studies):
    data = json.loads((path / "comparison.json").read_text())
    rows = list(csv.DictReader((path / "values.csv").open()))
    checked = 0
    for i, study in enumerate(studies):
        for point in raw_vspaero(study.directory / "artifacts/model.polar"):
            for key in ("CLi", "CLtot", "CDi", "CDiw", "CDo", "CDtot", "CMytot"):
                value = next(
                    r
                    for r in rows
                    if r["study"] == "AB"[i]
                    and float(r["alpha_deg"]) == point["AoA"]
                    and r["coefficient"] == key
                )
                assert float(value["raw_value"]) == point[key]
                assert float(value["display_value"]) == point[key]
                checked += 1
    for item in json.loads((path / "contents.json").read_text()):
        raw = (path / item["path"]).read_bytes()
        assert (len(raw), hashlib.sha256(raw).hexdigest()) == (
            item["bytes"],
            item["sha256"],
        )
    assert data["physical_validation"] == "not_validated"
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker-python", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--examples", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    work, examples = args.work_dir.absolute(), args.examples.absolute()
    work.mkdir(parents=True, exist_ok=False)
    examples.mkdir(parents=True, exist_ok=False)
    prior = load_study(ROOT / "examples/vspaero/project")
    assert prior.data and not prior.error
    distribution = VspDistribution(**prior.data["distribution"])
    distribution.verify_files()
    manager = JobManager(
        work / "jobs",
        worker_python=args.worker_python,
        adapters=(distribution.adapter,),
    )
    studies = []
    try:
        for name, original in (("baseline", "project"), ("twisted", "asymmetric")):
            source = ROOT / "examples/vspaero" / original
            old = load_study(source)
            project = Project.from_dict(
                json.loads((source / "inputs/project.json").read_text())
            )
            spec, inputs = capture_case(
                work / (name + "-input"),
                distribution,
                project,
                project.geometry.components[0].id,
                AirfoilConditions.from_dict(old.data["conditions"]),
                VspaeroSettings((0, 2, 4)),
                json.loads((source / "inputs/native-geometry.json").read_text()),
            )
            manager.submit(spec, inputs)
            record = manager.wait(spec.id, 40)
            assert record["state"] == "completed", record
            shutil.copytree(manager.store.root / spec.id, examples / name)
            study = load_study(examples / name)
            assert study.data and not study.error, study.error
            assert [p["alpha_deg"] for p in study.data["points"]] == [0, 2, 4]
            studies.append(study)
    finally:
        manager.close()
    statuses = [source_status(s) for s in studies]
    exported = export_comparison(args.report, studies, statuses)
    checks = verify_bundle(exported, studies)
    xfoil = load_study(ROOT / "examples/airfoil-analysis/underiterated-4412")
    polar = raw_xfoil(xfoil.directory / "artifacts/polar.txt")
    view = comparison([xfoil])[0]
    for row in view["rows"]:
        if row["status"] == "nonconverged":
            assert row["alpha_deg"] not in polar and all(
                v is None for v in row["values"].values()
            )
        else:
            assert (
                tuple(row["values"][k] for k in ("cl", "cd", "cd_pressure", "cm_c4"))
                == polar[row["alpha_deg"]]
            )
    evidence = {
        "status": "PASS",
        "kind": (
            "actual native solver reruns and independent raw text/report "
            "comparison; no physical validation"
        ),
        "jobs": [
            {
                "name": s.directory.name,
                "job_id": s.spec.id,
                "source": s.spec.geometry.sha256,
                "points": [
                    {
                        k: p[k]
                        for k in (
                            "alpha_deg",
                            "CLtot",
                            "CDi",
                            "CDo",
                            "CMytot",
                            "numerical_status",
                        )
                    }
                    for p in s.data["points"]
                ],
            }
            for s in studies
        ],
        "wing_raw_coefficients_checked": checks,
        "xfoil_failed_points": sum(p["status"] == "nonconverged" for p in view["rows"]),
        "xfoil_converged_points_independently_checked": len(polar),
        "report": str(exported),
        "current_geometry_basis": (
            "unverified snapshot; no live CAD used in this script"
        ),
    }
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(json.dumps(evidence, indent=2) + "\n")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
