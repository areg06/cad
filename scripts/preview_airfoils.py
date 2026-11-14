"""Render actual polygon coordinates with an existing matplotlib installation."""

import argparse
from pathlib import Path

from aeroworkbench.domain.airfoil import import_airfoil, naca4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    fixture = Path(__file__).resolve().parents[1] / "tests/fixtures/diamond.awbfoil"
    profiles = (
        naca4(),
        import_airfoil(fixture.read_bytes().decode("utf-8"), fixture.name),
    )
    fig, axes = plt.subplots(2, 1, figsize=(10, 4.8), layout="constrained")
    for ax, profile, color in zip(axes, profiles, ("#1479b8", "#8451a1")):
        points = profile.points + profile.points[:1]
        ax.plot([p[0] for p in points], [p[1] for p in points], color=color, lw=1.7)
        ax.fill([p[0] for p in points], [p[1] for p in points], color=color, alpha=0.08)
        ax.set_title(
            f"{profile.name} · {len(profile.points)} straight edges",
            loc="left",
            fontsize=12,
        )
        ax.set(
            xlabel="x/c (aft)",
            ylabel="z/c (up)",
            xlim=(-0.02, 1.02),
            ylim=(-0.085, 0.085),
        )
        ax.set_aspect("equal", adjustable="box")
        ax.grid(alpha=0.15)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle(
        "Validated normalized contours · sharp aerodynamic trailing edge", fontsize=14
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=160, facecolor="white")
    plt.close(fig)
    print(f"Rendered {args.output}; matplotlib {matplotlib.__version__}")


if __name__ == "__main__":
    main()
