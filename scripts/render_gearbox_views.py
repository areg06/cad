#!/usr/bin/env python3
"""Orthographic review images from actual native display tessellation.

Use the existing system Python with NumPy/Pillow. Images are review illustrations;
the BRep validation receipt, not this painter renderer, establishes interference.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "projects/two-stage-gearbox"
WIDTH, HEIGHT = 2200, 1700
FONT_PATH = "/System/Library/Fonts/Supplemental/Arial.ttf"


def color(name):
    if name.startswith("G"):
        return np.array([196, 155, 69])
    if name.startswith("Shaft"):
        return np.array([113, 139, 166])
    if name.startswith("Bearing"):
        return np.array([180, 194, 200])
    if name.startswith("Internal"):
        return np.array([186, 109, 77])
    return np.array([111, 141, 151])


def offset(name):
    values = {
        "Shaft1": (105, 0, -95),
        "Shaft2": (-110, 0, 0),
        "Shaft3": (105, 0, 150),
        "G1_Input_37_RH": (105, -100, -25),
        "G2_Intermediate_156_LH": (-110, -100, -25),
        "G3_Intermediate_33_Spur": (-110, -100, 95),
        "G4_Output_127_Spur": (105, -100, 95),
        "HousingMain": (-160, 160, 0),
        "HousingTop": (-160, 160, 175),
        "HousingFront": (-160, -230, 0),
        "InternalCarrier_PRELIMINARY": (230, 30, 0),
    }
    if name in values:
        return np.array(values[name], dtype=float)
    bearing_offsets = (
        (105, 0, -200),
        (105, 0, -40),
        (-110, 0, -180),
        (-110, 0, 145),
        (240, -80, 180),
        (105, 0, 290),
    )
    return np.array(bearing_offsets[int(name[7]) - 1], dtype=float)


def render(
    records,
    filename,
    title,
    direction,
    exploded=False,
    remove_top=False,
    subtitle="PRELIMINARY / LECTURER REVIEW  |  Dimensions in mm",
    note=None,
    footer=None,
    caption=None,
):
    direction = np.array(direction, dtype=float)
    direction /= np.linalg.norm(direction)
    right = np.cross([0, 0, 1], direction)
    right /= np.linalg.norm(right)
    up = np.cross(direction, right)
    transform = np.array([right, up, direction]).T
    triangles, colors, labels = [], [], []
    light = np.array([0.2, -0.7, 0.7])
    light /= np.linalg.norm(light)
    for index, record in enumerate(records, 1):
        name = record["name"]
        if name == "HousingFront" and not exploded:
            continue
        if name == "HousingTop" and remove_top:
            continue
        vertices = np.array(record["points"], dtype=float)
        if exploded:
            vertices += offset(name)
        faces = np.array(record["faces"], dtype=int)
        world = vertices[faces]
        normals = np.cross(world[:, 1] - world[:, 0], world[:, 2] - world[:, 0])
        lengths = np.linalg.norm(normals, axis=1)
        normals /= np.maximum(lengths[:, None], 1e-12)
        intensity = 0.56 + 0.44 * np.abs(normals @ light)
        colors.append(
            np.clip(color(name)[None, :] * intensity[:, None], 0, 255).astype(np.uint8)
        )
        triangles.append(world @ transform)
        labels.append((index, name, vertices.mean(axis=0) @ transform))
    triangles = np.concatenate(triangles)
    colors = np.concatenate(colors)
    bounds = [triangles[:, :, i].min() for i in (0, 1)] + [
        triangles[:, :, i].max() for i in (0, 1)
    ]
    x0, y0, x1, y1 = bounds
    max_width = WIDTH - (560 if exploded else 240)
    scale = min(max_width / (x1 - x0), (HEIGHT - 390) / (y1 - y0))

    def pixels(points):
        return np.column_stack(
            (
                100 + (points[:, 0] - x0) * scale,
                HEIGHT - 180 - (points[:, 1] - y0) * scale,
            )
        )

    projected = pixels(triangles.reshape((-1, 3))).reshape((-1, 3, 2))
    image = Image.new("RGB", (WIDTH, HEIGHT), "#fafbfc")
    draw = ImageDraw.Draw(image)
    # Orthographic depth rasterization avoids painter-order artifacts where
    # large gear end-cap triangles span shafts, holes and other surfaces.
    pixels_rgb = np.full((HEIGHT, WIDTH, 3), (250, 251, 252), dtype=np.uint8)
    depth = np.full((HEIGHT, WIDTH), -np.inf, dtype=np.float64)
    for triangle, coordinates, shade in zip(triangles, projected, colors):
        xmin = max(0, int(np.floor(coordinates[:, 0].min())))
        xmax = min(WIDTH - 1, int(np.ceil(coordinates[:, 0].max())))
        ymin = max(0, int(np.floor(coordinates[:, 1].min())))
        ymax = min(HEIGHT - 1, int(np.ceil(coordinates[:, 1].max())))
        if xmax < xmin or ymax < ymin:
            continue
        (ax, ay), (bx, by), (cx, cy) = coordinates
        denominator = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(denominator) < 1e-9:
            continue
        xx = np.arange(xmin, xmax + 1)[None, :] + 0.5
        yy = np.arange(ymin, ymax + 1)[:, None] + 0.5
        u = ((by - cy) * (xx - cx) + (cx - bx) * (yy - cy)) / denominator
        v = ((cy - ay) * (xx - cx) + (ax - cx) * (yy - cy)) / denominator
        w = 1 - u - v
        zz = u * triangle[0, 2] + v * triangle[1, 2] + w * triangle[2, 2]
        area_depth = depth[ymin : ymax + 1, xmin : xmax + 1]
        visible = (u >= -1e-7) & (v >= -1e-7) & (w >= -1e-7) & (zz > area_depth)
        area_depth[visible] = zz[visible]
        pixels_rgb[ymin : ymax + 1, xmin : xmax + 1][visible] = shade
    image = Image.fromarray(pixels_rgb)
    draw = ImageDraw.Draw(image)
    title_font = ImageFont.truetype(FONT_PATH, 42)
    body_font = ImageFont.truetype(FONT_PATH, 25)
    tiny_font = ImageFont.truetype(FONT_PATH, 21)
    draw.text((95, 55), title, font=title_font, fill="#192e40")
    draw.text(
        (95, 113),
        subtitle,
        font=body_font,
        fill="#526678",
    )
    if not exploded:
        draw.text(
            (95, 150),
            note
            or ("Front/top covers removed; " if remove_top else "Front panel removed; ")
            + "internal carrier and attachment preliminary",
            font=body_font,
            fill="#9b5438",
        )
    draw.text(
        (95, HEIGHT - 100),
        footer
        or "Steel 45 shafts/gears  |  37:156 helical + 33:127 spur  |  "
        "Reduction 16.226044:1",
        font=body_font,
        fill="#344b60",
    )
    draw.text(
        (95, HEIGHT - 59),
        caption
        or "Orthographic projection of native CAD tessellation; review image, "
        "not a manufacturing drawing. Scale to fit.",
        font=tiny_font,
        fill="#647686",
    )
    if exploded:
        y = 230
        for index, name, anchor in labels:
            draw.text(
                (WIDTH - 475, y), f"{index:02d}  {name}", font=tiny_font, fill="#263e52"
            )
            xy = pixels(anchor[None, :])[0]
            draw.ellipse(
                (xy[0] - 17, xy[1] - 17, xy[0] + 17, xy[1] + 17),
                fill="white",
                outline="#273d51",
                width=2,
            )
            draw.text(
                (xy[0], xy[1]), str(index), font=tiny_font, fill="#273d51", anchor="mm"
            )
            y += 40
    path = PROJECT / "views" / filename
    image.save(path)
    return {
        "file": str(path.relative_to(PROJECT)),
        "triangles": len(triangles),
        "projection": "orthographic",
        "camera_direction": direction.tolist(),
        "exploded_offsets_mm": {r["name"]: offset(r["name"]).tolist() for r in records}
        if exploded
        else {},
    }


def main():
    meshfile = PROJECT / "evidence/display-mesh.json"
    records = json.loads(meshfile.read_text())
    outputs = [
        render(
            records,
            "01-front-orthographic.png",
            "FRONT  |  X-Z plane, input right/down, output right/up",
            (0, -1, 0),
        ),
        render(
            records,
            "02-isometric-cutaway.png",
            "ISOMETRIC CUTAWAY  |  Front and top covers removed",
            (1, -1, 1),
            remove_top=True,
        ),
        render(
            records,
            "03-exploded-assembly.png",
            "EXPLODED ASSEMBLY  |  Separate physical components",
            (1, -1, 1),
            True,
        ),
    ]
    (PROJECT / "evidence/views.json").write_text(json.dumps(outputs, indent=2) + "\n")
    print(json.dumps(outputs, indent=2))


if __name__ == "__main__":
    main()
