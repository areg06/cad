"""Scientific plots and portable comparison bundles; optional Matplotlib only."""

import csv
import io
import json
import math
import os
import shutil
import tempfile
import textwrap
from datetime import datetime, timezone
from pathlib import Path

from aeroworkbench.domain.jobs import canonical

from .analysis_results import (
    comparison,
    describe,
    downsample,
    load_study,
    settings_status,
)
from .job_store import file_digest

COLORS = ("#126a96", "#b85b18")


def figure(studies, views):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    fig = Figure(figsize=(10.5, 7.3), layout="constrained")
    FigureCanvasAgg(fig)
    grid = fig.subplots(2, 2)
    fig.suptitle(
        "Aerodynamic comparison - preliminary, physical validation NOT established\n"
        + (
            "Explicit common Sref/MAC conversion; native distributions below"
            if any(v["conversion"]["operation"].startswith("explicit") for v in views)
            else "Native coefficient references; lines join sampled points only"
        ),
        fontsize=11,
    )
    valid = [s for s in studies if s is not None and s.data is not None]
    wing = bool(valid) and valid[0].method == "wing_3d"
    plot_keys = (
        (("CLtot",), ("CDi", "CDiw", "CDo", "CDtot"), ("CMytot",))
        if wing
        else (("cl",), ("cd", "cd_pressure"), ("cm_c4",))
    )
    axes = (grid[0, 0], grid[0, 1], grid[1, 0])
    for axis, keys, title in zip(
        axes,
        plot_keys,
        ("Lift coefficient", "Separate drag reports", "Pitch coefficient"),
    ):
        for idx, (study, view) in enumerate(zip(studies, views)):
            if not study or not study.data:
                continue
            rows = view["rows"]
            x = [p["alpha_deg"] for p in rows]
            for j, key in enumerate(keys):
                y = [
                    None
                    if p["status"] in ("failed", "nonconverged")
                    else p["values"][key]
                    for p in rows
                ]
                px, py = downsample(x, y)
                axis.plot(
                    px,
                    [math.nan if v is None else v for v in py],
                    ("o-", "s--", "^:", "d-.")[j],
                    color=COLORS[idx],
                    label=f"{'AB'[idx]} {key}",
                    markersize=4,
                    linewidth=1.2,
                )
                failed = [
                    (p["alpha_deg"], p["values"][key])
                    for p in rows
                    if p["status"] == "failed"
                ]
                if failed:
                    axis.scatter(
                        *zip(*failed),
                        marker="x",
                        color="#b01c2e",
                        label="failed check",
                        s=28,
                    )
            gaps = [p["alpha_deg"] for p in rows if p["status"] == "nonconverged"]
            for alpha in gaps:
                axis.axvline(alpha, color=COLORS[idx], alpha=0.22, linestyle=":")
            if gaps:
                axis.plot(
                    gaps,
                    [0.035] * len(gaps),
                    "x",
                    color=COLORS[idx],
                    transform=axis.get_xaxis_transform(),
                    markersize=6,
                    label=f"{'AB'[idx]} nonconverged; no value",
                )
        axis.set(
            title=title,
            xlabel="Angle of attack (deg)",
            ylabel="Dimensionless coefficient",
        )
        axis.grid(alpha=0.2)
        handles, _ = axis.get_legend_handles_labels()
        if handles:
            axis.legend(fontsize=7, ncol=2)
    axis = grid[1, 1]
    for idx, study in enumerate(studies):
        if not study or not study.data:
            continue
        points = [
            p
            for p in study.data["points"]
            if p.get("status") != "nonconverged"
            and p.get("numerical_status") != "failed"
        ]
        if not points:
            continue
        point = points[-1]
        if wing:
            arrays = point["spanwise"]
            rows = sorted(zip(arrays["Yavg"], arrays["cl"]))
        else:
            # Keep upper/lower surface sequence; sorting x would join surfaces.
            rows = [(p["x_c"], p["cp"]) for p in point["pressure"]]
        x, y = zip(*rows)
        x, y = downsample(x, y)
        axis.plot(
            x,
            y,
            "-",
            color=COLORS[idx],
            linewidth=1.2,
            label=f"{'AB'[idx]} native distribution at {point['alpha_deg']:g} deg",
        )
    axis.set(
        title="Native section loading" if wing else "Native pressure distribution",
        xlabel="Span y right-positive (m)" if wing else "x/chord aft",
        ylabel="Section cl (native convention)" if wing else "Cp",
    )
    if not wing:
        axis.invert_yaxis()
    axis.grid(alpha=0.2)
    handles, _ = axis.get_legend_handles_labels()
    if handles:
        axis.legend(fontsize=7)
    return fig


def plot_png(studies, views):
    fig = figure(studies, views)
    output = io.BytesIO()
    fig.savefig(output, format="png", dpi=115)
    fig.clear()
    return output.getvalue()


def value_text(views):
    lines = ["Raw and displayed coefficients are dimensionless. Unavailable = null."]
    for idx, view in enumerate(views):
        lines += [
            f"\n{'AB'[idx]}: {view['name']} | execution {view['execution']}",
            "Conversion: " + canonical(view["conversion"]),
        ]
        if view["error"]:
            lines.append(view["error"])
        if not view["rows"]:
            lines.append("No accepted numeric result is available.")
        if view["execution_reason"]:
            lines.append("Execution reason: " + str(view["execution_reason"]))
        for row in view["rows"]:
            values = ", ".join(
                f"{k}={v:.12g}" if v is not None else f"{k}=unavailable"
                for k, v in row["values"].items()
            )
            lines.append(f"alpha={row['alpha_deg']:g} deg | {row['status']} | {values}")
            if row["failure_reason"]:
                lines.append("  " + row["failure_reason"])
    return "\n".join(lines)


def _text_pages(pdf, title, text, page_number):
    from matplotlib.figure import Figure

    lines = []
    for line in text.splitlines():
        # ASCII PDF prose avoids missing glyphs and keeps hashes readable.
        line = line.encode("ascii", "backslashreplace").decode()
        lines.extend(
            textwrap.wrap(
                line, width=90, replace_whitespace=False, drop_whitespace=False
            )
            or [""]
        )
    for start in range(0, len(lines), 53):
        fig = Figure(figsize=(8.27, 11.69))
        fig.text(0.07, 0.95, title, fontsize=14, color="#126a96", weight="bold")
        fig.text(
            0.07,
            0.917,
            "PRELIMINARY ANALYSIS | Physical validation not established",
            fontsize=8,
        )
        fig.text(
            0.07,
            0.885,
            "\n".join(lines[start : start + 53]),
            fontsize=9,
            family="monospace",
            va="top",
            linespacing=1.45,
        )
        fig.text(
            0.07,
            0.045,
            f"AeroWorkbench | comparison snapshot | page {page_number}",
            fontsize=8,
        )
        pdf.savefig(fig)
        fig.clear()
        page_number += 1
    return page_number


def export_comparison(destination, studies, statuses, normalize_to_first=False):
    """New directory only, atomic publication locally; verified raw copies included."""
    from matplotlib.backends.backend_pdf import PdfPages

    if not 1 <= len(studies) <= 2 or len(statuses) != len(studies):
        raise ValueError("Select one or two studies with captured source states")
    views = comparison(studies, normalize_to_first)
    destination = Path(destination).expanduser().absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(
            "Choose a new report directory; existing files are preserved"
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".awb-comparison-", dir=destination.parent))
    try:
        payload = {
            "schema_version": 1,
            "kind": "AeroWorkbench comparison snapshot",
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "physical_validation": "not_validated",
            "engineering_validity": "not_established",
            "uncertainty": "unavailable; no bands invented",
            "plot_sampling": (
                "at most240 points/series, extrema envelope; "
                "gaps retained; CSV and raw not downsampled"
            ),
            "source_states_at_export": statuses,
            "views": views,
            "studies": [],
        }
        for idx, study in enumerate(studies):
            entry = {
                "label": "AB"[idx],
                "source_folder": str(study.directory),
                "source_state": statuses[idx],
                "settings_state": settings_status(study),
                "diagnostic": study.error,
                "execution_state": study.state,
                "execution_location": study.location,
                "spec": study.spec.to_dict() if study.spec else None,
                "accepted_result": study.result,
                "raw_inventory": list(study.inventory),
            }
            if study.data:
                target = stage / "raw" / "AB"[idx]
                target.mkdir(parents=True)
                for item in study.inventory:
                    path = Path(item["path"])
                    source, output = study.directory / path, target / path
                    output.parent.mkdir(parents=True, exist_ok=True)
                    if source.is_symlink() or source.parent.is_symlink():
                        raise ValueError("Raw source became linked during export")
                    # Bound the copy even if a source is concurrently replaced/grown.
                    with source.open("rb") as src, output.open("xb") as dst:
                        remaining = item["bytes"]
                        while remaining:
                            chunk = src.read(min(1024 * 1024, remaining))
                            if not chunk:
                                raise ValueError("Raw source truncated during export")
                            dst.write(chunk)
                            remaining -= len(chunk)
                        if src.read(1):
                            raise ValueError("Raw source grew during export")
                    if file_digest(output, item["bytes"]) != (
                        item["bytes"],
                        item["sha256"],
                    ):
                        raise ValueError("Raw source changed during export")
                copied = load_study(target)
                if (
                    copied.error
                    or copied.data != study.data
                    or copied.result != study.result
                ):
                    raise ValueError(
                        "Exported raw study differs from displayed snapshot"
                    )
            payload["studies"].append(entry)
        (stage / "comparison.json").write_text(
            json.dumps(payload, indent=2, allow_nan=False) + "\n"
        )
        with (stage / "values.csv").open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(
                (
                    "study",
                    "job_id",
                    "alpha_deg",
                    "point_status",
                    "coefficient",
                    "raw_value",
                    "display_value",
                    "unit",
                )
            )
            for idx, view in enumerate(views):
                for row in view["rows"]:
                    for key, raw in row["raw"].items():
                        writer.writerow(
                            (
                                "AB"[idx],
                                view["job_id"],
                                row["alpha_deg"],
                                row["status"],
                                key,
                                "unavailable" if raw is None else repr(raw),
                                "unavailable"
                                if row["values"][key] is None
                                else repr(row["values"][key]),
                                "1",
                            )
                        )
        with PdfPages(
            stage / "comparison.pdf",
            metadata={"Title": "Aerodynamic comparison", "Author": "AeroWorkbench"},
        ) as pdf:
            page = 1
            for i, study in enumerate(studies):
                page = _text_pages(
                    pdf,
                    f"Study {'AB'[i]} - conditions and status",
                    describe(study, statuses[i]),
                    page,
                )
            plot = figure(studies, views)
            plot.supxlabel(
                f"AeroWorkbench | comparison snapshot | page {page}", fontsize=8
            )
            pdf.savefig(plot)
            plot.savefig(stage / "comparison.png", dpi=115)
            plot.clear()
            page += 1
            page = _text_pages(
                pdf, "Values and explicit conversions", value_text(views), page
            )
            appendix = (
                "Full raw inputs/outputs are copied under raw/A and raw/B "
                "when verified.\n"
            )
            appendix += "Each hash below identifies the exported original bytes.\n\n"
            for entry in payload["studies"]:
                appendix += f"\nStudy {entry['label']}\n"
                appendix += "Source: " + entry["source_folder"] + "\n"
                appendix += "Diagnostic: " + entry["diagnostic"] + "\n"
                appendix += "Captured spec: " + canonical(entry["spec"]) + "\n"
                for item in entry["raw_inventory"]:
                    appendix += (
                        f"{item['path']} ({item['bytes']} bytes)\n"
                        f"SHA256 {item['sha256']}\n"
                    )
            _text_pages(pdf, "Input and output provenance", appendix, page)
        hashes = []
        for path in sorted(stage.rglob("*")):
            if path.is_file():
                size, digest = file_digest(path, 40 * 1024 * 1024)
                hashes.append(
                    {
                        "path": path.relative_to(stage).as_posix(),
                        "bytes": size,
                        "sha256": digest,
                    }
                )
        (stage / "contents.json").write_text(json.dumps(hashes, indent=2) + "\n")
        if destination.exists():
            raise FileExistsError("Report destination appeared during export")
        os.rename(stage, destination)
        return destination
    except BaseException:
        shutil.rmtree(stage)
        raise
