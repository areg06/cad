#!/usr/bin/env python3
"""Illustrated supplier booklet for unchanged, accepted all-plastic V3 meshes."""

# ruff: noqa: E501 -- print-ready prose strings

import argparse
import csv
import hashlib
import json
import math
import shutil
import sys
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from aeroworkbench.domain.export_validation import parse_mesh  # noqa: E402

PROJECT = ROOT / "projects/private-jet-trainer/all-plastic-v3"
SOURCE = PROJECT / "print-company-v3"
RELEASE = PROJECT / "supplier-release-v3"
OUT = RELEASE / "Aviation-Institute-Print-Pack-v3"
TMP = ROOT / "tmp/pdfs/institute-supplier-v3"
PDF = ROOT / "output/pdf/Aviation-Institute-Print-and-Assembly-v3.pdf"
ARCHIVE = PROJECT / "Aviation-Institute-PRINT-PACK-v3.zip"
GEOMETRY_SHA = "bd42290481c99c288ce6216a3e11272e59b3701d6443ac10c2f5b491d66e948b"
OLD_ZIP_SHA = "4e04e84a6f2776ec28da453bd718407cbc668d8bdac1b6a44d5be0dd360ebb65"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def csv_rows(name):
    with (SOURCE / name).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def inputs():
    rows = csv_rows("PRINT_ORDER.csv")
    joints = csv_rows("ENGINE_JOINTS.csv")
    manifest = json.loads((SOURCE / "package-manifest.json").read_text())
    native = json.loads((PROJECT / "evidence/native-10/print-set.json").read_text())
    assert len(rows) == len({r["id"] for r in rows}) == 138
    for r in rows:
        for field in (
            "assembly_qty",
            "coupon_qty",
            "stage_A_first",
            "stage_B_after_approval",
            "total_ship",
        ):
            r[field] = int(r[field])
        assert r["assembly_qty"] + r["coupon_qty"] == r["total_ship"]
        assert r["stage_A_first"] + r["stage_B_after_approval"] == r["total_ship"]
    assert [
        sum(r[k] for r in rows)
        for k in (
            "assembly_qty",
            "coupon_qty",
            "stage_A_first",
            "stage_B_after_approval",
            "total_ship",
        )
    ] == [780, 21, 73, 728, 801]
    assert len(joints) == len({j["joint_id"] for j in joints}) == 170
    counts = Counter(j[k] for j in joints for k in ("pin_part", "keeper_part"))
    for r in rows:
        if (
            r["part"].startswith(("Pin4-", "Pin6-", "Keeper4", "Keeper6"))
            and r["assembly_qty"]
        ):
            assert counts[r["part"]] == r["assembly_qty"]
    assert sum(counts.values()) == 340
    assert sha(PROJECT / "model/All-Plastic-accepted-assembly.FCStd") == GEOMETRY_SHA
    assert sha(PROJECT / "All-Plastic-PRINT-KIT-v3.zip") == OLD_ZIP_SHA
    for name in (
        "digital-acceptance",
        "manual-controls-native",
        "timer-native",
        "saved-project-checks",
    ):
        assert (
            json.loads((PROJECT / "evidence" / (name + ".json")).read_text())["status"]
            == "PASS"
        )
    for r, checks in zip(rows, manifest["meshes"]):
        assert r["id"] == checks["id"] and checks["passed"]
        assert sha(SOURCE / r["stl_file"]) == checks["stl_sha256"]
        assert sha(SOURCE / r["3mf_alternative"]) == checks["3mf_sha256"]
    return rows, joints, manifest, native


def previews(rows, native):
    """Small orthographic mesh renders; one design in memory at a time."""
    cached = RELEASE / "preview-evidence.json"
    if cached.exists():
        previous = json.loads(cached.read_text())["designs"]
        if len(previous) == len(rows) and all(
            p["id"] == r["id"]
            and (TMP / (r["id"] + ".png")).exists()
            and p["preview_sha256"] == sha(TMP / (r["id"] + ".png"))
            and p["mesh_sha256"] == sha(SOURCE / r["3mf_alternative"])
            for p, r in zip(previous, rows)
        ):
            for p, r in zip(previous, rows):
                r["preview"] = TMP / (r["id"] + ".png")
                r["bed_mm"] = p["bed_mm"]
            return
    import numpy as np
    from PIL import Image, ImageDraw

    records = {r["name"]: r for r in native["parts"]}
    TMP.mkdir(parents=True, exist_ok=True)
    camera = np.array([1.0, -1.6, 1.2])
    camera /= np.linalg.norm(camera)
    right = np.cross([0, 0, 1], camera)
    right /= np.linalg.norm(right)
    up = np.cross(camera, right)
    light = np.array([-0.3, -0.5, 1.0])
    light /= np.linalg.norm(light)
    result = []
    for r in rows:
        triangles = np.array(
            parse_mesh((SOURCE / r["3mf_alternative"]).read_bytes(), "3mf")
        )
        lo, hi = triangles.min(axis=(0, 1)), triangles.max(axis=(0, 1))
        r["bed_mm"] = [float(x) for x in hi - lo]
        centered = triangles - (lo + hi) / 2
        xy = np.stack((centered @ right, centered @ up), axis=-1)
        size = np.ptp(xy, axis=(0, 1))
        scale = min(212 / max(size[0], 0.01), 152 / max(size[1], 0.01))
        middle = (xy.min(axis=(0, 1)) + xy.max(axis=(0, 1))) / 2
        xy = (xy - middle) * scale
        xy[..., 0] += 120
        xy[..., 1] = 85 - xy[..., 1]
        normals = np.cross(
            triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
        )
        length = np.linalg.norm(normals, axis=1)
        normals = normals / np.maximum(length[:, None], 1e-20)
        visible = normals @ camera > -1e-6
        shade = 0.45 + 0.5 * np.maximum(0, normals @ light)
        role = records[r["part"]]["role"]
        base = np.array((203, 56, 123) if role == "fastener" else (56, 119, 150))
        if role == "coupon":
            base = np.array((71, 141, 119))
        image = Image.new("RGB", (240, 170), "white")
        draw = ImageDraw.Draw(image)
        for i in np.argsort(centered.mean(axis=1) @ camera):
            if visible[i]:
                colour = tuple(int(v) for v in np.minimum(255, base * shade[i]))
                draw.polygon([tuple(p) for p in xy[i]], fill=colour)
        path = TMP / (r["id"] + ".png")
        image.save(path)
        r["preview"] = path
        result.append(
            {
                "id": r["id"],
                "mesh_sha256": sha(SOURCE / r["3mf_alternative"]),
                "facets": len(triangles),
                "preview_sha256": sha(path),
                "bed_mm": r["bed_mm"],
            }
        )
    write(
        RELEASE / "preview-evidence.json",
        {
            "status": "PASS",
            "kind": "actual mesh orthographic previews; not same scale",
            "designs": result,
        },
    )


def booklet(rows, joints, native):
    from build_plastic_delivery import connector_drawing
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfgen import canvas
    from reportlab.platypus import Paragraph

    W, H = A4
    M = 42
    WIDTH = W - 2 * M
    blue = colors.HexColor("#173b54")
    teal = colors.HexColor("#087f8c")
    grey = colors.HexColor("#5c7281")
    pale = colors.HexColor("#eef4f7")
    catalog_pages = math.ceil(len(rows) / 16)
    joint_pages = math.ceil(len(joints) / 25)
    total = 7 + catalog_pages + joint_pages
    PDF.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(PDF), pagesize=A4, pageCompression=1)
    c.setTitle("Aviation Institute - V3 Print Quantities and Assembly")
    c.setAuthor("AeroWorkbench")
    byname = {r["part"]: r for r in rows}
    pages = []
    page_no = 0
    y = 0

    def page(title, subtitle="", key=None, level=0):
        nonlocal page_no, y
        if page_no:
            c.showPage()
        page_no += 1
        pages.append(title)
        c.setFillColor(teal)
        c.setFont("Helvetica-Bold", 8)
        c.drawString(M, H - 32, "AEROWORKBENCH  /  AVIATION INSTITUTE")
        c.setFillColor(grey)
        c.setFont("Helvetica", 7.5)
        c.drawRightString(W - M, H - 32, "GEOMETRY V3  |  SUPPLIER ISSUE 01")
        c.setStrokeColor(colors.HexColor("#c9d9e2"))
        c.line(M, H - 43, W - M, H - 43)
        c.setFillColor(blue)
        c.setFont("Helvetica-Bold", 21)
        c.drawString(M, H - 77, title)
        y = H - 100
        if subtitle:
            paragraph(subtitle, size=8.5, colour=grey, after=12)
        c.setStrokeColor(colors.HexColor("#c9d9e2"))
        c.line(M, 39, W - M, 39)
        c.setFillColor(grey)
        c.setFont("Helvetica", 7)
        c.drawString(
            M,
            25,
            "725.5 mm model | 100% mm | Printed plain bearings | Hand-turned prototype",
        )
        c.drawRightString(W - M, 25, f"{page_no:02d} / {total:02d}")
        if key:
            c.bookmarkPage(key)
            c.addOutlineEntry(title, key, level=level)

    def paragraph(text, size=9.5, colour=blue, after=9, leading=None, x=M, width=WIDTH):
        nonlocal y
        style = ParagraphStyle(
            "p",
            fontName="Helvetica",
            fontSize=size,
            leading=leading or size * 1.4,
            textColor=colour,
        )
        p = Paragraph(text, style)
        _, h = p.wrap(width, H)
        assert y - h >= 51, (page_no, text[:60], y, h)
        p.drawOn(c, x, y - h)
        y -= h + after

    def heading(text):
        paragraph(text, size=12, colour=teal, leading=16, after=7)

    def step(number, title, text):
        heading(f"{number:02d}  {title}")
        paragraph(text)

    def bag(name):
        return byname[name]["id"]

    def label(name, qty=None):
        return f"{bag(name)} {escape(name)}" + (f" x {qty}" if qty is not None else "")

    def grid(headers, data, widths, row_h=25, fontsize=8):
        nonlocal y
        assert abs(sum(widths) - WIDTH) < 1

        def cell(text, x, top, width, height, bold=False):
            p = Paragraph(
                escape(str(text)),
                ParagraphStyle(
                    "cell",
                    fontName="Helvetica-Bold" if bold else "Helvetica",
                    fontSize=fontsize,
                    leading=fontsize * 1.25,
                    textColor=blue,
                ),
            )
            _, h = p.wrap(width - 10, height)
            assert h <= height - 5, (page_no, text, h, height)
            p.drawOn(c, x + 5, top - (height + h) / 2)

        x = M
        c.setFillColor(colors.HexColor("#dceaf0"))
        c.rect(M, y - row_h, WIDTH, row_h, fill=1, stroke=0)
        for head, w in zip(headers, widths):
            cell(head, x, y, w, row_h, True)
            x += w
        y -= row_h
        for i, row in enumerate(data):
            assert y - row_h >= 51, (page_no, "table overflow")
            if i % 2 == 0:
                c.setFillColor(pale)
                c.rect(M, y - row_h, WIDTH, row_h, fill=1, stroke=0)
            x = M
            for value, w in zip(row, widths):
                cell(value, x, y, w, row_h)
                x += w
            y -= row_h
        y -= 12

    page(
        "Print quantities & assembly",
        "ALL-PLASTIC AXIAL TEACHING ENGINE  /  725.5 mm OVERALL  /  240 mm FAN",
        "start",
    )
    paragraph(
        "<b>One complete kit. Every blade, connector and case quarter is a separate printed piece.</b>",
        size=13,
        leading=18,
        after=15,
    )
    grid(
        ["ASSEMBLY", "UNIQUE DESIGNS", "FIT COUPONS", "FINAL SHIPMENT"],
        [["780 pieces", "138 designs", "21 pieces", "801 printed pieces"]],
        [WIDTH / 4] * 4,
        38,
        10,
    )
    paragraph(
        "<b>Overall assembled size:</b> 725.5 x 278.4 x 284.2 mm, including stands and the rear handwheel. Fan diameter: 240 mm. All supplied files are at final model size. Keep the supplied 100% millimetre scale."
    )
    # A section diagram from the actual nominal station/radius data.
    top = y
    mid = top - 90
    x0 = 46.875729360388256
    length = 725.5062779559812

    def sx(x):
        return M + 12 + (x - x0) / length * (WIDTH - 24)

    sy = 0.60
    c.setStrokeColor(colors.HexColor("#bbccd7"))
    c.line(M, mid, W - M, mid)
    sections = native["definition"]["sections"]
    for s in sections:
        colour = (
            colors.HexColor("#2877a5")
            if s["role"] in ("fan", "lpc", "hpc")
            else colors.HexColor("#c47d34")
        )
        c.setStrokeColor(colour)
        c.setLineWidth(2)
        for sign in (-1, 1):
            c.line(
                sx(s["x_mm"]),
                mid + sign * s["hub_mm"] * sy,
                sx(s["x_mm"]),
                mid + sign * s["tip_mm"] * sy,
            )
    for group in (sections[1:14], sections[14:]):
        for sign in (-1, 1):
            for radius in ("hub_mm", "tip_mm"):
                path = c.beginPath()
                path.moveTo(sx(group[0]["x_mm"]), mid + sign * group[0][radius] * sy)
                for s in group[1:]:
                    path.lineTo(sx(s["x_mm"]), mid + sign * s[radius] * sy)
                c.setStrokeColor(grey)
                c.setLineWidth(0.8)
                c.drawPath(path)
    for text, x in [
        ("FAN", 105),
        ("4 LPC", 190),
        ("9 HPC", 340),
        ("COMBUSTOR", 475),
        ("HPT", 540),
        ("4 LPT", 620),
        ("TAIL", 741),
    ]:
        c.setFont("Helvetica-Bold", 7)
        c.setFillColor(blue)
        c.drawCentredString(sx(x), mid - 85, text)
    c.setLineWidth(0.6)
    c.setStrokeColor(grey)
    c.line(M + 12, mid - 102, W - M - 12, mid - 102)
    c.setFont("Helvetica", 8)
    c.drawCentredString(W / 2, mid - 116, "725.5 mm overall assembly length")
    y = mid - 134
    paragraph(
        "Schematic section derived from model stations; it is not a pressure plot. The compressor annulus narrows and the turbine annulus widens.",
        size=8,
        colour=grey,
    )
    heading("What to send")
    paragraph(
        "Send <b>Aviation-Institute-PRINT-PACK-v3.zip</b>. This booklet is also inside the ZIP. PRINT_ORDER.csv is the line-by-line quantity authority; its P-numbers match the file and bag names throughout this guide."
    )
    paragraph(
        "<b>Print Stage A first: 73 pieces.</b> After measured fit approval, print 728 more and reuse the 52 accepted production samples. No metal screws, nuts, inserts, adhesive or purchased ball bearings are specified for this hand-turned prototype."
    )
    paragraph(
        "Use the bookmarks for assembly, illustrated catalogue and the 170-joint pin/keeper register. Physical assembly, retention, friction, wear and stability remain untested.",
        size=8.5,
        colour=grey,
    )

    page(
        "Instructions to the printer",
        "PRINT ONE FORMAT PER DESIGN - STL AND 3MF ARE ALTERNATIVES",
        "printer",
    )
    grid(
        ["Print stage", "Production pieces", "Fit coupons", "Total"],
        [
            ["A - first", 52, 21, 73],
            ["B - after approval", 728, 0, 728],
            ["Final delivered kit", 780, 21, 801],
        ],
        [180, 120, 110, WIDTH - 410],
        32,
        9,
    )
    step(
        1,
        "Use the supplied files at 100%",
        "Coordinates are millimetres. Each mesh is one piece. A filename ending QTY-036 means 36 copies, not one preassembled plate. Print either the STL or its 3MF alternative, never both. Do not use a slicer's fit-to-bed scaling.",
    )
    step(
        2,
        "Quote and inspect the process",
        "Starting assumptions: PETG FDM, 0.4 mm nozzle, 0.2 mm layers, and a 220 x 220 x 250 mm build volume. Use solid pins, keeper keys, shafts, blade roots and collars; at least four walls elsewhere where geometry permits. These are prototype assumptions, not a validated printer profile.",
    )
    step(
        3,
        "Keep the validated orientation",
        "The supplied files are bed-oriented. Pins and shaft lengths lie in the bed plane; keeper keys lie flat. Inspect supports, bridges, blade overhangs, thin retaining rings, socket access and support removal in the actual slicer. Ask before changing an orientation that controls fit or strength.",
    )
    step(
        4,
        "Approve first articles",
        "Stage A uses 45 designs and contains 52 reusable production pieces plus all 21 fit coupons. Its exact per-design quantities are in the FIRST A column and PRINT_ORDER.csv. Return measured fit results and photographs before Stage B approval. Do not scale one mating piece to fix an interface.",
    )
    step(
        5,
        "Bag separately",
        "Label every bag with its P-number, part name and quantity. Keep keeper trial coupons separate from production Keeper4 and Keeper6. No preassembly, glue, hardware substitution or motor is requested. Stage A production pieces count toward the final 780-piece assembly; do not print them twice.",
    )
    paragraph(
        "Preview colours identify categories; separate filament colours are not required. The catalogue shows mesh bed envelopes, not measured printed dimensions. PRINT_ORDER.csv, ENGINE_JOINTS.csv and FIT_CHECKS.csv are supplied alongside this PDF.",
        size=8.5,
        colour=grey,
    )

    page(
        "Assembly 1 - identify and lock",
        "FRONT = FAN / SPINNER. AFT = REAR HANDWHEEL / NOZZLE.",
        "assembly",
    )
    step(
        1,
        "Sort and dry-fit",
        "Keep bags labelled. Separate the 21 fit coupons from production parts. Approve blade roots, pin bores, keeper seating, shaft couplings, HP collar, spinner and one closed cradle before building the full model. Remove support scars gently; a forced fit is not an acceptable substitute for clearance.",
    )
    heading("How every printed pin is retained")
    drawing = connector_drawing()
    drawing.drawOn(c, M, y - 185)
    y -= 200
    paragraph(
        "Push the headed pin through the aligned bores. Slide the matching tapered keeper across the pin's cross-slot until it seats and resists a gentle hand pull. To disassemble, remove the keeper first and then withdraw the pin. Do not hammer the key or glue the joint."
    )
    paragraph(
        "The drawing is schematic. Pin4 and Keeper4 are the nominal 4 mm family; Pin6 and Keeper6 are the 6 mm family. A Pin*-Grip-* name states the nominal grip span, not its overall pin length. Use the exact P-number in the joint register.",
        size=8.5,
        colour=grey,
    )
    step(
        2,
        "Prepare each rotor separately",
        "Use the rotor recipe on the next page. Slide the matching individual blades into that disc's axial root slots. Fit both retaining rings, align their three holes, then insert the three small pins <b>from the aft side</b> and fit three Keeper4 keys. Check every blade is captured without distorting the rings.",
    )
    paragraph(
        "The 19 rotors use 252 blades, 19 discs, 38 retaining rings, 57 pins and 57 keeper keys: 423 pieces in these rotor subassemblies. They are already included in the 780-piece total."
    )

    page(
        "Assembly 2 - all 19 rotors",
        "INTAKE-TO-TAIL ORDER. EACH ENTRY GIVES BAG NUMBER x QUANTITY.",
        "rotors",
        1,
    )
    rotor_data = []
    for s in native["definition"]["sections"]:
        name = s["name"]
        rotor_joint = next(j for j in joints if j["joint_id"] == name + "-retention-01")
        rotor_data.append(
            [
                name,
                rotor_joint["connected_spool"].upper(),
                f"{bag(name + '-blade')} x {byname[name + '-blade']['assembly_qty']}",
                f"{bag(name + '-disk')} x 1",
                f"{bag(name + '-retainer')} x 2",
                f"{rotor_joint['pin_bag']} x 3",
                f"{rotor_joint['keeper_bag']} x 3",
                f"{bag(name + '-stator-quarter')} x 4" if name != "Fan" else "None",
            ]
        )
    grid(
        ["Stage", "Spool", "Blades", "Disc", "Rings", "Pins", "Keys", "Stator*"],
        rotor_data,
        [48, 35, 74, 62, 62, 65, 65, WIDTH - 411],
        25,
        8,
    )
    paragraph(
        "* Stator quarters are stationary parts installed around the train later. They are not attached to a rotating disc. The Fan row has no separate fan-stator bag in this design.",
        size=8.5,
        colour=grey,
    )
    paragraph(
        "The combustor sits between HPC9 and HPT1. Keep all stage labels in order; compressor and turbine blades are not interchangeable. Do not assign equal spacing by eye: use the matching keyed shaft seats and case grooves."
    )
    paragraph(
        "<b>LP spool:</b> Fan, LPC1-LPC4 and LPT1-LPT4. <b>HP spool:</b> HPC1-HPC9 and HPT1. Both spools turn independently; stators, cases and supports remain fixed."
    )

    page(
        "Assembly 3 - shafts and frames",
        "ASSEMBLE THE TRAIN PROGRESSIVELY WHILE ENDS AND QUARTERS ARE OPEN.",
        "shafts",
        1,
    )
    heading("Shaft section map")
    sh = native["shaft_data"]
    left = min(sh["lp_boundaries"])
    right = max(sh["lp_boundaries"])

    def bx(x):
        return M + 8 + (x - left) / (right - left) * (WIDTH - 16)

    for label_text, key, colour, offset in [
        ("LP inner shaft", "lp_boundaries", teal, 0),
        ("HP hollow shaft", "hp_boundaries", colors.HexColor("#bd7736"), -65),
    ]:
        yy = y - 26 + offset
        c.setFillColor(blue)
        c.setFont("Helvetica-Bold", 8)
        c.drawString(M, yy + 17, label_text)
        for i, (a, b) in enumerate(zip(sh[key], sh[key][1:]), 1):
            c.setFillColor(colour)
            c.roundRect(bx(a), yy - 9, bx(b) - bx(a) - 2, 16, 2, fill=1, stroke=0)
            name = ("LP" if key.startswith("lp") else "HP") + f"-shaft-section-{i:02d}"
            c.setFillColor(blue)
            c.setFont("Helvetica", 8)
            c.drawCentredString((bx(a) + bx(b)) / 2, yy - 24, bag(name))
    y -= 145
    paragraph(
        "Segments shown separated vertically for identification; the actual LP and HP shafts are concentric. Section 01 is forward. LP section 04 includes the rear handwheel and sleeve.",
        size=8.5,
        colour=grey,
    )
    step(
        3,
        "Dry-stack shafts and rotor groups",
        "Start with the numbered LP and HP sections, matching the D-shaped couplings. Fit rotor groups progressively from the open shaft ends before closing the bearing/end-stop stack. Do not attempt to force a completed coupling through an already closed support bore. The shaft sections have no extra screw joints.",
    )
    step(
        4,
        "Place stationary quarters and rear frames",
        "Install the four quarters of each labelled stationary row in the sequence on the rotor page. Their outer keys locate in the matching case grooves. Fit "
        + label("HP-rear-bearing-quarter", 4)
        + " and "
        + label("LP-tail-bearing-quarter", 4)
        + ". Close these around the train after checking the rotor stack.",
    )
    step(
        5,
        "Capture the HP groove",
        "Place "
        + label("HP-capture-collar-upper")
        + " and "
        + label("HP-capture-collar-lower")
        + " around the rear HP shaft groove. Close the two ear joints with the HP-collar entries in the joint register. Verify axial capture, endfloat and clearance to neighbouring fixed rows by hand.",
    )
    step(
        6,
        "Fit the spinner",
        "Fit "
        + label("Spinner-removable")
        + " to the front LP shaft and install the Spinner pin/keeper pair listed in the register. The rear handwheel is integral with LP section 04 and needs no grub screw.",
    )
    paragraph(
        "These are nominal assembly steps, not a proven insertion/contact sweep. Physical D-coupling fit, shaft capture, runout and low-friction hand turning must be established on the prototype.",
        size=8.5,
        colour=grey,
    )

    page(
        "Assembly 4 - cases and supports",
        "KEEP ACCESS TO THE LINER AND TAIL-SIDE KEEPERS UNTIL THEIR JOINTS ARE CLOSED.",
        "cases",
        1,
    )
    step(
        7,
        "Fit the inner combustor and supports",
        "Install "
        + label("CombustorInner-quarter", 4)
        + " and its eight radial Combustor-spoke pin/keeper pairs before closing the outer case. The LPC-front-support register entries specify four small pins and keys. Check access before closing the surrounding quarter.",
    )
    step(
        8,
        "Close the split case modules",
        "Use four quarters per module. Front-to-tail references: "
        + "; ".join(
            label(n)
            for n in [
                "FanCase-quarter",
                "Bypass-quarter",
                "LPCCase-quarter",
                "HPCCase-quarter",
                "CombustorOuter-quarter",
                "TurbineCase-quarter",
            ]
        )
        + ". Match the named grooves and axial flanges. Use the exact seam and flange pin bags in the register; their grip lengths differ.",
    )
    step(
        9,
        "Close the exhaust and nozzle",
        "Fit "
        + label("ExhaustCone-quarter", 4)
        + " and "
        + label("CoreNozzle-quarter", 4)
        + ". Align turbine aft flange, exhaust-cone spokes and nozzle front flange; close the four Turbine-exhaust-nozzle joints with their longer pins. For all ExhaustCone/CoreNozzle seam keys, insert from the tail side with the grip tabs toward the tail.",
    )
    step(
        10,
        "Close both printed cradles",
        "Seat the engine in "
        + label("Front-display-stand")
        + " and "
        + label("Rear-display-stand")
        + ". Add each stand's A and B strap halves: "
        + ", ".join(
            label(n)
            for n in [
                "Front-display-strap-A",
                "Front-display-strap-B",
                "Rear-display-strap-A",
                "Rear-display-strap-B",
            ]
        )
        + ". Each stand has two bottom lap locks plus one top lap lock: three pin/keeper pairs. No baseboard fasteners are specified.",
    )
    heading("Before final closure")
    paragraph(
        "Check that stator keys sit in their grooves, blade retainers are flat, every pin has the correct keeper, and both shafts turn independently without a stationary part following them. Preserve access to keys intended for later disassembly."
    )
    paragraph(
        "The expanding turbine gas passage and the final converging nozzle have different roles. Do not reverse a case module to make a flange appear to fit.",
        size=8.5,
        colour=grey,
    )

    page(
        "Assembly 5 - prototype acceptance",
        "HAND TURNING ONLY. DIGITAL ANIMATION IS SEPARATE FROM PHYSICAL OPERATION.",
        "acceptance",
        1,
    )
    step(
        11,
        "Check both spools slowly by hand",
        "Turn the rear LP handwheel gently, then inspect independent HP movement. Check for rubbing, binding, excessive endfloat/runout, a moving case, loosening keys and unstable stands. Stop and correct the interface that causes a problem before demonstrating the model.",
    )
    grid(
        ["Interface", "What to record in FIT_CHECKS.csv"],
        [
            [
                "Blade roots and retainers",
                "Fit on Fan, HPC1 and HPT1 samples; full capture, ring seating and nearby fixed-row clearance.",
            ],
            [
                "4 mm / 6 mm pins",
                "Actual bore and shank measurements; insertion/extraction and visible cracking.",
            ],
            [
                "Keeper keys",
                "Accepted taper trial, seated depth, gentle pull-out result and repeated removal.",
            ],
            [
                "Shafts and printed plain bearings",
                "LP/HP fit, independent hand turning, friction, axial capture and runout.",
            ],
            [
                "Collar / spinner / cradle",
                "Groove and cross-pin capture; all three cradle locks; stability on a flat surface.",
            ],
            [
                "Completed assembly",
                "No loose pieces, unintended rubbing or shaft coupling separation after repeated hand turns.",
            ],
        ],
        [145, WIDTH - 145],
        55,
        8.5,
    )
    paragraph(
        "<b>Purchased hardware:</b> none in this revision. The design uses printed plain-bearing surfaces, not ball-bearing cartridges. Their fit, friction, strength, wear and service life have not been physically qualified."
    )
    paragraph(
        "<b>Digital controls:</b> the FreeCAD project exposes 780 selectable pieces. Exploded view reveals every piece, including magenta pins and keys. Reassemble restores the cutaway. Motion previews connected LP/HP spools or one selected part around X/Y/Z. On-screen motion and qualitative air paths are teaching previews; they do not validate a powered physical model."
    )
    paragraph(
        "<b>Revision boundary:</b> unchanged accepted V3 geometry, source SHA-256 "
        + GEOMETRY_SHA
        + ". This issue adds the illustrated inventory and joint register. Native solids, mesh topology/units and nominal static collision checks passed; physical assembly and continuous insertion/rotation sweeps remain untested.",
        size=8,
        colour=grey,
    )

    for start in range(0, len(rows), 16):
        subset = rows[start : start + 16]
        page(
            "Illustrated parts catalogue",
            f"{subset[0]['id']} - {subset[-1]['id']}  /  MODEL + FIT = FINAL QUANTITY; FIRST A + LATER B = THE SAME TOTAL.",
            "catalogue" if start == 0 else None,
        )
        paragraph(
            "One actual-mesh preview per design, fitted to its cell (not a common scale). Bed envelopes are mesh X x Y x Z in mm. P-number and part name match both file formats.",
            size=8,
            colour=grey,
            after=9,
        )
        widths = [30, 55, 240, 48, 38, 50, WIDTH - 461]
        c.setFillColor(colors.HexColor("#dceaf0"))
        c.rect(M, y - 25, WIDTH, 25, fill=1, stroke=0)
        x = M
        for head, w in zip(
            [
                "BAG",
                "PREVIEW",
                "PART / BED ENVELOPE (mm)",
                "MODEL",
                "FIT",
                "FIRST A",
                "LATER B",
            ],
            widths,
        ):
            c.setFont("Helvetica-Bold", 7)
            c.setFillColor(blue)
            c.drawString(x + 4, y - 15, head)
            x += w
        y -= 25
        for i, r in enumerate(subset):
            h = 38
            assert y - h >= 51
            if i % 2 == 0:
                c.setFillColor(pale)
                c.rect(M, y - h, WIDTH, h, fill=1, stroke=0)
            c.setFillColor(blue)
            c.setFont("Helvetica-Bold", 8)
            c.drawString(M + 3, y - 22, r["id"])
            c.drawImage(
                str(r["preview"]),
                M + 32,
                y - 36,
                width=50,
                height=35.4,
                preserveAspectRatio=True,
                anchor="c",
            )
            x = M + 85
            style = ParagraphStyle(
                "name",
                fontName="Helvetica-Bold",
                fontSize=8,
                leading=10,
                textColor=blue,
            )
            p = Paragraph(escape(r["part"]), style)
            _, htext = p.wrap(230, 26)
            assert htext <= 20
            p.drawOn(c, x + 4, y - 5 - htext)
            c.setFont("Helvetica", 7)
            c.setFillColor(grey)
            c.drawString(x + 4, y - 31, " x ".join(f"{v:.1f}" for v in r["bed_mm"]))
            x = M + sum(widths[:3])
            for key, w in zip(
                [
                    "assembly_qty",
                    "coupon_qty",
                    "stage_A_first",
                    "stage_B_after_approval",
                ],
                widths[3:],
            ):
                c.setFillColor(blue)
                c.setFont("Helvetica-Bold", 9)
                c.drawCentredString(x + w / 2, y - 23, str(r[key]) if r[key] else "-")
                x += w
            y -= 38

    for start in range(0, len(joints), 25):
        subset = joints[start : start + 25]
        page(
            "Pin and keeper joint register",
            f"JOINTS {start + 1}-{start + len(subset)} OF 170  /  ONE PIN + ONE KEEPER AT EACH JOINT.",
            "joints" if start == 0 else None,
        )
        paragraph(
            "Use the exact pin bag shown. LP/HP follows that spool; FIXED stays stationary. Target P-numbers identify the joined designs. Each case or stator bag can contain several repeated quarters.",
            size=8,
            colour=grey,
            after=10,
        )
        table = []
        for j in subset:
            targets = " / ".join(
                bag(n.strip()) for n in j["connected_parts"].split("|")
            )
            note = " | tail-side key" if "tail" in j["keeper_insertion"].lower() else ""
            table.append(
                [
                    j["joint_id"] + note,
                    j["pin_bag"],
                    j["keeper_bag"],
                    j["connected_spool"].upper(),
                    targets,
                ]
            )
        grid(
            ["JOINT ID", "PIN BAG", "KEY BAG", "MOVES", "TARGET BAGS"],
            table,
            [235, 62, 62, 48, WIDTH - 407],
            23,
            7.4,
        )
        paragraph(
            "ExhaustCone/CoreNozzle seam keepers enter from the tail side, tabs facing tail. The CSV carries the same joint IDs and full part names. This is a nominal connection map, not a validated insertion sweep.",
            size=7.5,
            colour=grey,
        )
    assert page_no == total, (page_no, total)
    c.save()
    write(
        RELEASE / "booklet-content.json",
        dict(
            status="PASS",
            pdf=str(PDF.relative_to(ROOT)),
            pages=pages,
            page_count=total,
            all138_catalogue_ids=[r["id"] for r in rows],
            all170_joint_ids=[j["joint_id"] for j in joints],
            totals=dict(assembly=780, coupons=21, ship=801, stage_A=73, stage_B=728),
            geometry_sha256=GEOMETRY_SHA,
            physical_fit="PENDING",
        ),
    )


def build():
    rows, joints, manifest, native = inputs()
    RELEASE.mkdir(parents=True, exist_ok=True)
    if not OUT.exists():
        shutil.copytree(
            SOURCE, OUT, ignore=shutil.ignore_patterns("*.pdf", "SHA256SUMS.txt")
        )
    previews(rows, native)
    booklet(rows, joints, native)
    return {
        "status": "PDF_READY_FOR_RENDER_REVIEW",
        "pdf": str(PDF),
        "designs": len(rows),
        "joints": len(joints),
    }


def finalize():
    rows, joints, manifest, native = inputs()
    review = json.loads((RELEASE / "pdf-review.json").read_text())
    assert review["status"] == "PASS" and review["sha256"] == sha(PDF)
    shutil.copy2(PDF, OUT / PDF.name)
    (OUT / "00_START_HERE.txt").write_text(
        "AVIATION INSTITUTE - ALL-PLASTIC AXIAL TRAINER V3\n"
        "725.5 mm overall length, 240 mm fan. Print at100% millimetres.\n"
        "Read Aviation-Institute-Print-and-Assembly-v3.pdf for illustrated quantities and assembly.\n"
        "PRINT_ORDER.csv is the quantity authority. Every P-number matches a named bag and file.\n"
        "138 designs;780 assembly pieces+21 fit coupons=801 printed pieces.\n"
        "STL and3MF are alternatives: print only ONE format per design.\n"
        "Stage A FIRST:73 pieces=52 reusable production pieces+21 coupons.\n"
        "Stage B ONLY AFTER SAMPLE APPROVAL:728 remaining pieces.\n"
        "Keep labelled bags separate. No preassembly, glue, metal hardware or purchased bearings.\n"
        "Hand-turned prototype; physical fit/retention/friction/wear remain untested.\n"
    )
    manifest.update(
        supplier_issue="illustrated-inventory-01",
        geometry_revision="axial-all-plastic-v3",
        geometry_unchanged=True,
        overall_length_mm=725.5062779559812,
        assembly_pdf=PDF.name,
        pdf_sha256=sha(PDF),
    )
    write(OUT / "package-manifest.json", manifest)
    for r, checks in zip(rows, manifest["meshes"]):
        assert sha(OUT / r["stl_file"]) == checks["stl_sha256"]
        assert sha(OUT / r["3mf_alternative"]) == checks["3mf_sha256"]
    files = sorted(
        p for p in OUT.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt"
    )
    assert sum(p.suffix == ".stl" for p in files) == 138
    assert sum(p.suffix == ".3mf" for p in files) == 138
    assert sum(p.suffix == ".pdf" for p in files) == 1
    for p in files:
        if p.suffix in (".txt", ".csv", ".json"):
            assert "/Users/" not in p.read_text()
    sums = OUT / "SHA256SUMS.txt"
    sums.write_text(
        "".join(f"{sha(p)}  {p.relative_to(OUT).as_posix()}\n" for p in files)
    )
    files.append(sums)
    assert not ARCHIVE.exists(), "Preserve an existing finalized delivery"
    with ZipFile(ARCHIVE, "w", ZIP_DEFLATED, compresslevel=6) as archive:
        for p in files:
            archive.write(p, str(Path(OUT.name) / p.relative_to(OUT)))
    with ZipFile(ARCHIVE) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == len(files)
        for name in archive.namelist():
            assert not name.startswith("/") and ".." not in Path(name).parts
            assert hashlib.sha256(archive.read(name)).hexdigest() == sha(
                OUT / Path(name).relative_to(OUT.name)
            )
    desktop = Path.home() / "Desktop"
    for p in (ARCHIVE, PDF):
        target = desktop / p.name
        if target.exists():
            assert sha(target) == sha(p)
        else:
            shutil.copy2(p, target)
        assert sha(target) == sha(p)
    report = dict(
        status="PASS",
        kind="local supplier package; no upload/order/printing",
        archive=str(ARCHIVE.relative_to(ROOT)),
        archive_sha256=sha(ARCHIVE),
        pdf=str(PDF.relative_to(ROOT)),
        pdf_sha256=sha(PDF),
        archive_entries=len(files),
        unchanged_mesh_files=276,
        designs=138,
        assembly_pieces=780,
        fit_coupons=21,
        final_shipment=801,
        stage_A=73,
        stage_B=728,
        geometry_unchanged=True,
        old_archive_unchanged=True,
        desktop_copies_match=True,
        physical_fit="PENDING",
    )
    write(RELEASE / "delivery-checks.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("build", "finalize"))
    args = parser.parse_args()
    print(json.dumps(build() if args.phase == "build" else finalize()))
