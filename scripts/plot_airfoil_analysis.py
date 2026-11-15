"""Plot verified actual isolated2D coefficients, gaps and pressure with Matplotlib."""

import argparse
import hashlib
import json
from pathlib import Path


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reference-guide", action="store_true")
    args = parser.parse_args()
    job = args.job_dir
    record = json.loads((job / "record.json").read_text())
    receipt = json.loads((job / "result.json").read_text())
    assert record["state"] == "completed"
    assert checksum(job / "result.json") == record["result_sha256"]
    assert (
        receipt["data_class"] == "analysis"
        and receipt["provenance"]["solver_name"] == "XFOIL"
    )
    artifact = next(
        a for a in receipt["artifacts"] if a["name"] == "airfoil-results.json"
    )
    source = job / "artifacts/airfoil-results.json"
    assert (
        checksum(source) == artifact["sha256"]
        and source.stat().st_size == artifact["bytes"]
    )
    data = json.loads(source.read_text())
    assert data["fingerprint"] == receipt["fingerprint"] == record["fingerprint"]
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, grid = plt.subplots(2, 2, figsize=(11, 8))
    conditions, sweep, points = data["conditions"], data["sweep"], data["points"]
    if args.reference_guide:
        assert data["profile"]["name"] == "NACA 4412"
        assert conditions["reynolds"] == 500000 and conditions["mach"] == 0
    fig.suptitle(
        "ISOLATED 2D AIRFOIL · XFOIL6.996 (banner7.00)\n"
        f"{data['profile']['name']} · chord {conditions['chord_m']:g}m · "
        f"Re {conditions['reynolds']:g} · Mach {conditions['mach']:g}\n"
        f"Ncrit {sweep['ncrit']:g} · trips x/c "
        f"{sweep['trip_top_xc']:g}/{sweep['trip_bottom_xc']:g} · "
        f"{sweep['panels']} panel nodes · ITER {sweep['iteration_limit']}",
        fontsize=12,
    )
    alpha = [p["alpha_deg"] for p in points]
    for axis, name, label in zip(
        grid.flat[:3], ("cl", "cd", "cm_c4"), ("Cl", "Cd", "Cm at c/4")
    ):
        values = [
            p[name] if p["status"] == "converged" else float("nan") for p in points
        ]
        axis.plot(
            alpha,
            values,
            "o-",
            color="#176695",
            markersize=4,
            label="Actual converged output",
        )
        failed = [p["alpha_deg"] for p in points if p["status"] != "converged"]
        if failed:
            axis.plot(
                failed,
                [0.035] * len(failed),
                "x",
                transform=axis.get_xaxis_transform(),
                color="#bd372a",
                label="Failed angle; no coefficient",
            )
        if args.reference_guide and name in ("cl", "cd"):
            axis.plot(
                [3],
                [0.8 if name == "cl" else 0.0082],
                "s",
                color="#e6a432",
                fillstyle="none",
                markersize=9,
                label="Author's rounded reference",
            )
        axis.set(xlabel="XFOIL ALFA (degrees)", ylabel=label)
        axis.grid(alpha=0.25)
        axis.legend(fontsize=7)
    axis = grid[1, 1]
    converged = [p for p in points if p["status"] == "converged"]
    if converged:
        point = converged[-1]
        pressure = point["pressure"]
        leading = min(range(len(pressure)), key=lambda i: pressure[i]["x_c"])
        for section, name, color in (
            (pressure[: leading + 1], "Upper", "#176695"),
            (pressure[leading:], "Lower", "#e6a432"),
        ):
            axis.plot(
                [p["x_c"] for p in section],
                [p["cp"] for p in section],
                label=name,
                color=color,
            )
        axis.invert_yaxis()
        axis.set_title(f"Actual pressure at alpha {point['alpha_deg']:g}°", fontsize=10)
        axis.legend(fontsize=8)
    else:
        axis.text(
            0.5,
            0.5,
            "No converged pressure data",
            ha="center",
            transform=axis.transAxes,
        )
    axis.set(xlabel="Normalized input x (aft)", ylabel="Cp")
    axis.grid(alpha=0.25)
    geometry = data["source_geometry"]
    footer = (
        f"Source revision: {geometry['revision_id']}\n"
        f"Geometry SHA256: {geometry['sha256']}\n"
        f"{len(converged)}/{len(points)} converged · gaps retained · "
        "spline repaneling · fixed Re/Mach · "
        "steady single-element boundary-layer/potential-flow model\n"
        "Chosen case conditions; no measured atmosphere inferred. "
        "Near stall/separation accuracy unestablished.\n"
        "Snapshot only · not full-wing/aircraft performance · "
        "physical validation NOT ESTABLISHED"
    )
    fig.text(0.06, 0.025, footer, fontsize=7.5, va="bottom", linespacing=1.45)
    fig.tight_layout(rect=(0.03, 0.17, 0.98, 0.88), h_pad=2)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=140)
    fig.savefig(args.output.with_suffix(".svg"))
    plt.close(fig)
    print("ACTUAL_AIRFOIL_PLOT", args.output, flush=True)


if __name__ == "__main__":
    main()
