#!/usr/bin/env python3
"""Views of the actual twenty STL solids, transformed back to assembly coordinates."""

import json
import struct
from pathlib import Path

import numpy as np
import render_gearbox_views as view

KIT = (
    Path(__file__).resolve().parents[1]
    / "projects/two-stage-gearbox/print-kit-v2-20parts"
)


def main():
    plan = json.loads((KIT / "layout.json").read_text())
    records = []
    kinds = {}
    for p in plan["parts"]:
        name = p["id"]
        raw = (KIT / "stl" / (name + ".stl")).read_bytes()
        points = np.array(
            [v[3:12] for v in struct.iter_unpack("<12fH", raw[84:])]
        ).reshape(-1, 3)
        row = json.loads((KIT / "checks" / (name + ".json")).read_text())
        x, y, z, w = row["print_pose"]["quaternion"]
        r = np.array(
            [
                [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
            ]
        )
        local = (points - np.array(row["print_pose"]["origin"])) @ r
        world = local @ np.array(p["frame"]) + np.array(p["origin"])
        short = name[:3] + name[3:].replace("INTERMEDIATE", "INTERM").replace(
            "HOUSING", "CASE"
        )
        records.append(
            dict(name=short, points=world, faces=np.arange(len(world)).reshape(-1, 3))
        )
        kinds[short] = p["kind"]
    view.PROJECT = KIT
    view.WIDTH, view.HEIGHT = 1800, 1450
    colors = {
        "shaft": [101, 143, 189],
        "gear": [204, 161, 68],
        "bush": [109, 166, 118],
        "carrier": [161, 119, 175],
    }
    view.color = lambda name: np.array(colors.get(kinds[name], [162, 178, 187]))
    offsets = [
        (75, 0, -60),
        (-75, 0, -10),
        (75, 0, 85),
        (75, -80, -30),
        (-75, -80, -30),
        (-75, -80, 75),
        (75, -80, 75),
        (115, 0, -80),
        (115, 0, -20),
        (-115, 0, -60),
        (-115, 0, 90),
        (115, 0, 45),
        (115, 0, 135),
        (150, 30, 10),
        (-90, 90, 0),
        (90, 90, 0),
        (-90, -150, 0),
        (90, -150, 0),
        (-90, 30, 160),
        (90, 30, 160),
    ]
    moves = {r["name"]: np.array(v, dtype=float) for r, v in zip(records, offsets)}
    view.offset = lambda name: moves[name]
    (KIT / "views").mkdir(exist_ok=True)
    visible = [r for r in records if kinds[r["name"]] not in ("front", "top")]
    common = dict(
        subtitle="HALF SIZE / 20 PHYSICAL PARTS | mm | Hand-turned print prototype",
        footer=(
            "37:156 RH/LH helical + 33:127 spur | Reduction 16.226:1 | Fits untested"
        ),
        caption=(
            "Projection of the delivered STL geometry; scale to fit. "
            "Supports and snap force require physical review."
        ),
    )
    outputs = []
    outputs.append(
        view.render(
            visible,
            "01-front.png",
            "FRONT | X-Z | Input right/down; output right/up",
            (0, -1, 0),
            note="Four front/top cover pieces removed to expose the mechanism",
            **common,
        )
    )
    outputs.append(
        view.render(
            visible,
            "02-isometric-cutaway.png",
            "ISOMETRIC CUTAWAY | 1:2 scale",
            (1, -1, 0.8),
            note=(
                "Four front/top cover pieces removed; "
                "internal carrier remains preliminary"
            ),
            **common,
        )
    )
    outputs.append(
        view.render(
            records,
            "03-exploded.png",
            "EXPLODED | Exactly 20 physical pieces",
            (1, -1, 0.8),
            exploded=True,
            **common,
        )
    )
    (KIT / "evidence/views.json").write_text(json.dumps(outputs, indent=2) + "\n")


if __name__ == "__main__":
    main()
