"""Plot preserved actual meshing attempts using only the portable SU2 reader."""
# ruff: noqa: E402 -- explicit standalone repository source bootstrap

import argparse
import hashlib
import json
import math
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aeroworkbench.adapters.fluid_mesh import parse_fluid_mesh


def read_json(path):
    return json.loads(path.read_text())


def checksum(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        while block := stream.read(1024 * 1024):
            digest.update(block)
        return digest.hexdigest()


def exported_case(root, name):
    case = root / name
    run = read_json(case / "run.json")
    job = case / "jobs" / run["job_id"]
    spec = read_json(job / "spec.json")
    plan = spec["settings"]["plan"]
    if plan["length_unit"] != "m" or plan["frame"] != "cfd_aft_right_up":
        raise ValueError("Explicit CFD metre/frame identity required for plots")
    path = job / "work/fluid.su2"
    mesh = parse_fluid_mesh(path.read_bytes())
    analysis = read_json(job / "work/mesh-results.json")
    if (
        mesh.sha256 != analysis["independent_mesh"]["mesh_sha256"]
        or len(mesh.cells) != analysis["independent_mesh"]["cells"]
        or not math.isclose(
            min(c.quality for c in mesh.cells),
            analysis["independent_mesh"]["quality"]["min_tet_mean_ratio"],
            rel_tol=1e-13,
        )
    ):
        raise ValueError("Reparsed plot mesh differs from preserved actual report")
    return {
        "name": name,
        "job": job,
        "run": run,
        "spec": spec,
        "plan": plan,
        "mesh": mesh,
        "analysis": analysis,
        "mesh_path": path,
    }


def boundary_view(case, output):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection

    mesh = case["mesh"]
    wall = [[mesh.points[n] for n in f.nodes] for f in mesh.markers["wall"]]
    far_edges = [
        (mesh.points[a], mesh.points[b])
        for face in mesh.markers["farfield"]
        for a, b in zip(face.nodes, (*face.nodes[1:], face.nodes[0]))
    ]
    figure = plt.figure(figsize=(14, 6.6), layout="constrained")
    figure.suptitle(
        "Actual candidate boundary mesh | full wing, Euler/slip",
        fontsize=16,
        fontweight="bold",
    )
    domain = figure.add_subplot(121, projection="3d")
    domain.add_collection3d(
        Line3DCollection(far_edges, colors="#7b8790", linewidths=0.4, alpha=0.4)
    )
    domain.add_collection3d(
        Poly3DCollection(wall, facecolors="#217ca3", linewidths=0, alpha=1)
    )
    box = case["plan"]["farfield_bounds_m"]
    domain.set(xlim=(box[0], box[3]), ylim=(box[1], box[4]), zlim=(box[2], box[5]))
    domain.set_box_aspect(tuple(box[i + 3] - box[i] for i in range(3)))
    domain.set_title("Fluid domain: wall11 / farfield12", pad=14, fontsize=12)
    domain.view_init(elev=20, azim=-55)
    domain.set_xticks([-1, 0, 1, 2])
    domain.set_yticks([-1.5, 0, 1.5])
    domain.set_zticks([-1, 0, 1])
    domain.legend(
        handles=[
            Patch(
                color="#217ca3",
                label=f"wall11: {len(mesh.markers['wall']):,} triangles",
            ),
            Line2D(
                [],
                [],
                color="#7b8790",
                label=f"farfield12: {len(mesh.markers['farfield']):,} triangles",
            ),
        ],
        loc="upper left",
        fontsize=9,
        framealpha=0.95,
    )
    zoom = figure.add_subplot(122, projection="3d")
    zoom.add_collection3d(
        Poly3DCollection(
            wall,
            facecolors="#217ca3",
            edgecolors="#c7e0eb",
            linewidths=0.18,
            alpha=0.96,
        )
    )
    wall_nodes = {n for face in mesh.markers["wall"] for n in face.nodes}
    bounds = [
        (
            min(mesh.points[n][d] for n in wall_nodes),
            max(mesh.points[n][d] for n in wall_nodes),
        )
        for d in range(3)
    ]
    zoom.set(xlim=bounds[0], ylim=bounds[1], zlim=bounds[2])
    zoom.set_box_aspect(tuple(high - low for low, high in bounds))
    zoom.view_init(elev=24, azim=-57)
    zoom.set_xticks([0, 0.1, 0.2])
    zoom.set_yticks([-0.55, 0.55])
    zoom.set_zticks([0])
    zoom.grid(False)
    zoom.set_title(
        "Actual wall triangulation | no vertical exaggeration", pad=14, fontsize=12
    )
    for axis in (domain, zoom):
        axis.set_xlabel("x aft (m)", labelpad=8)
        axis.set_ylabel("y right (m)", labelpad=8)
        axis.set_zlabel("z up (m)", labelpad=7)
        axis.tick_params(labelsize=8)
    figure.supxlabel(
        f"{len(mesh.cells):,} tetrahedra / {len(mesh.points):,} nodes; "
        "exact boundary signature unchanged by Netgen. "
        "No flow solve, no y+ claim, physically unvalidated.",
        fontsize=10,
    )
    path = output / "mesh-boundaries.png"
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return path


def screening_view(coarse, candidate, fine, output):
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.ticker import FuncFormatter

    colors = ("#c46a22", "#166f87")
    labels = tuple(
        name + ": " + case["analysis"]["numerical_checks"]["status"].upper()
        for name, case in (("Original coarse", coarse), ("Netgen candidate", candidate))
    )
    figure, axes = plt.subplots(2, 2, figsize=(14, 9.4))
    figure.suptitle(
        "Actual wing mesh screens | original criteria retained",
        fontsize=16,
        fontweight="bold",
    )
    criterion = coarse["plan"]["min_tet_mean_ratio"]
    if criterion != candidate["plan"]["min_tet_mean_ratio"]:
        raise ValueError("Compared cases changed the fixed quality criterion")
    quality = axes[0, 0]
    bins = np.geomspace(1e-4, 1, 52)
    for case, color, label in zip((coarse, candidate), colors, labels):
        values = np.asarray([cell.quality for cell in case["mesh"].cells])
        quality.hist(
            values,
            bins=bins,
            weights=np.full(len(values), 100 / len(values)),
            histtype="step",
            linewidth=1.7,
            color=color,
            label=label,
        )
    quality.axvspan(bins[0], criterion, color="#b63c3c", alpha=0.07)
    quality.axvline(
        criterion, color="#a33232", linestyle="--", label=f"Fixed minimum {criterion:g}"
    )
    deficient = [
        sum(c.quality < criterion for c in case["mesh"].cells)
        for case in (coarse, candidate)
    ]
    quality.set(
        xscale="log",
        yscale="log",
        xlim=(bins[0], 1),
        ylim=(0.002, 40),
        xlabel="Independent tetrahedral mean-ratio quality",
        ylabel="Cells per logarithmic bin (%)",
        title=f"Original {deficient[0]} deficient cells; candidate {deficient[1]}",
    )
    quality.legend(loc="upper left", fontsize=9)
    distance = axes[0, 1]
    for case, color, label in zip((coarse, candidate), colors, labels):
        heights = np.sort(
            [
                row.first_height
                for row in case["mesh"].wall_spacing
                if row.first_height is not None
            ]
        )
        distance.step(
            heights,
            100 * np.arange(1, len(heights) + 1) / len(heights),
            where="post",
            color=color,
            linewidth=1.7,
            label=label,
        )
    distance.axvline(
        coarse["plan"]["wall_size_m"],
        linestyle="--",
        color="#59636c",
        label=f"Geometric size target {coarse['plan']['wall_size_m']:g} m",
    )
    distance.set(
        xscale="log",
        ylim=(0, 103),
        xlabel="First positive off-wall NODE normal projection (m)",
        ylabel="Wall faces at or below distance (%)",
        title="Geometric node-distance distributions; y+ not applicable",
    )
    distance.legend(loc="lower right", fontsize=9)
    counts = axes[1, 0]
    cells = [
        len(coarse["mesh"].cells),
        fine["native_generated_tetrahedra"],
        len(candidate["mesh"].cells),
    ]
    bars = counts.bar(
        range(3), cells, color=[colors[0], "#e7c1c1", colors[1]], width=0.58
    )
    bars[1].set_hatch("///")
    bars[1].set_edgecolor("#a33232")
    counts.axhline(
        coarse["plan"]["max_cells"],
        color="#a33232",
        linestyle="--",
        label="Frozen 80,000-cell cap",
    )
    for bar, value, state in zip(
        bars, cells, ("QUALITY FAIL", "UNEXPORTED", "SCREENS PASS")
    ):
        counts.text(
            bar.get_x() + bar.get_width() / 2,
            value + 3500,
            f"{value:,}\n{state}",
            ha="center",
            va="bottom",
            fontsize=10,
        )
    counts.set(
        xticks=range(3),
        xticklabels=("Coarse: c/8", "Fine: c/16", "Candidate: c/8"),
        ylim=(0, 140000),
        ylabel="Native tetrahedra generated",
        title="Fine exceeded budget before SU2 export",
    )
    counts.yaxis.set_major_formatter(
        FuncFormatter(lambda value, _: f"{value / 1000:g}k")
    )
    counts.legend(loc="upper left", fontsize=9)
    info = axes[1, 1]
    info.set_axis_off()
    executions = [
        coarse["analysis"]["native_execution"],
        fine["monitor"],
        candidate["analysis"]["native_execution"],
    ]
    rows = []
    for name, execution, nodes in zip(
        ("Coarse", "Fine", "Candidate"),
        executions,
        (
            len(coarse["mesh"].points),
            fine["native_log_final_counts"]["nodes"],
            len(candidate["mesh"].points),
        ),
    ):
        rows.append(
            [
                name,
                f"{execution['elapsed_s']:.3f}",
                f"{execution['process_child_lifetime_max_rss_bytes'] / 1024**2:.1f}",
                f"{nodes:,}",
            ]
        )
    table = info.table(
        cellText=rows,
        colLabels=("Actual case", "Native s", "Peak MiB", "Nodes"),
        cellLoc="center",
        colLoc="center",
        bbox=(0, 0.50, 1, 0.37),
    )
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    info.set_title("Measured resources; sampled guards are not OS caps", fontsize=11)
    info.text(0, 0.43, "Limits: 512MiB / 120s / 30,000 nodes / one thread", fontsize=11)
    info.text(
        0,
        0.31,
        "Both exported meshes: 8,544/8,544 wall faces covered;\n"
        "zero missing or nonpositive off-wall candidates.",
        fontsize=10,
    )
    info.text(
        0,
        0.14,
        "Fine has no exported mesh or independent fine quality.\n"
        "Coarse failure and capped fine remain unchanged.",
        fontsize=10,
        color="#a33232",
    )
    for axis in (quality, distance, counts):
        axis.grid(alpha=0.18)
        axis.set_axisbelow(True)
    figure.text(
        0.5,
        0.025,
        "Euler/slip only. Scalar size targets do not control layered normal spacing. "
        "Geometric screens do not establish flow convergence, viscous BL or physics.",
        ha="center",
        fontsize=9.5,
    )
    figure.tight_layout(rect=(0.015, 0.06, 0.99, 0.94), h_pad=3.0, w_pad=2.5)
    path = output / "mesh-screening.png"
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--examples", type=Path, default=ROOT / "examples/meshing")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    base = args.examples.resolve()
    output = (args.output or base / "plots").resolve()
    output.mkdir(parents=True, exist_ok=True)
    import matplotlib

    matplotlib.use("Agg")
    import numpy as np

    coarse = exported_case(base, "coarse-01")
    candidate = exported_case(base, "netgen-01")
    fine = read_json(base / "fine-01/failure-summary.json")
    if (
        fine["native_su2_export_present"]
        or fine["native_generated_tetrahedra"] <= coarse["plan"]["max_cells"]
    ):
        raise ValueError("Fine plot must retain actual over-budget/unexported state")
    outputs = [
        boundary_view(candidate, output),
        screening_view(coarse, candidate, fine, output),
    ]
    metadata = {
        "schema_version": 1,
        "kind": "Actual native mesh data; portable reparse/plot only, no engines",
        "python": platform.python_version(),
        "architecture": platform.machine(),
        "matplotlib": matplotlib.__version__,
        "numpy": np.__version__,
        "plot_source_sha256": checksum(Path(__file__)),
        "portable_parser_sha256": checksum(
            ROOT / "src/aeroworkbench/adapters/fluid_mesh.py"
        ),
        "inputs": [
            {
                "case": case["name"],
                "job_id": case["spec"]["id"],
                "fingerprint": case["run"]["fingerprint"],
                "mesh_sha256": case["mesh"].sha256,
                "points": len(case["mesh"].points),
                "cells": len(case["mesh"].cells),
            }
            for case in (coarse, candidate)
        ],
        "fine": {
            "native_tetrahedra": fine["native_generated_tetrahedra"],
            "exported": False,
            "independent_quality": "UNRUN",
        },
        "outputs": [
            {"name": p.name, "bytes": p.stat().st_size, "sha256": checksum(p)}
            for p in outputs
        ],
        "physical_validation": "not_validated",
        "CFD_run": False,
    }
    (output / "plot-provenance.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
