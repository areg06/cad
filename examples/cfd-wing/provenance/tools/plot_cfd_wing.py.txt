"""Compare and plot a completed accepted 3D wing job into a new study folder."""
# ruff: noqa: E402 -- standalone repository source bootstrap

import argparse
import json
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aeroworkbench.adapters.cfd_pressure_comparison import compare_job
from aeroworkbench.adapters.job_store import write_json
from aeroworkbench.adapters.su2_wing_data import checksum, parse_history


def plot_pressure(report, output):
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(2, 3, figsize=(15, 9), layout="constrained")
    state = report["interpretation"].replace("_", " ")
    figure.suptitle(
        "ONERA M6 | SU2 supplied release Euler/slip\n"
        + state
        + " | physical validation not established",
        fontsize=15,
    )
    stations = [s for s in report["sections"] if s["section"] != 6]
    for axis, station in zip(axes.flat, stations):
        if "cut" in station:
            for name, color in (("upper", "#165c91"), ("lower", "#cd5b27")):
                branch = station["cut"]["branches"][name]
                axis.plot(
                    [row["x_over_chord"] for row in branch],
                    [row["Cp"] for row in branch],
                    color=color,
                    linewidth=1.4,
                    label="Euler " + name,
                )
        for recorded, marker, color, label in (
            (True, "o", "#303030", "NASA Test2308 ±0.02"),
            (False, "x", "#a23535", "Unmatched geometry"),
        ):
            points = [
                p
                for p in station.get("points", [])
                if (p["status"] == "RECORDED") == recorded
            ]
            if points:
                axis.errorbar(
                    [p["experimental"]["x_over_local_chord"] for p in points],
                    [p["experimental"]["Cp"] for p in points],
                    yerr=0.02,
                    fmt=marker,
                    markersize=3.5,
                    markerfacecolor="white",
                    markeredgewidth=0.8,
                    color=color,
                    elinewidth=0.6,
                    capsize=2,
                    label=label,
                    linestyle="none",
                )
        metrics = station.get("metrics", {})
        metric_label = (
            f"RMSE {metrics['RMSE']:.4f}"
            if "RMSE" in metrics
            else "comparison unavailable"
        )
        axis.set_title(
            f"η = {station['eta']:.2f} | "
            f"{metrics.get('covered', 0)}/{metrics.get('requested', 0)} taps\n"
            + metric_label,
            fontsize=10,
        )
        axis.set(xlabel="x / local chord", ylabel="Signed Cp (inverted axis)")
        axis.set_xlim(0, 1)
        axis.invert_yaxis()
        axis.grid(alpha=0.2)
        axis.legend(fontsize=7, loc="best")
    figure.supxlabel(
        "Finite-Reynolds measurements versus Euler/slip. Section6 excluded: "
        "η0.95/0.96 source conflict. ±0.02 is reported measurement accuracy.",
        fontsize=9,
    )
    figure.savefig(output / "wing-cp-comparison.png", dpi=160)
    plt.close(figure)


def plot_history(history, report, output):
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(1, 3, figsize=(15, 4.7), layout="constrained")
    figure.suptitle(
        "Native accepted history | steady screen "
        + report["source_steady_status"]
        + " | physical validation not established",
        fontsize=14,
    )
    iterations = [r["Inner_Iter"] for r in history]
    for field, color in (("rms[Rho]", "#165c91"), ("rms[RhoE]", "#cd5b27")):
        axes[0].plot(iterations, [r[field] for r in history], label=field, color=color)
    axes[0].axhline(
        -12, linestyle="--", linewidth=1, color="#555555", label="Density criterion −12"
    )
    axes[0].set(ylabel="Native log10 RMS residual", title="Residuals")
    for field, color in (("CL", "#165c91"), ("CD", "#cd5b27")):
        axes[1].plot(iterations, [r[field] for r in history], label=field, color=color)
    axes[1].set(ylabel="Native coefficient", title="Lift and inviscid drag")
    axes[2].plot(iterations, [r["CMy"] for r in history], label="CMy", color="#5f4b8b")
    axes[2].set(ylabel="Native CMy (positive nose-up)", title="Pitch moment")
    for axis in axes:
        axis.set_xlabel("Native inner iteration")
        axis.grid(alpha=0.2)
        axis.legend(fontsize=8)
    figure.savefig(output / "wing-native-history.png", dpi=160)
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument(
        "--reference-dir", type=Path, default=ROOT / "benchmarks/cfd-wing/reference"
    )
    parser.add_argument(
        "--plan",
        type=Path,
        default=ROOT / "benchmarks/cfd-wing/pressure-comparison-plan.json",
    )
    args = parser.parse_args()
    job, output = args.job.resolve(), args.output_dir.resolve()
    if output == job or output.is_relative_to(job):
        raise ValueError("Study outputs must be outside the read-only source job")
    if output.exists():
        raise ValueError("Use a new separate study directory")
    report = compare_job(job, args.reference_dir, args.plan)
    output.mkdir(parents=True, exist_ok=False)
    report["plot_script_sha256"] = checksum(Path(__file__).read_bytes())
    write_json(output / "pressure-comparison.json", report)
    if report["status"] != "RECORDED":
        print(
            json.dumps(
                {
                    "status": report["status"],
                    "report": str(output / "pressure-comparison.json"),
                }
            )
        )
        return 2
    if report["data_class"] != "analysis":
        raise ValueError("This command plots actual accepted analysis only")
    history_raw = (job / "artifacts/history.csv").read_bytes()
    if checksum(history_raw) != report["history_csv_sha256"]:
        raise ValueError("Accepted history changed before plotting")
    history = parse_history(history_raw)
    import matplotlib

    matplotlib.use("Agg")
    plot_pressure(report, output)
    plot_history(history, report, output)
    artifacts = {
        name: {
            "bytes": (output / name).stat().st_size,
            "sha256": checksum((output / name).read_bytes()),
        }
        for name in (
            "pressure-comparison.json",
            "wing-cp-comparison.png",
            "wing-native-history.png",
        )
    }
    write_json(
        output / "plot-provenance.json",
        {
            "schema_version": 1,
            "classification": (
                "Actual accepted native outputs; separate comparison study"
            ),
            "source_job_fingerprint": report["source_job_fingerprint"],
            "surface_csv_sha256": report["surface_csv_sha256"],
            "history_csv_sha256": report["history_csv_sha256"],
            "experimental_canonical_sha256": report["experimental_canonical_sha256"],
            "plan_sha256": report["plan_sha256"],
            "comparison_implementation_sha256": report["implementation_sha256"],
            "plot_script_sha256": report["plot_script_sha256"],
            "python_version": platform.python_version(),
            "matplotlib_version": matplotlib.__version__,
            "documentation": [
                "https://matplotlib.org/stable/api/_as_gen/matplotlib.axes.Axes.errorbar.html",
                "https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.subplots.html",
            ],
            "source_steady_status": report["source_steady_status"],
            "physical_validation": "not_validated",
            "artifacts": artifacts,
        },
    )
    print(json.dumps({"status": "RECORDED", "output_dir": str(output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
