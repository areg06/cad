#!/usr/bin/env python3
# ruff: noqa: E501 -- Typeset prose is wrapped by ReportLab.
"""Illustrate and package only the checked print-variant artifacts."""

import argparse
import csv
import hashlib
import json
import resource
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.domain.export_validation import check_mesh, parse_mesh  # noqa: E402

KIT = ROOT / "projects/two-stage-gearbox/print-kit-v1"
PLAN = json.loads((KIT / "layout.json").read_text())
DESIGNS = {d["id"]: d for d in PLAN["designs"]}
PRELIMINARY = False
SCAN = None


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def csv_write(name, fields, rows):
    with (KIT / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def interference_evidence(prefixes):
    """Accept only completed native cases, with exact current pair coverage."""
    pairs = json.loads((KIT / "checks/interference-pairs.json").read_text())
    completed, native = {}, []
    reports = sorted(
        {
            f
            for prefix in prefixes.split(",")
            for f in (KIT / "evidence").glob(prefix + "-*/result.json")
        }
    )
    for f in reports:
        r = json.loads(f.read_text())
        if r["status"] != "PASS":
            continue
        assert r.get("layout_sha256") == digest(KIT / "layout.json"), (
            f"Stale or unrecorded layout inputs: {f}"
        )
        for name, value in r.get("brep_sha256", {}).items():
            assert value == digest(KIT / "brep" / (name + ".brep")), (
                f"Stale solid inputs: {f}"
            )
        m = json.loads((f.parent / "interference-monitor.json").read_text())
        assert m["status"] == "PASS" and m["owned_process_and_group_absent"]
        for row in r["rows"]:
            completed[tuple(row["pair"])] = row
        native.append(str(f.relative_to(KIT)))
    assert set(completed).issubset(set(tuple(p) for p in pairs))
    maximum = max((r["common_mm3"] for r in completed.values()), default=0)
    assert maximum < 1e-3
    return dict(
        complete=len(completed) == len(pairs),
        total=len(pairs),
        checked=len(completed),
        remaining=len(pairs) - len(completed),
        maximum=maximum,
        reports=native,
    )


def tables():
    rows = []
    for name, d in sorted(DESIGNS.items()):
        c = json.loads((KIT / "checks" / (name + ".json")).read_text())
        rows.append(
            dict(
                part=name,
                kind=d["kind"],
                quantity=d["quantity"],
                first_batch=d["first_batch"],
                remaining=d["quantity"] - d["first_batch"],
                x_mm=round(c["bed_dimensions_mm"][0], 3),
                y_mm=round(c["bed_dimensions_mm"][1], 3),
                z_mm=round(c["bed_dimensions_mm"][2], 3),
                stl="stl/" + name + ".stl",
                three_mf="3mf/" + name + ".3mf",
                role="fit coupon" if d.get("coupon") else "assembly",
            )
        )
    fields = list(rows[0])
    csv_write("BOM-all.csv", fields, rows)
    csv_write(
        "BOM-first-batch.csv",
        fields,
        [dict(r, quantity=r["first_batch"]) for r in rows if r["first_batch"]],
    )
    csv_write(
        "BOM-after-fit-approval.csv",
        fields + ["release_status"],
        [
            dict(
                r,
                quantity=r["remaining"],
                release_status=(
                    "HOLD: native whole-kit collision scan incomplete"
                    if PRELIMINARY
                    else "After physical fit approval"
                ),
            )
            for r in rows
            if r["remaining"]
        ],
    )
    joints = []
    for j in PLAN["joints"]:
        joints.append(
            dict(
                joint=j["id"],
                pin=j["pin"],
                keeper=j["keeper"],
                grip_mm=j["grip"],
                **{
                    f"{label}_{a}": round(j[key][i], 6)
                    for label, key in (
                        ("origin", "origin"),
                        ("axis", "axis"),
                        ("transverse", "transverse"),
                    )
                    for i, a in enumerate("xyz")
                },
            )
        )
    csv_write("Joint-register.csv", list(joints[0]), joints)
    return rows


def render():
    import numpy as np
    import render_gearbox_views as r

    r.PROJECT = KIT
    (KIT / "views").mkdir(exist_ok=True)
    cache = {}

    def proto(name):
        if name not in cache:
            c = json.loads((KIT / "checks" / (name + ".json")).read_text())
            triangles = np.array(
                parse_mesh((KIT / "stl" / (name + ".stl")).read_bytes(), "stl")
            )
            pts = triangles.reshape((-1, 3))
            q = c["canonical_to_bed"]["quaternion"]
            x, y, z, w = q
            m = np.array(
                [
                    [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                    [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                    [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
                ]
            )
            pts = (pts - np.array(c["canonical_to_bed"]["origin"])) @ m
            cache[name] = (pts, np.arange(len(pts)).reshape((-1, 3)))
        return cache[name]

    def record(inst, offset=(0, 0, 0)):
        pts, faces = proto(inst["part"])
        pts = (
            pts @ np.array(inst["frame"]) + np.array(inst["origin"]) + np.array(offset)
        )
        return dict(name=inst["id"], points=pts, faces=faces)

    def color(name):
        if name.startswith("G"):
            return np.array([220, 161, 67])
        if name.startswith("S") and (
            "SPACER" in name or name in ("S1", "S2-L", "S2-U", "S3")
        ):
            return np.array([73, 124, 168])
        if "bush" in name:
            return np.array([89, 169, 132])
        if "pin" in name or "keeper" in name or "key" in name:
            return np.array([191, 90, 88])
        if "cradle" in name or "carrier" in name:
            return np.array([137, 112, 176])
        return np.array([153, 171, 179])

    r.color = color
    common = dict(
        subtitle="FULL-SIZE PRINTED DEMONSTRATOR  |  Dimensions in mm",
        footer="Printed bushings + removable printed connectors  |  Hand turned  |  Reduction 16.226044:1",
        caption="Actual checked print meshes, orthographic projection. Colours identify groups; scale to fit.",
    )
    records = [
        record(i)
        for i in PLAN["instances"]
        if not i["id"].startswith(("FRONT", "TOP", "RIGHT"))
    ]
    r.render(
        records,
        "01-print-cutaway.png",
        "PRINT KIT  |  Front, top and right panels removed",
        (1, -1, 1.1),
        note="Preliminary printed ",
        **common,
    )
    wheels = []
    for i in PLAN["instances"]:
        name = i["id"]
        if not name.startswith(
            ("G2-Q", "G4-Q", "G2-hub", "G4-hub", "G2-cap", "G4-cap")
        ):
            continue
        off = np.array((200 if name.startswith("G2") else 430, 0, 0), dtype=float)
        if "-Q" in name:
            n = int(name[-1]) - 1
            theta = np.radians(45 + n * 90)
            off += np.array([35 * np.cos(theta), 35 * np.sin(theta), 0])
        if name.endswith("hub"):
            off += np.array([0, 0, -120])
        if name.endswith("cap"):
            off += np.array([0, 0, 110])
        wheels.append(record(i, off))
    r.render(
        wheels,
        "02-split-wheels.png",
        "SPLIT WHEELS  |  Four sectors, keyed hub and retaining cap",
        (0.4, -1, 1.5),
        note="Exploded illustration; ",
        **common,
    )
    items = []
    for n, name in enumerate(
        (
            "POD-30",
            "POD-30-HALF",
            "BUSH-30",
            "CAP-30",
            "PIN-L6-40",
            "KEEPER-L6",
            "KEY-BUTTERFLY",
            "BRACKET-L30",
            "STRAP-40",
        )
    ):
        pts, faces = proto(name)
        lo = pts.min(axis=0)
        pts = pts - lo + np.array((n % 3 * 175, n // 3 * 150, 0))
        items.append(dict(name=name, points=pts, faces=faces))
    r.render(
        items,
        "03-interfaces.png",
        "PRINTED INTERFACES  |  Pod, half flange, bush, cap and connectors",
        (0.5, -1, 1.5),
        note="Separate prototype parts; ",
        **common,
    )


def sources():
    base = KIT / "source/gearbox_print_source"
    for sub in ("", "domain", "adapters", "adapters/freecad"):
        folder = base / sub
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "__init__.py").write_text(
            '"""Standalone gearbox print-kit source."""\n'
        )
    for sub in (
        "domain/gearbox.py",
        "domain/gearbox_printing.py",
        "adapters/freecad/gearbox.py",
        "adapters/freecad/gearbox_printing.py",
    ):
        raw = (
            (ROOT / "src/aeroworkbench" / sub)
            .read_text()
            .replace("from aeroworkbench.domain.", "from gearbox_print_source.domain.")
        )
        (base / sub).write_text(raw)
    (
        KIT / "Regenerate-selected-part.FCMacro"
    ).write_text('''"""Explicitly regenerate the selected print-kit part from its ParametersJSON."""
import sys
from pathlib import Path
import FreeCADGui as Gui
folder=Path(__file__).resolve().parent
sys.path.insert(0,str(folder/'source'))
from gearbox_print_source.adapters.freecad import gearbox_printing as g
selected=Gui.Selection.getSelection()
if len(selected)!=1 or not hasattr(selected[0],'ParametersJSON'):
    raise ValueError('Select exactly one part in Printed-gearbox.FCStd')
g.regenerate_object(selected[0])
''')


def guide(rows):
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        Image,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    out = KIT / "output/pdf/Gearbox-print-and-assembly-guide.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            "BodyKit",
            fontName="Helvetica",
            fontSize=9.5,
            leading=14,
            spaceAfter=7,
            textColor=colors.HexColor("#263c50"),
        )
    )
    styles.add(
        ParagraphStyle(
            "TinyKit", fontName="Helvetica", fontSize=7.5, leading=10, spaceAfter=5
        )
    )
    styles["Title"].fontName = "Helvetica-Bold"
    styles["Title"].fontSize = 25
    styles["Title"].leading = 30
    story = []

    def p(s):
        story.append(Paragraph(s, styles["BodyKit"]))

    def title(s):
        story.append(Paragraph(s, styles["Title"]))
        story.append(Spacer(1, 5 * mm))

    def h(s):
        story.append(Paragraph(s, styles["Heading2"]))

    def table(data, widths, small=False):
        style = styles["TinyKit"] if small else styles["BodyKit"]
        data = [[Paragraph(str(x), style) for x in row] for row in data]
        t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6edf2")),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#91a6b6")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#f6f8fa")],
                    ),
                ]
            )
        )
        story.append(t)

    def image(name, width=176 * mm):
        story.append(
            Image(str(KIT / "views" / name), width=width, height=width * 1700 / 2200)
        )

    def page():
        story.append(PageBreak())

    title("Full-size gearbox<br/>Print and assembly kit")
    p(
        "Version 1 - plastic, hand-turned educational prototype. Full-size geometry with large parts divided for a 220 x 220 x 250 mm printer. All dimensions are millimetres. Import STL at 100%; 3MF declares millimetres."
    )
    if PRELIMINARY:
        p(
            "<b>FIT BATCH ONLY:</b> all part meshes pass, but the final full-assembly collision scan is incomplete because the computer remains at memory-pressure flag 2. Hold the remaining production batch for that check and physical fit approval."
        )
    image("01-print-cutaway.png", (163 if PRELIMINARY else 176) * mm)
    table(
        [
            ["Envelope / contents", "Value"],
            ["Assembled kit including feet", "551.908 wide x 353.316 deep x 422 high"],
            [
                "Original engineering assembly",
                "551.908 x 353.316 x 402; original file unchanged",
            ],
            [
                "Files / quantities",
                "110 unique designs; 590 assembly pieces + 18 fit coupons",
            ],
            [
                "Production sequence",
                "36 first-batch pieces, then 572 pieces after physical fit approval",
            ],
        ],
        [82 * mm, 94 * mm],
    )
    p(
        "Use one mesh format per part. STL and 3MF are alternatives, not two quantities to print. The BOM supplies quantities; each mesh file contains one part."
    )
    page()
    title("1 / Print the fit batch first")
    p(
        "Send BOM-first-batch.csv first. Use the same machine, material, nozzle and settings planned for production. No physical print or fit has been performed for this kit."
    )
    first = [
        [r["part"], r["first_batch"]]
        for r in rows
        if r["first_batch"] and r["role"] != "fit coupon"
    ]
    table(
        [["Assembly samples", "Qty"], *first, ["18 TEST-* coupon designs", "1 each"]],
        [142 * mm, 34 * mm],
        True,
    )
    h("Acceptance before the remaining batch")
    p(
        "1. Test each large/small pin in its three-hole block, left to right: diameter clearance 0.25 / 0.40 / 0.55. Notches mark 1 / 2 / 3. Production uses 0.40 diametral clearance. Keeper must insert into the pin slot and hold the joint without cracking."
    )
    p(
        "2. Test D35 / D40 / D50 male and female coupons. Female bores, left to right, have 0.15 / 0.20 / 0.25 radial and flat clearance. Production uses 0.20. Test the keyed D24 shaft coupler with PIN-L6-40 and keeper."
    )
    p(
        "3. Test the three nominal journal coupons in BUSH-30 / 35 / 45. Journals must turn freely by hand. Production bushing bores have 0.60 diametral running clearance. Test the 30 mm bushing, pod halves and cap together."
    )
    p(
        "4. Test the butterfly key in its three pockets (left to right 0.15 / 0.20 / 0.25 clearance). Production uses 0.20. Compare G1/G2 and G3/G4 tooth strips at their original relative orientation. These strips test tooth surface fit; they are not a bearing-supported motion test."
    )
    p(
        "If any interface binds, is loose or delaminates, adjust its parameter and regenerate the affected parts before production. Do not force shafts through bushings or use the pin as a drill."
    )
    page()
    title("2 / Assemble the rotors")
    image("02-split-wheels.png", 130 * mm)
    p(
        "Wheel G2 has four 39-tooth sectors. Wheel G4 has 32 / 32 / 32 / 31 teeth. Keep Q1-Q4 in order; the unequal 127-tooth split is intentional. G2 seams follow the helix so that the cut stays in tooth spaces through the 80 mm face."
    )
    p(
        "Place each sector around its square hub, fit four bottom and four top butterfly keys per wheel, then fit the retaining cap. Use four PIN-L6-87.6 on G2 and four PIN-L6-57.6 on G4; heads sit flush in cap recesses, tails point down. Insert a large keeper in each tail. Keep the keys removable for review."
    )
    p(
        "Use the D flats to phase each gear to its shaft. At the reference pose all D flats face +X. Do not rotate one sector independently or substitute Q4 on the 127-tooth wheel. Gear centre planes stay at Z82 and Z212, with 200 mm shaft centre distance."
    )
    table(
        [
            ["Cross pin / component", "Size / position"],
            ["G1 input pinion on shaft 1", "PIN-L6-55 at Z31"],
            ["G2 wheel hub on shaft 2", "PIN-L6-70 at Z132"],
            ["G3 pinion on shaft 2", "PIN-L6-60 at Z248"],
            ["G4 wheel hub on shaft 3", "PIN-L6-80 at Z250"],
            ["Intermediate keyed shaft coupling", "PIN-L6-40 at Z164; 0.20 axial seam"],
            ["Handwheel on input stub", "PIN-L6-42 at Z-44"],
        ],
        [104 * mm, 72 * mm],
        True,
    )
    p(
        "Cross pins run from -Y toward +Y; their heads and keepers lie across X. Fit the five named spacers in their native assembly positions. The S1 lower and S3 upper spacers have cross-pin clearance notches that must align with their gear-lock pins."
    )
    page()
    title("3 / Supports and housing")
    image("03-interfaces.png", 155 * mm)
    p(
        "The six catalog ball bearings are replaced in this derivative by printed flanged plain bushings. They preserve the nominal support stations, not angular-contact thrust capacity. The two central supports form the removable preliminary carrier."
    )
    p(
        "Mount the four external pod bodies through the floor/top openings. Fit their two half flanges into the circumferential grooves. Flanges lie inside the housing and are secured through the panel with large pins. Fit bushings, then three small retaining pins and keepers per cap. Caps and pod bodies are oriented 180 degrees about Z so their three holes avoid the carrier arms."
    )
    p(
        "The output inner support uses PIN-S4-26.2 inserted downward, with heads recessed into the top of the carrier. Fit its cap and keepers below. Install these retainers before fitting the output wheel. Other cap pins use their named 22.2 / 24.2 / 28.2 grips; the joint register gives every axis and position."
    )
    p(
        "Attach the carrier cradle to its keyed rear arm at Y89 with PIN-L6-14. Attach the rear arm to the rear panel at X +/-26, Z153.5. This carrier and its housing attachment remain preliminary and require lecturer review."
    )
    p(
        "Join panel tiles using 42 inside straps and join box edges using 32 L brackets. Tile suffix ij means column i / row j in the local panel map. Pin heads sit in outside recesses; straps, brackets and keepers face inside. Attach four feet before installing shafts. Feet give the handwheel 20 mm nominal clearance above the table."
    )
    p(
        "Assemble the floor and rear wall first, then the carrier and lower pods. Install shaft 1, lower spacers and Stage I gears. Assemble the intermediate shaft coupling and Stage II pinion, then shaft 3 and output wheel. Complete upper pods/top and side walls while keeping the front accessible. Fit front panels last, or leave them off for demonstration."
    )
    page()
    title("4 / Printing and final checks")
    h("Starting process assumptions - supplier to slice")
    p(
        "Suggested material: PETG. Starting point: 0.4 mm nozzle, 0.20 mm layer, 5 perimeters, at least 6 top/bottom layers. Try 30% infill for panels/hubs/gears and 80-100% for shafts, pins and keys. These are initial settings; no printer or material process has been qualified."
    )
    p(
        "Meshes already lie on the bed at Z0. Print gear faces, rings and panels flat, shafts vertical, and pins along the bed on their flat. G1 is inverted to put its wide gear face down. Large hubs are supported by their lower flange. Inspect horizontal bores, carrier overhangs and shaft shoulders in the slicer; use local supports as needed while protecting teeth and journals. Do not auto-scale or auto-repair a mesh silently."
    )
    p(
        "The longest mesh is 190 mm; the largest round part is 188 mm across. Every mesh fits a 220 x 220 mm bed with an 8 mm brim on each side; maximum part height is 206 mm. Actual usable bed margins and adhesion remain printer checks. Slicer time, filament mass, support strategy and price are not yet measured. Geometric solid volume is about 16.5 litres before infill and supports."
    )
    h("Digital and physical acceptance are separate")
    if PRELIMINARY:
        p(
            f"<b>INCOMPLETE:</b> native whole-kit static collision validation has passed {SCAN['checked']} of {SCAN['total']} candidate pairs; {SCAN['remaining']} remain. Six gear-contact samples pass. Continue the remaining native checks at normal memory pressure; the resource guard is unchanged."
        )
    else:
        p(
            f"<b>PASS - digital geometry:</b> all {SCAN['total']} overlapping-bounds candidate pairs pass the native static interference check at the reference pose. Maximum common volume is {SCAN['maximum']:.6g} mm3, below the 0.001 mm3 tolerance. Six native gear-contact samples also pass. Physical fit and continuous motion remain untested."
        )
    p(
        "Every supplied design is checked as one valid closed native solid and one outward, consistently oriented, closed manifold mesh in both formats. Nominal seat axes, shaft-end gap and gear-contact samples are checked separately. Static whole-kit interference remains subject to the status above. Mesh triangle self-intersections are not independently tested. Physical strength, fit, wear, retention and continuous motion remain untested."
    )
    p(
        "Before closing the housing: check both axes are 200 mm apart, shafts 1/3 share an axis, and their nominal ends remain 5 mm apart. Check bushings spin freely, all keepers engage, and no connector reaches a gear. Turn the input slowly through several revolutions with the front open. Intermediate rotation must oppose the input; output must follow the input, with 16.226:1 reduction. Stop at any tight spot."
    )
    h("Editable source and lecturer assumptions")
    p(
        "Printed-gearbox.FCStd contains 590 named part instances. ParametersJSON and AssemblyPoseJSON identify each part. Edit a selected part's parameter JSON and run Regenerate-selected-part.FCMacro using the bundled source; it opens a transaction and does not save automatically. Native console checks opened all 590 parts and changed a bushing bore from 30.6 to 30.8 mm, preserving its pose; undo/redo and invalid-input rejection passed. The selected-part GUI macro remains untested. Changes invalidate existing print files and checks."
    )
    p(
        "Confirm: full-size plastic hand-turn scope; 0.20 mm pair normal tooth backlash (0.10 thinning per gear); proposed D fits/running clearances; panel/key/pin retention; split shaft and wheel strength; plain-bearing substitution and endplay; preliminary carrier attachment; and printer/material settings. The Steel 45 engineering original remains unchanged. No power transmission or load rating is assigned."
    )
    p(
        "References: Prusa, PETG material guide (help.prusa3d.com/article/petg_2059); Prusa, Modeling with 3D printing in mind (help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135). Native involute generation: bundled FreeCAD 27.1.0 fcgear/involute.py, installed build 2026-11-10. Reference sketch and dimensions supplied by the user."
    )
    page()
    title("5 / Panel and connector map")
    p(
        "All maps use the original X-Z front and Y depth. Input/output axis: X0 Y0. Intermediate axis: X-200 Y0. The complete Joint-register.csv lists every pin origin, insertion axis and transverse keeper direction in this system. layout.json also lists every part pose."
    )
    table(
        [
            ["Panel", "Local U / V, increasing tile suffix i / j"],
            [
                "FLOOR / TOP",
                "U = X from -369.158 to 166.750; V = Y from -169.158 to +169.158. 3 columns x 2 rows.",
            ],
            [
                "FRONT / REAR",
                "U = X from -377.158 to 174.750; V = Z from 0 to 290. 3 columns x 2 rows.",
            ],
            [
                "LEFT / RIGHT",
                "U = Y from -169.158 to +169.158; V = Z from 0 to 290. 2 columns x 2 rows.",
            ],
        ],
        [44 * mm, 132 * mm],
    )
    h("Pin identification")
    p(
        "L6 means 6 mm shank, S4 means 4 mm shank. The last number is the grip distance from the underside of the head to the first outside surface. Tail and head lengths are additional. Every pin needs one matching keeper. The keeper is tapered; slide it through the tail slot until seated. Its larger tab is for removal."
    )
    p(
        "Large pins: 189 total / large keepers: 189. Small pins: 18 total / small keepers: 18. No purchased fasteners or ball bearings are included. Quantities exclude spares; the fit batch is counted within the total. Save successful fit samples for comparison with production."
    )
    h("What to send to the printing service")
    p(
        "Send the fit-batch ZIP with this guide and BOM-first-batch.csv. Ask the service to quote the fit batch first and the remaining batch separately, using 100% size in millimetres. Use BOM-after-fit-approval.csv only after physical fit approval and completion of native collision validation. Do not ask the service to print both STL and 3MF copies of the same ID."
    )
    p(
        "Keep the whole file set together. SHA256SUMS.txt verifies delivered files. VALIDATION.json reports the digital checks and their limits; failed development artifacts are excluded from this supplier package. Native CAD and source are provided for review and adjustment."
    )
    # Fixed-height chunks avoid accidental split rows and provide readable order sheets.
    for page_n, start in enumerate(range(0, len(rows), 25), 1):
        page()
        title(f"Bill of parts / {page_n}")
        p(
            "Qty is the complete kit quantity. First is included in Qty, not additional. Mesh size is X x Y x Z in print orientation, millimetres. Files use exactly the part ID shown."
        )
        data = [["Part ID", "Qty", "First", "Mesh size (mm)"]]
        for row in rows[start : start + 25]:
            data.append(
                [
                    row["part"],
                    row["quantity"],
                    row["first_batch"],
                    f"{row['x_mm']:.1f} x {row['y_mm']:.1f} x {row['z_mm']:.1f}",
                ]
            )
        table(data, [83 * mm, 18 * mm, 18 * mm, 57 * mm], True)

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64798b"))
        canvas.drawString(
            17 * mm, 12 * mm, "GEARBOX / PRINT KIT V1 - fit prototype; hand turned"
        )
        canvas.drawRightString(193 * mm, 12 * mm, str(doc.page))
        canvas.restoreState()

    SimpleDocTemplate(
        str(out),
        pagesize=(210 * mm, 297 * mm),
        rightMargin=17 * mm,
        leftMargin=17 * mm,
        topMargin=16 * mm,
        bottomMargin=19 * mm,
        title="Full-size gearbox - print and assembly guide",
        author="AeroWorkbench",
    ).build(story, onFirstPage=footer, onLaterPages=footer)
    print(out)


def validate_and_package(interference_prefix):
    checks = []
    mesh_rows = []
    for name in DESIGNS:
        c = json.loads((KIT / "checks" / (name + ".json")).read_text())
        assert c["valid_native"] and c["closed_native"] and c["solid_count"] == 1
        for fmt in ("stl", "3mf"):
            f = c["files"][fmt]
            path = KIT / f["path"]
            assert digest(path) == f["sha256"]
            check = check_mesh(parse_mesh(path.read_bytes(), fmt))
            assert check.passed, (name, fmt, check)
            assert (
                check.dimensions_mm[0] + 16 <= 220.001
                and check.dimensions_mm[1] + 16 <= 220.001
                and check.dimensions_mm[2] <= 250.001
            )
            mesh_rows.append(
                dict(
                    id=name,
                    format=fmt,
                    sha256=digest(path),
                    facets=check.facets,
                    components=check.components,
                    closed_outward_manifold=True,
                )
            )
        checks.append(c)
    scan = interference_evidence(interference_prefix)
    complete, native = scan["complete"], scan["reports"]
    assert complete or PRELIMINARY
    contact = json.loads((KIT / "evidence/contact01/result.json").read_text())
    assert contact["status"] == "PASS"
    alignment = json.loads((KIT / "evidence/alignment01/result.json").read_text())
    portable = json.loads((KIT / "evidence/portable01/result.json").read_text())
    assert alignment["status"] == portable["status"] == "PASS"
    assert alignment["native_model_sha256"] == digest(
        KIT / "model/Printed-gearbox.FCStd"
    )
    independent = dict(
        status="PASS",
        kind="Fresh system Python process, shared file-topology checker; native geometry not loaded",
        meshes=len(mesh_rows),
        rows=mesh_rows,
        max_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        mesh_self_intersections_checked=False,
    )
    (KIT / "evidence/independent-mesh-check.json").write_text(
        json.dumps(independent, indent=2) + "\n"
    )
    data = dict(
        status="BLOCKED complete assembly validation; PASS individual part artifacts"
        if not complete
        else "PASS digital artifact checks",
        physical_print="NOT RUN",
        physical_fit="NOT RUN",
        strength_and_wear="NOT VALIDATED",
        mesh_triangle_self_intersection="NOT independently tested",
        designs=len(DESIGNS),
        production_pieces=len(PLAN["instances"]),
        total_pieces=sum(d["quantity"] for d in DESIGNS.values()),
        first_batch_pieces=sum(d["first_batch"] for d in DESIGNS.values()),
        source_sha256=PLAN["source_sha256"],
        source_unchanged=digest(KIT.parent / "model/Two-stage-gearbox.FCStd")
        == PLAN["source_sha256"],
        bed_mm=[220, 220, 250],
        brim_each_side_mm=8,
        native_solid_and_both_mesh_formats="PASS",
        max_print_dimensions_mm=[
            max(c["bed_dimensions_mm"][i] for c in checks) for i in range(3)
        ],
        static_interference=dict(
            status="PASS"
            if complete
            else "BLOCKED: memory pressure 2; normal 1 required",
            candidate_pairs=scan["total"],
            checked_pairs=scan["checked"],
            remaining_pairs=scan["remaining"],
            max_common_mm3=scan["maximum"],
            tolerance_mm3=0.001,
            reports=native,
        ),
        gear_contact_samples=contact["rows"],
        native_alignment=alignment,
        portable_edit=portable["portable"],
        shaft_end_gap_mm=5,
        shaft_center_distance_mm=200,
        parts=checks,
    )
    assert data["source_unchanged"]
    (KIT / "VALIDATION.json").write_text(json.dumps(data, indent=2) + "\n")
    (KIT / "README.txt").write_text(
        "FULL-SIZE PRINTED GEARBOX - V1\n\nRead output/pdf/Gearbox-print-and-assembly-guide.pdf.\nPrint BOM-first-batch.csv first (36 pieces); after physical fit approval print BOM-after-fit-approval.csv (572).\nSTL and 3MF are ALTERNATIVES. Millimetres, 100% scale; quantity comes from the CSV, not the file count.\n590 assembly pieces plus 18 fit coupons, 110 unique files per format.\nHand-turned plastic demonstrator with printed bushings and connectors.\nPhysical printing, fit, retention, strength and wear have NOT been validated. No powered/load rating.\nOriginal Steel 45 engineering design is preserved separately.\n\nmodel/Printed-gearbox.FCStd: named native part assembly.\nsource/: standalone generator source; Regenerate-selected-part.FCMacro reads selected part parameter JSON.\nJoint-register.csv and layout.json: assembly positions and every connector.\nVALIDATION.json: native, mesh and static interference evidence and limits.\nNo printer G-code is supplied; the printing service must slice for its actual machine/material.\n"
    )
    if PRELIMINARY:
        f = KIT / "README.txt"
        f.write_text(
            f"PRELIMINARY - FIT BATCH ONLY\nFull native assembly collision scan INCOMPLETE: {scan['checked']}/{scan['total']} pairs passed, {scan['remaining']} remain.\nPrint the 36-piece fit batch only; HOLD the 572-piece production batch pending complete native checks and physical fit approval.\n\n"
            + f.read_text()
        )
    allowed = []
    for folder in (
        "stl",
        "3mf",
        "brep",
        "checks",
        "model",
        "source",
        "views",
        "output",
    ):
        allowed += [
            f
            for f in (KIT / folder).rglob("*")
            if f.is_file() and f.suffix.lower() not in (".pyc", ".fcstd1", ".fcbak")
        ]
    allowed += [
        KIT / name
        for name in (
            "README.txt",
            "layout.json",
            "BOM-all.csv",
            "BOM-first-batch.csv",
            "BOM-after-fit-approval.csv",
            "Joint-register.csv",
            "VALIDATION.json",
            "Regenerate-selected-part.FCMacro",
        )
    ]
    for report_path in native:
        f = KIT / report_path
        allowed += [f, f.parent / "interference-monitor.json"]
    assembly_inputs = json.loads((KIT / "checks/assembly-inputs.json").read_text())
    assert assembly_inputs["layout_sha256"] == digest(KIT / "layout.json")
    assert assembly_inputs["native_sha256"] == digest(
        KIT / "model/Printed-gearbox.FCStd"
    )
    for name, value in assembly_inputs["brep_sha256"].items():
        assert value == digest(KIT / "brep" / (name + ".brep"))
    assembly_report = KIT / assembly_inputs["native_report"]
    assert json.loads(assembly_report.read_text())["status"] == "PASS"
    allowed += [assembly_report, assembly_report.parent / "assembly-monitor.json"]
    for folder, phase in (
        ("contact01", "contact"),
        ("alignment01", "alignment"),
        ("portable01", "portable"),
    ):
        allowed += [
            KIT / "evidence" / folder / "result.json",
            KIT / "evidence" / folder / (phase + "-monitor.json"),
        ]
    allowed += [
        KIT / "evidence/independent-mesh-check.json",
        KIT / "evidence/pdf-qa.json",
    ]
    allowed = sorted(set(allowed))
    (KIT / "SHA256SUMS.txt").write_text(
        "".join(f"{digest(f)}  {f.relative_to(KIT)}\n" for f in allowed)
    )
    allowed.append(KIT / "SHA256SUMS.txt")
    target = KIT.parent / (
        "Two-stage-gearbox-FULL-SIZE-PRINT-KIT-v1"
        + ("-PRELIMINARY" if PRELIMINARY else "")
        + ".zip"
    )
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in allowed:
            z.write(f, Path("Gearbox-print-kit-v1") / f.relative_to(KIT))
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None
        for f in allowed:
            assert hashlib.sha256(
                z.read(str(Path("Gearbox-print-kit-v1") / f.relative_to(KIT)))
            ).hexdigest() == digest(f)
    receipt = dict(
        zip=str(target),
        sha256=digest(target),
        bytes=target.stat().st_size,
        files=len(allowed),
        crc_and_member_hashes="PASS",
    )
    (KIT / "evidence/delivery.json").write_text(json.dumps(receipt, indent=2) + "\n")
    # A separate supplier bundle makes the authorised first print unambiguous.
    first = {d["id"] for d in DESIGNS.values() if d["first_batch"]}
    first_files = [
        f
        for f in allowed
        if (f.parent.name in ("stl", "3mf") and f.stem in first)
        or f.name in ("BOM-first-batch.csv", "Gearbox-print-and-assembly-guide.pdf")
    ]
    fit_readme = KIT / "FIRST-FIT-README.txt"
    fit_readme.write_text(
        "FIRST FIT BATCH - 36 PIECES / 30 DESIGNS\n\nPrint quantities from BOM-first-batch.csv at 100% in millimetres.\nUse either STL or 3MF for each ID, not both. The two formats are alternatives.\nThe six support/shaft fit interfaces and pin/key coupons are physical tests.\nAll included designs pass native-solid and mesh topology/bed-size checks.\nPhysical print and fit have NOT been tested. Follow the supplied PDF acceptance steps.\nThe full-size kit contains the native assembly/source and remaining designs.\n"
        + (
            "HOLD the remaining 572 pieces for complete native collision checks and physical fit approval.\n"
            if PRELIMINARY
            else "All native static collision candidate pairs pass. Print the remaining 572 pieces only after physical fit approval.\n"
        )
    )
    fit_checks = KIT / "FIRST-FIT-CHECKS.json"
    fit_checks.write_text(
        json.dumps(
            dict(
                status="PASS individual digital part checks",
                physical_fit="NOT RUN",
                parts=[c for c in checks if c["id"] in first],
            ),
            indent=2,
        )
        + "\n"
    )
    first_files += [fit_readme, fit_checks]
    first_zip = KIT.parent / "Two-stage-gearbox-FIRST-FIT-BATCH.zip"
    with zipfile.ZipFile(first_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for f in first_files:
            z.write(f, Path("Gearbox-first-fit-batch") / f.relative_to(KIT))
        z.writestr(
            "Gearbox-first-fit-batch/SHA256SUMS.txt",
            "".join(
                f"{digest(f)}  {f.relative_to(KIT)}\n" for f in sorted(first_files)
            ),
        )
    with zipfile.ZipFile(first_zip) as z:
        assert z.testzip() is None
    receipt["fit_batch"] = dict(
        zip=str(first_zip),
        sha256=digest(first_zip),
        bytes=first_zip.stat().st_size,
        unique_designs=len(first),
        pieces=sum(d["first_batch"] for d in DESIGNS.values()),
    )
    (KIT / "evidence/delivery.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt))


def main():
    global PRELIMINARY, SCAN
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("render", "guide", "package"))
    p.add_argument("--interference-prefix", default="interference03")
    p.add_argument("--preliminary", action="store_true")
    args = p.parse_args()
    PRELIMINARY = args.preliminary
    if args.mode in ("guide", "package"):
        SCAN = interference_evidence(args.interference_prefix)
        assert PRELIMINARY or SCAN["complete"], (
            "Complete the native scan before clearing preliminary status"
        )
    if args.mode == "render":
        render()
    elif args.mode == "guide":
        sources()
        guide(tables())
    else:
        validate_and_package(args.interference_prefix)


if __name__ == "__main__":
    main()
