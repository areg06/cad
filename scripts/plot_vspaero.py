"""Render a verified actual wing-study snapshot with separate drag components."""

import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    job = args.job_dir
    record = json.loads((job / "record.json").read_text())
    raw = (job / "result.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == record["result_sha256"]
    receipt = json.loads(raw)
    assert (
        receipt["data_class"] == "analysis"
        and receipt["provenance"]["solver_name"] == "VSPAERO"
    )
    artifact = next(
        a for a in receipt["artifacts"] if a["name"] == "vspaero-results.json"
    )
    raw = (job / "artifacts/vspaero-results.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == artifact["sha256"]
    data = json.loads(raw)
    assert data["fingerprint"] == receipt["fingerprint"]
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    points = data["points"]
    point = points[-1]
    references = data["references"]
    conditions = data["conditions"]
    settings = data["settings"]
    fig, grid = plt.subplots(2, 2, figsize=(11, 8))
    fig.suptitle(
        "SINGLE-WING STUDY · OpenVSP 3.56.0 / VSPAERO 7.2.2\n"
        f"Thin lifting surfaces · full span {references['span_m']:g}m · "
        f"Sref {references['area_m2']:g}m² · MAC {references['mac_m']:.6g}m\n"
        f"Mach {conditions['mach']:g} · V {conditions['speed_m_s']:g}m/s · "
        f"Re(MAC) {conditions['reynolds']:.0f} · one CPU",
        fontsize=11,
    )
    axis = grid[0, 0]
    for key, label, style in (
        ("CLi", "Reported inviscid component", "o-"),
        ("CLtot", "Reported solver total", "s--"),
    ):
        axis.plot(
            [p["alpha_deg"] for p in points],
            [p[key] for p in points],
            style,
            label=label,
            markersize=5,
        )
    axis.set(xlabel="Angle of attack (degrees)", ylabel="Whole-wing lift coefficient")
    axis.legend(fontsize=8)
    axis.grid(alpha=0.25)
    axis = grid[0, 1]
    axis.bar(
        ["CDi\nnear-field", "CDiw\nwake-plane", "CDo\nempirical"],
        [point[k] for k in ("CDi", "CDiw", "CDo")],
        color=["#176695", "#79b1cf", "#d9942b"],
    )
    axis.set(
        ylabel="Separate reported drag coefficients",
        title=f"At {point['alpha_deg']:g}°; solver CDtot {point['CDtot']:.6f}",
    )
    axis.grid(axis="y", alpha=0.25)
    load = point["spanwise"]
    order = sorted(range(len(load["Yavg"])), key=lambda i: load["Yavg"][i])
    axis = grid[1, 0]
    axis.plot(
        [load["Yavg"][i] for i in order],
        [load["cl"][i] for i in order],
        "o-",
        markersize=4,
        color="#176695",
    )
    axis.set(
        xlabel="OpenVSP y: right positive (m)",
        ylabel="Reported section cl",
        title=f"Actual spanwise load at {point['alpha_deg']:g}°",
    )
    axis.grid(alpha=0.25)
    axis = grid[1, 1]
    native = json.loads((job / "inputs/native-geometry.json").read_text())
    actual = {
        r["name"]: r["actual_points_m"] for r in data["geometry_check"]["stations"]
    }
    contour = [
        ("left_tip", "le"),
        ("left_mid", "le"),
        ("left_root", "le"),
        ("right_mid", "le"),
        ("right_tip", "le"),
        ("right_tip", "te"),
        ("right_mid", "te"),
        ("right_root", "te"),
        ("left_mid", "te"),
        ("left_tip", "te"),
        ("left_tip", "le"),
    ]
    axis.plot(
        [actual[name][edge][1] for name, edge in contour],
        [actual[name][edge][0] for name, edge in contour],
        color="#176695",
        label="Exported aero stations",
    )
    coords = [p for row in native["stations"] for p in row["points"].values()]
    axis.scatter(
        [p[1] for p in coords],
        [p[0] for p in coords],
        s=35,
        facecolors="none",
        edgecolors="#d9942b",
        label="Measured CAD vertices",
        zorder=4,
    )
    axis.invert_yaxis()
    axis.set(
        xlabel="Span y (m)",
        ylabel="x aft (m)",
        title="Independent station/planform check",
    )
    axis.set_aspect("equal", adjustable="datalim")
    axis.grid(alpha=0.25)
    axis.legend(fontsize=7)
    stamp = data["source_geometry"]
    text = (
        f"Source revision: {stamp['revision_id']}\nGeometry SHA256: {stamp['sha256']}\n"
        f"{settings['tess_w']} circumference nodes / "
        f"{settings['span_nodes_per_section']} span nodes per section · "
        f"{settings['wake_nodes']} wake nodes / "
        f"{settings['wake_iterations']} requested wake iterations · "
        "last-step check unrun when only one sample is returned\n"
        "Chosen fluid properties; no measured user atmosphere. CDi and CDiw are "
        "alternate induced-drag reports; CDo is an empirical correction.\n"
        "No XFOIL drag coupling or other aircraft components added · "
        "limited mesh/wake checks · no stall or physical validation"
    )
    fig.text(0.055, 0.025, text, fontsize=7.2, va="bottom", linespacing=1.5)
    fig.tight_layout(rect=(0.02, 0.18, 0.98, 0.9), h_pad=2)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=140)
    fig.savefig(args.output.with_suffix(".svg"))
    plt.close(fig)
    print("ACTUAL_WING_PLOT", args.output, flush=True)


if __name__ == "__main__":
    main()
