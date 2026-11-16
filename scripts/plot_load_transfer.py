#!/usr/bin/env python3
# ruff: noqa: E402 -- standalone source bootstrap before optional plotting imports
"""Export source/receiver load inspection from a verified actual native job."""

import argparse
import hashlib
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from check_load_transfer import load_accepted
from check_structural_beam import DISK_RESERVE, _heavy_lease

from aeroworkbench.adapters.job_store import file_digest, write_json
from aeroworkbench.adapters.process_metrics import own_process_memory
from aeroworkbench.adapters.simulation_process import memory_pressure_flag


class PlotResourceBlocked(ValueError):
    pass


def _guard():
    sample = own_process_memory()
    if (
        memory_pressure_flag() != 1
        or max(sample["rss_bytes"], sample["physical_footprint_bytes"] or 0)
        > 512 * 1024 * 1024
    ):
        raise PlotResourceBlocked(
            "Normal pressure1 and bounded512MiB plot process required"
        )
    return sample


def plot(job, directory):
    import shutil

    directory = Path(directory).absolute()
    if directory.exists():
        raise ValueError("Fresh plot directory required")
    record = {
        "status": "FAIL",
        "kind": "actual native-data visualization; no new structural solve",
        "plot_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "physical_validation": "not_validated",
        "coupling": "one_way_static",
    }
    started = time.monotonic()
    with _heavy_lease():
        try:
            record["pressure_before"] = memory_pressure_flag()
            record["memory_before"] = _guard()
            disk_base = directory.parent
            while not disk_base.exists():
                disk_base = disk_base.parent
            if shutil.disk_usage(disk_base).free < DISK_RESERVE:
                raise ValueError("512MiB reserve required")
            observed = load_accepted(job)
            if observed["assessment"]["status"] != "PASS":
                raise ValueError("Passed native reference required for accepted figure")
        except Exception as exc:
            directory.mkdir(parents=True)
            record.update(
                status="BLOCKED" if isinstance(exc, PlotResourceBlocked) else "FAIL",
                error=str(exc),
                rendering_started=False,
            )
            write_json(directory / "plot-record.json", record)
            raise
        directory.mkdir(parents=True)
        try:
            record["rendering_started"] = True
            os.environ["MPLCONFIGDIR"] = str(directory / "matplotlib-cache")
            os.environ.update(
                OMP_NUM_THREADS="1",
                OPENBLAS_NUM_THREADS="1",
                VECLIB_MAXIMUM_THREADS="1",
            )
            import matplotlib

            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            import numpy as np
            from mpl_toolkits.mplot3d.art3d import Poly3DCollection

            record["memory_after_import"] = _guard()
            source = observed["source"]
            mesh = observed["mesh"]
            data = observed["data"]
            g = source.geometry
            fig = plt.figure(figsize=(14, 7.5), layout=None)
            axes = [fig.add_subplot(1, 2, n, projection="3d") for n in (1, 2)]
            fig.subplots_adjust(
                left=0.02, right=0.98, bottom=0.26, top=0.77, wspace=0.08
            )
            for ax in axes:
                for x in (0, g.chord_m):
                    ax.plot(
                        [x, x],
                        [g.y_min, g.semispan_m],
                        [g.top_z, g.top_z],
                        color="#67798d",
                        lw=0.9,
                    )
                for y in (g.y_min, g.semispan_m):
                    ax.plot(
                        [0, g.chord_m],
                        [y, y],
                        [g.top_z, g.top_z],
                        color="#67798d",
                        lw=0.9,
                    )
                ax.add_collection3d(
                    Poly3DCollection(
                        [
                            [
                                (0, 0, -g.thickness_m / 2),
                                (g.chord_m, 0, -g.thickness_m / 2),
                                (g.chord_m, 0, g.thickness_m / 2),
                                (0, 0, g.thickness_m / 2),
                            ]
                        ],
                        facecolors="#4d5662",
                        alpha=0.25,
                    )
                )
                ax.set(
                    xlabel="FRD X forward [m]",
                    ylabel="FRD Y right [m]",
                    zlabel="FRD Z down [m]",
                )
                ax.set_xlim(-0.04, g.chord_m + 0.04)
                ax.set_ylim(g.y_min - 0.05, g.semispan_m + 0.05)
                # Reverse the displayed Z axis: negative FRD Z is physically up.
                ax.set_zlim(0.22, -0.22)
                ax.set_box_aspect((0.5, g.semispan_m - g.y_min, 0.5))
                ax.view_init(elev=24, azim=-145)
                ax.tick_params(labelsize=8)
                if g.side == "full":
                    ax.set_xticks([0, g.chord_m])
                    ax.set_yticks([g.y_min, 0, g.semispan_m])
                    ax.set_zticks([-0.2, 0, 0.2])
                    ax.set_xlabel("FRD X forward [m]", labelpad=10)
                    ax.set_ylabel("FRD Y right [m]", labelpad=14)
                    ax.set_zlabel("FRD Z down [m]", labelpad=10)
            patches, sections = source.effective_loads()
            source_points = []
            source_vectors = []
            for p in patches:
                polygon = [
                    (p.x0, p.y0, g.top_z),
                    (p.x1, p.y0, g.top_z),
                    (p.x1, p.y1, g.top_z),
                    (p.x0, p.y1, g.top_z),
                ]
                axes[0].add_collection3d(
                    Poly3DCollection(
                        [polygon], facecolors="#f6b26b", edgecolors="#bd5e10", alpha=0.6
                    )
                )
                source_points.append(((p.x0 + p.x1) / 2, (p.y0 + p.y1) / 2, g.top_z))
                source_vectors.append(
                    tuple(t * (p.x1 - p.x0) * (p.y1 - p.y0) for t in p.traction_Pa)
                )
            seen = set()
            for line in sections:
                axes[0].plot(
                    [line.x_m] * len(line.stations_m),
                    line.stations_m,
                    [g.top_z] * len(line.stations_m),
                    color="#bd5e10",
                    lw=1.5,
                )
                for y, q in zip(line.stations_m, line.force_per_span_N_m):
                    point = (line.x_m, y, g.top_z)
                    if point not in seen:
                        source_points.append(point)
                        source_vectors.append(q)
                        seen.add(point)
            if patches and sections:
                raise ValueError(
                    "Registered figures keep patch and section units separate"
                )
            source_unit = "cell resultant [N]" if patches else "section q [N/m]"

            def arrows(ax, points, vectors, color):
                p = np.asarray(points, dtype=float)
                f = np.asarray(vectors, dtype=float)
                magnitude = np.linalg.norm(f, axis=1)
                valid = magnitude > 1e-15
                maximum = float(magnitude.max())
                if not valid.any():
                    raise ValueError("No visible nonzero loads")
                scale = 0.16 / maximum
                ax.quiver(
                    *p[valid].T,
                    *f[valid].T,
                    length=scale,
                    normalize=False,
                    color=color,
                    arrow_length_ratio=0.18,
                    linewidth=1.05,
                )
                return maximum, scale

            max_source, source_scale = arrows(
                axes[0], source_points, source_vectors, "#bd5e10"
            )
            loads = data["mapping"]["nodal_loads"]
            points = [row["position_m"] for row in loads]
            forces = [row["force_N"] for row in loads]
            positions = mesh.receiver.positions
            for row in mesh.receiver.node_ids:
                p = np.asarray([positions[n] for n in row])
                axes[1].plot(*p.T, color="#a9bcc7", lw=0.6)
            for column in zip(*mesh.receiver.node_ids):
                p = np.asarray([positions[n] for n in column])
                axes[1].plot(*p.T, color="#a9bcc7", lw=0.6)
            root = np.asarray([positions[n] for n in mesh.fixed if n in positions])
            axes[1].scatter(
                *root.T, color="#272e36", s=15, label="clamped receiver nodes"
            )
            max_target, target_scale = arrows(axes[1], points, forces, "#187b8a")
            axes[0].set_title("Source: " + source_unit, fontsize=12, pad=12)
            axes[1].set_title(
                "Transferred consistent nodal forces [N]", fontsize=12, pad=12
            )
            axes[1].legend(loc="upper right", fontsize=8)
            ptxt = (
                f"p(abs)={patches[0].pressure_Pa:g} Pa, "
                f"p(ref)={patches[0].reference_Pa:g} Pa; outward n=(0,0,-1)"
                if patches
                else "Prescribed linear q(y); point=(0.05,y,-0.02) m; explicit mirror="
                + source.symmetry
            )
            fig.suptitle(
                "ONE-WAY analytic loads → structural wing\n" + data["case_key"],
                fontsize=16,
                y=0.97,
            )
            fig.text(0.5, 0.86, ptxt, ha="center", fontsize=10)

            def vector(row):
                return "(" + ", ".join(f"{v:.6g}" for v in row) + ")"

            src = data["mapping"]["source_totals"]
            mapped = data["mapping"]["mapped_totals"]
            assessment = data["assessment"]
            foot = [
                "Source F="
                + vector(src["force_N"])
                + " N; M="
                + vector(src["moment_N_m"])
                + " N m",
                "Mapped F="
                + vector(mapped["force_N"])
                + " N; M="
                + vector(mapped["moment_N_m"])
                + " N m",
                "Corrected support F="
                + vector(assessment["physical_support_reaction_FRD"]["force_N"])
                + " N; M="
                + vector(assessment["physical_support_reaction_FRD"]["moment_N_m"])
                + " N m",
                "Mapping / solver errors are separate; all moments about FRD "
                "origin(0,0,0) m. Arrows use separate relative scales, "
                "not equal source/receiver magnitudes.",
                "Revision " + g.revision_id + " | source case " + source.id,
                "Illustrative homogeneous C3D8 equilibrium only; "
                "no measured aircraft, CFD, deformation feedback, "
                "aeroelasticity or flutter prediction.",
            ]
            for i, line in enumerate(foot):
                fig.text(0.045, 0.205 - 0.029 * i, line, fontsize=8.2)
            path = directory / "load-transfer.png"
            fig.savefig(path, dpi=160, facecolor="white")
            plt.close(fig)
            record.update(
                status="PASS_RENDERED_REQUIRES_VISUAL_REVIEW",
                case_key=data["case_key"],
                job_id=observed["spec"].id,
                source_case_id=source.id,
                geometry=g.to_dict(),
                frame="aircraft_frd",
                source_arrow_unit=source_unit,
                source_arrow_maximum=max_source,
                target_arrow_maximum_N=max_target,
                source_arrow_length_scale=source_scale,
                target_arrow_length_scale=target_scale,
                arrow_drawing_threshold=1e-15,
                moment_origin_m=[0, 0, 0],
                png={
                    "bytes": file_digest(path, 8 * 1024 * 1024)[0],
                    "sha256": file_digest(path, 8 * 1024 * 1024)[1],
                },
                matplotlib=matplotlib.__version__,
                numpy=np.__version__,
                backend=matplotlib.get_backend(),
            )
            record["memory_after_render"] = _guard()
        except BaseException as exc:
            record.update(
                status="BLOCKED" if isinstance(exc, PlotResourceBlocked) else "FAIL",
                error_type=type(exc).__name__,
                error=str(exc)[:2000],
            )
            raise
        finally:
            record["elapsed_s"] = time.monotonic() - started
            write_json(directory / "plot-record.json", record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    record = plot(args.job, args.directory)
    print(
        {
            "status": record["status"],
            "case_key": record["case_key"],
            "png": str(args.directory / "load-transfer.png"),
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
