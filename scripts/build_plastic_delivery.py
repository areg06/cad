#!/usr/bin/env python3
"""Local CAD print manifests, mesh alternatives and all-plastic assembly guide."""

# ruff: noqa: E402,E501
import argparse
import csv
import hashlib
import json
import math
import shutil
import sys
from collections import Counter
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from build_print_company_package import binary_stl

from aeroworkbench.domain.export_validation import check_mesh, parse_mesh

PROJECT = ROOT / "projects/private-jet-trainer/all-plastic-v3"
EVIDENCE = PROJECT / "evidence"
SOURCE = EVIDENCE / "native-10"
OUT = PROJECT / "print-company-v3"
PDF = ROOT / "output/pdf/All-Plastic-Axial-Assembly-Guide.pdf"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write(p, d):
    p.write_text(json.dumps(d, indent=2) + "\n")


def csv_file(p, rows):
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def first_quantities(parts, joints):
    result = Counter({p["name"]: 1 for p in parts if p["role"] == "coupon"})
    for row in ("Fan", "HPC1", "HPT1"):
        result.update({row + "-blade": 1, row + "-disk": 1, row + "-retainer": 2})
    result.update(
        {
            "LPCCase-quarter": 2,
            "LPC2-stator-quarter": 1,
            "HP-capture-collar-upper": 1,
            "HP-capture-collar-lower": 1,
            "Front-display-stand": 1,
            "Front-display-strap-A": 1,
            "Front-display-strap-B": 1,
        }
    )
    selected = []
    for j in joints:
        name = j["id"]
        if (
            any(name.startswith(r + "-retention-") for r in ("Fan", "HPC1", "HPT1"))
            or name.startswith("HP-collar-")
            or name.startswith("Front-display-stand-")
            or (name.startswith("LPCCase-seam-") and name.endswith("-2"))
        ):
            result[j["pin"]] += 1
            result[j["key"]] += 1
            selected.append(name)
    assert sum(result.values()) == 73, sum(result.values())
    return result, selected


def connector_drawing():
    from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
    from reportlab.lib import colors

    d = Drawing(490, 185)
    blue = colors.HexColor("#647d94")
    gold = colors.HexColor("#c89442")
    green = colors.HexColor("#267f74")
    # Schematic plan through the connector axis, with the keeper across the pin.
    d.add(Rect(46, 70, 25, 54, fillColor=gold, strokeColor=None))
    d.add(Rect(71, 82, 218, 30, fillColor=gold, strokeColor=None))
    for x in (82, 143):
        d.add(
            Rect(
                x,
                44,
                55,
                109,
                fillColor=blue,
                fillOpacity=0.30,
                strokeColor=blue,
                strokeWidth=0.6,
            )
        )
    d.add(
        Polygon(
            [225, 28, 233, 28, 240, 162, 218, 162], fillColor=green, strokeColor=None
        )
    )
    for label, x, y in [
        ("PRINTED HEAD", 55, 168),
        ("TWO MATING PARTS", 138, 14),
        ("TAPERED KEEPER", 335, 135),
    ]:
        d.add(
            String(
                x,
                y,
                label,
                fontName="Helvetica-Bold",
                fontSize=9,
                fillColor=colors.HexColor("#27425b"),
                textAnchor="middle",
            )
        )
    d.add(Line(306, 124, 244, 124, strokeColor=green, strokeWidth=1.3))
    d.add(Line(244, 124, 251, 128, strokeColor=green, strokeWidth=1.3))
    d.add(Line(244, 124, 251, 120, strokeColor=green, strokeWidth=1.3))
    d.add(Line(229, 182, 229, 165, strokeColor=green, strokeWidth=1.3))
    d.add(Line(229, 165, 225, 172, strokeColor=green, strokeWidth=1.3))
    d.add(Line(229, 165, 233, 172, strokeColor=green, strokeWidth=1.3))
    d.add(String(306, 99, "1. Push the pin through.", fontSize=9, fillColor=blue))
    d.add(String(306, 82, "2. Slide the keeper across.", fontSize=9, fillColor=blue))
    d.add(String(306, 65, "3. Check retention by hand.", fontSize=9, fillColor=blue))
    return d


def guide(package):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import (
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Table,
        TableStyle,
    )

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            "BodyP",
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.4,
            textColor=colors.HexColor("#213b52"),
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            "TinyP", parent=styles["BodyP"], fontSize=7.5, leading=10, spaceAfter=5
        )
    )
    styles.add(
        ParagraphStyle(
            "TitleP",
            parent=styles["BodyP"],
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=27,
            spaceAfter=14,
        )
    )
    styles.add(
        ParagraphStyle(
            "HeadP",
            parent=styles["BodyP"],
            fontSize=13,
            leading=17,
            textColor=colors.HexColor("#176a95"),
            spaceBefore=10,
            spaceAfter=7,
        )
    )
    story = []

    def text(value, style="BodyP"):
        story.append(Paragraph(value, styles[style]))

    def table(rows, widths):
        cells = [[Paragraph(str(v), styles["TinyP"]) for v in row] for row in rows]
        t = Table(cells, colWidths=widths, hAlign="LEFT", repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dfeaf3")),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#f0f5f9")],
                    ),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(t)

    text("All-plastic axial engine<br/>assembly guide", "TitleP")
    text("AVIATION INSTITUTE | REVISION 3 | HAND-TURNED PROTOTYPE", "TinyP")
    text(
        "<b>780 separate assembly pieces</b>, including 252 rotor blades and 340 printed fastener pieces. There are 170 pin-and-keeper joints, 138 unique print designs and 21 additional fit coupons. Final shipment: <b>801 printed pieces</b>."
    )
    text(
        "The revised model requires no metal screws, nuts, grub screws, inserts, glue or board-mount hardware. Its support cradles close with printed straps. This revision is for gentle hand turning; physical strength and retention remain unverified."
    )
    text("How the printed lock works", "HeadP")
    story.append(connector_drawing())
    text(
        "Schematic connector plan, not an engineering section or load result. Pin heads and crosswise keepers block withdrawal. Taper friction must be confirmed on the actual printed samples. Remove the keeper to disassemble; do not force an oversized fit.",
        "TinyP",
    )
    table(
        [
            ["Interface", "Printed solution"],
            [
                "Rotor blade retention",
                "Original blade roots and two retainers per disc; three 4 mm headed pins and keepers per rotor.",
            ],
            [
                "Case seams and flanges",
                "Wider lugs/flanges with 6 mm pins and tapered keepers.",
            ],
            [
                "HP shaft retention",
                "Two collar halves capture a shaft groove; two 4 mm pins close the collar.",
            ],
            [
                "LP handwheel",
                "Handwheel and tail sleeve are integral to the rear LP shaft section.",
            ],
            [
                "Support cradles",
                "Two bed-sized strap halves per stand; three 6 mm pin/keeper joints close each cradle.",
            ],
        ],
        [111, 379],
    )
    text("Why the engine is longer", "HeadP")
    text(
        "The full CAD envelope is approximately 726 x 279 x 285 mm, including stands and flanges. Stage/case stations are spaced 1.8 times farther apart to provide room for printed locks. Blade profiles, blade roots, fan diameter and nominal annulus radii are retained. Shafts split into four LP and two HP sections. Every supplied design is checked against a 220 x 220 x 250 mm print envelope.",
        "TinyP",
    )
    story.append(PageBreak())
    text("Print samples before the full kit", "TitleP")
    text(
        "Use PRINT_ORDER.csv as the quantity authority. Each mesh contains one piece. STL and 3MF are alternative formats: print only one format for each item. Coordinates are millimetres at 100% scale."
    )
    text("Stage A: 73 pieces first", "HeadP")
    table(
        [
            ["Sample group", "Pieces"],
            [
                "Fan rotor sample: one blade, disc, two retainers, three pins and three keepers",
                10,
            ],
            ["HPC1 rotor sample with the same quantities", 10],
            ["HPT1 rotor sample with the same quantities", 10],
            ["Two LPC case quarters and two seam pin/keeper pairs", 6],
            ["One LPC2 stator quarter", 1],
            ["Two HP capture-collar halves and two pin/keeper pairs", 6],
            ["Front stand, two strap halves and three pin/keeper pairs", 9],
            ["Blade-root fit coupons", 4],
            ["4 mm and 6 mm pin bores: three clearances each", 6],
            ["Narrower/wider keeper fit trials", 4],
            ["LP/HP coupling pairs", 4],
            ["Grooved HP collar stub, LP spinner-pin stub and spinner boss", 3],
            ["TOTAL", 73],
        ],
        [430, 60],
    )
    text(
        "Stage A contains 52 real production pieces plus all 21 coupons. Test the sample blades in their matching discs and retainers; do not judge the turbine root from the generic dovetail coupons alone. Reuse the accepted production samples.",
        "TinyP",
    )
    text("Stage B: 728 remaining pieces", "HeadP")
    text(
        "Print only after the customer accepts sample dimensions, keeper retention, coupling fits and the front cradle assembly. Stage B plus Stage A equals 801 shipped pieces. Return every piece separately bagged by its P-number and name; no supplier preassembly or glue."
    )
    text("Starting FDM process", "HeadP")
    text(
        "PETG assumption, 0.4 mm nozzle and 0.2 mm layers. Use solid pins, keepers, shafts, roots and collars; at least four walls elsewhere where geometry permits. Supplied orientations keep pin/shaft lengths in the bed plane and keepers flat. Inspect actual sliced supports, bridges, thin retainers and blade overhangs. These settings are unmeasured starting choices, not a validated printer profile."
    )
    text(
        "Do not scale one mating piece to fix a fit. Record actual measurements, then correct the matched CAD clearance or agreed calibrated process before the full run.",
        "TinyP",
    )
    story.append(PageBreak())
    text("Assemble in this order", "TitleP")
    steps = [
        (
            "Sort and approve",
            "Approve Stage A. Keep each bag with its P-number. Deburr support scars gently. Choose a keeper trial that seats and holds under a gentle pull without splitting the pin or requiring force.",
        ),
        (
            "Build the 19 rotors",
            "Slide blades into their matching axial root slots, then fit both retaining rings. Fit three 4 mm pins per rotor, entering from the aft side; slide the keeper into each cross-slot. See ENGINE_JOINTS.csv for the matching pin length.",
        ),
        (
            "Join the shafts",
            "Fit the four LP and two HP D-coupled sections at their matching keyed joints. Couplings seat within the closed bearing/end-stop stack. Physical endfloat and resistance to separation must be checked on the prototype.",
        ),
        (
            "Fit the spinner",
            "Fit the spinner to the front LP shaft and secure its cross-hole with the specified 4 mm pin and keeper. The integral rear handwheel requires no grub screw.",
        ),
        (
            "Place stators and frames",
            "Install the four quarters of each stationary row and both rear frames in the correct sequence around the rotor train. Their outer keys seat in the case grooves. The stationary parts stay fixed when the shafts turn.",
        ),
        (
            "Capture the HP shaft",
            "Place the two capture-collar halves around the rear HP shaft groove. Close their flat ears with two 4 mm pins and keepers. Check that the collar is captured axially and clears both neighbouring fixed rows.",
        ),
        (
            "Build liner and cases",
            "Install the split inner combustor liner and its eight radial pin/keeper joints before closing the outer case. Close case seams and axial flanges using the listed 6 mm pins. The LPC front support uses four 4 mm pins. Insert exhaust-cone/nozzle seam keepers from the tail side, with grip tabs toward the tail.",
        ),
        (
            "Close the rear nozzle",
            "Align turbine aft flange, exhaust-cone spokes and nozzle front flange. Fit the four corresponding longer 6 mm pins and keepers. Close the quarter seams. Do not confuse the expanding turbine passage with the final converging nozzle.",
        ),
        (
            "Close both supports",
            "Seat the engine on the two stands. Fit two strap halves per stand; close each bottom lap and the top lap with three 6 mm pin/keeper pairs. The stands rest on a flat surface without board fasteners.",
        ),
        (
            "Check by hand",
            "Turn LP and HP separately, slowly and unloaded. Confirm every keeper is seated, joints remain captured, casings stay fixed and the stands remain stable. Stop and correct binding, loosening or excessive runout before a demonstration.",
        ),
    ]
    for i, (title, body) in enumerate(steps, 1):
        text(f"<b>{i}. {title}.</b> {body}")
    text(
        "Joint IDs in ENGINE_JOINTS.csv match the pin/keeper labels in the native project. Printed connector dimensions include nominal clearance; physical pull-out strength, wear and repeated disassembly are not yet established.",
        "TinyP",
    )
    story.append(PageBreak())
    text("Teach, inspect and record fits", "TitleP")
    text(
        "One fan, four LPC and nine HPC rows show a contracting compressor annulus. One HPT and four LPT rows show an expanding turbine annulus. A wider combustor and final converging nozzle have distinct roles. Compressor exit/inlet nominal annulus area is 0.338; turbine exit/inlet is 1.883. These are geometry ratios, not pressure ratios."
    )
    text(
        "Compressor rotors add shaft work; the narrowing annulus accommodates increasing density. Turbines extract work as gas pressure and temperature fall. Blue intake, cyan bypass and orange core paths are qualitative teaching cues. No CFD, gas speed, pressure, mass flow, useful thrust or efficiency is solved."
    )
    text("Digital controls", "HeadP")
    text(
        "The project exposes each of the 780 physical instances individually, using 138 internal print definitions. Select/Isolate one part or use Exploded view and Reassemble. Motion previews independent LP/HP spools; printed pins and keepers follow their recorded connections. Uncheck Move connected parts for X/Y/Z inspection. Engine anatomy provides stage highlighting and Cutaway/Complete casing. Playback remains subject to normal-memory admission; do not infer live timer acceptance from a static model."
    )
    text("Physical sample record", "HeadP")
    table(
        [
            ["Check", "Record before Stage B"],
            [
                "4 mm / 6 mm pins",
                "Actual shank and bore sizes; insertion and extraction; visible cracks.",
            ],
            [
                "Keeper keys",
                "Trial width, seating depth, gentle pull-out result and disassembly cycles.",
            ],
            [
                "Blade roots / rings",
                "Fan, HPC and HPT root fit; three-pin capture; nearby fixed-row clearance.",
            ],
            [
                "D couplings",
                "LP and HP fit, endfloat, separation and hand-turned runout.",
            ],
            ["HP collar / spinner", "Groove capture, cross-pin fit and retention."],
            [
                "Closed front cradle",
                "All three locks, saddle clearance, assembled stability.",
            ],
            [
                "Completed prototype",
                "Independent free hand turning, loose keys, wear and stable supports.",
            ],
        ],
        [124, 366],
    )
    text(
        "Use FIT_CHECKS.csv and photographs to record actual measurements. Digital solid/mesh/collision checks establish nominal geometry only. They do not establish printed strength, friction, balance, wear, physical assembly or a continuous motion collision sweep.",
        "TinyP",
    )
    text("References and revision boundary", "HeadP")
    text(
        'Original teaching geometry, not OEM production data. Source architecture and qualitative explanation: <link href="https://www.faa.gov/sites/faa.gov/files/03_amtp_ch1.pdf" color="#176a95">FAA Powerplant chapter 1</link>; <link href="https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/857224/Volume_03_Propulsion.pdf" color="#176a95">AP3456 volume 3</link>; <link href="https://www.grc.nasa.gov/www/k-12/airplane/compth.html" color="#176a95">NASA compressor</link> and <link href="https://www.grc.nasa.gov/WWW/K-12/BGP/powtrbth.html" color="#176a95">turbine</link>. General joint fit principles: <link href="https://formlabs.com/blog/how-to-3d-print-interlocking-joints/" color="#176a95">Formlabs interlocking joints</link>. The PETG tolerances here are prototype choices, not manufacturer qualification.',
        "TinyP",
    )

    def footer(canvas, doc):
        canvas.setStrokeColor(colors.HexColor("#ccdce8"))
        canvas.line(42, 808, 553, 808)
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#61788d"))
        canvas.drawString(
            42, 817, "AEROWORKBENCH | ALL-PLASTIC AXIAL TRAINER | REVISION 3"
        )
        canvas.drawString(
            42,
            24,
            "Hand-turned prototype - actual fits and retention require sample approval",
        )
        canvas.drawRightString(553, 24, str(doc.page))

    PDF.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(
        str(PDF),
        pagesize=A4,
        rightMargin=52,
        leftMargin=52,
        topMargin=60,
        bottomMargin=47,
    ).build(story, onFirstPage=footer, onLaterPages=footer)


def prepare():
    native = json.loads((SOURCE / "result.json").read_text())
    assert native["status"] == "PASS"
    source = SOURCE / "All-Plastic-accepted-assembly.FCStd"
    assert sha(source) == native["native_sha256"]
    reopen = json.loads((EVIDENCE / "v10-reopen-00/result.json").read_text())
    assert (
        reopen["status"] == "PASS"
        and reopen["source_sha256"] == native["native_sha256"]
    )
    exact = 0
    for batch in range(32):
        check = json.loads(
            (EVIDENCE / f"v10-collisions-{batch:02d}/result.json").read_text()
        )
        assert (
            check["status"] == "PASS"
            and check["source_sha256"] == native["native_sha256"]
        )
        exact += check["exact_common_checks"]
    manifest = json.loads((SOURCE / "print-set.json").read_text())
    exported = {}
    for batch in range(6):
        data = json.loads(
            (EVIDENCE / f"v10-export-{batch:02d}/result.json").read_text()
        )
        assert (
            data["status"] == "PASS"
            and data["source_sha256"] == native["native_sha256"]
        )
        exported.update({p["name"]: p for p in data["parts"]})
    assert len(exported) == len(manifest["parts"]) == 138
    OUT.mkdir(exist_ok=False)
    first, selected = first_quantities(manifest["parts"], manifest["joints"])
    rows = []
    mesh_checks = []
    for i, part in enumerate(manifest["parts"], 1):
        name = part["name"]
        sample = part["role"] == "coupon"
        qty = 1 if sample else part["quantity"]
        phase_a = first[name]
        assert 0 <= phase_a <= qty
        source_mesh = Path(exported[name]["file"])
        assert sha(source_mesh) == exported[name]["sha256"]
        mesh = parse_mesh(source_mesh.read_bytes(), "3mf")
        before = check_mesh(mesh, expected_components=1)
        assert before.passed
        assert abs(sum(before.signed_volumes_mm3) - part["volume_mm3"]) <= max(
            0.02, part["volume_mm3"] * 0.01
        )
        folder = OUT / ("FIT_COUPONS" if sample else "PRINT_PARTS")
        folder.mkdir(exist_ok=True)
        stem = f"P{i:03d}-{name.replace('.', 'p')}__QTY-{qty:03d}"
        mf = folder / (stem + ".3mf")
        stl = folder / (stem + ".stl")
        shutil.copy2(source_mesh, mf)
        binary_stl(mesh, stl)
        raw = stl.read_bytes()
        header = b"AWB All-plastic axial trainer V3 | UNITS mm | quantities in PRINT_ORDER.csv"
        stl.write_bytes(header.ljust(80, b" ") + raw[80:])
        after = check_mesh(parse_mesh(stl.read_bytes(), "stl"), expected_components=1)
        assert after.passed and after.facets == before.facets
        assert all(
            abs(a - b) < 1e-4
            for aa, bb in zip(before.bounds_mm, after.bounds_mm)
            for a, b in zip(aa, bb)
        )
        assert math.isclose(
            sum(before.signed_volumes_mm3),
            sum(after.signed_volumes_mm3),
            rel_tol=1e-5,
            abs_tol=0.01,
        )
        rows.append(
            {
                "id": f"P{i:03d}",
                "part": name,
                "assembly_qty": 0 if sample else qty,
                "coupon_qty": qty if sample else 0,
                "stage_A_first": phase_a,
                "stage_B_after_approval": qty - phase_a,
                "total_ship": qty,
                "stl_file": str(stl.relative_to(OUT)),
                "3mf_alternative": str(mf.relative_to(OUT)),
            }
        )
        mesh_checks.append(
            {
                "id": rows[-1]["id"],
                "3mf_sha256": sha(mf),
                "stl_sha256": sha(stl),
                "passed": True,
                "self_intersection_checked": False,
            }
        )
    assert sum(r["assembly_qty"] for r in rows) == 780
    assert sum(r["coupon_qty"] for r in rows) == 21
    assert sum(r["stage_A_first"] for r in rows) == 73
    assert sum(r["stage_B_after_approval"] for r in rows) == 728
    csv_file(OUT / "PRINT_ORDER.csv", rows)
    ids = {r["part"]: r["id"] for r in rows}
    csv_file(
        OUT / "ENGINE_JOINTS.csv",
        [
            {
                "joint_id": j["id"],
                "pin_bag": ids[j["pin"]],
                "pin_part": j["pin"],
                "keeper_bag": ids[j["key"]],
                "keeper_part": j["key"],
                "connected_spool": j["motion_group"],
                "connected_parts": " | ".join(j["targets"]),
                "keeper_insertion": "from tail toward inlet"
                if j.get("keeper_reversed")
                else "see named joint in CAD",
                "stage_A_joint": j["id"] in selected,
            }
            for j in manifest["joints"]
        ],
    )
    csv_file(
        OUT / "FIT_CHECKS.csv",
        [
            {
                "interface": x,
                "actual_dimensions_mm": "",
                "insertion_and_retention": "",
                "cycles_or_runout": "",
                "photo_or_notes": "",
                "approved_for_stage_B": "",
            }
            for x in [
                "4mm pin / bore",
                "6mm pin / bore",
                "small keeper",
                "large keeper",
                "Fan / HPC / HPT roots",
                "LP coupling",
                "HP coupling",
                "HP collar groove and pins",
                "spinner boss and cross-pin",
                "front closed cradle",
                "complete prototype hand turning",
            ]
        ],
    )
    (OUT / "00_START_HERE.txt").write_text(
        "ALL-PLASTIC AXIAL INSTITUTE TRAINER V3\n\n780 assembly pieces +21 fit coupons =801 printed pieces.\n138 unique designs. No purchased metal hardware, inserts or glue.\nSTL and3MF are alternatives: use ONE format per part, at100% millimetre scale.\nStage A:73 pieces (52 production +21 coupons). Approve actual fits first.\nStage B:728 remaining pieces; reuse approved production samples.\nRead the assembly guide and ENGINE_JOINTS.csv.\nReturn separate bags labelled by P-number and part name; no preassembly.\nThis is a hand-turned prototype. Physical retention/strength/wear remain unverified.\n"
    )
    (OUT / "MESSAGE_TO_PRINTER.txt").write_text(
        "Please quote one unassembled all-plastic axial trainer revision3.\nUse PRINT_ORDER.csv. STL/3MF are alternative formats. Quote PETG FDM,0.4mm nozzle,0.2mm layers,100% millimetres and supplied orientations.\nNo metal fasteners/inserts or glue are required. Pins, keepers, collars, shafts and stand straps are supplied as printed designs.\nQuote Stage A73pieces first; do not print until I accept the quote. Return measured fit results/photos before I approve Stage B728pieces. Reuse52 production samples; final shipment801printed pieces.\nPlease inspect real sliced supports, flat pin orientation, shaft supports, thin rings and removable support access.\nReturn separate P-number labelled bags, no assembly. Shipping destination to be supplied for the quote.\n"
    )
    package = {
        "revision": "axial-all-plastic-v3",
        "units": "mm",
        "scale_percent": 100,
        "designs": 138,
        "assembly_pieces": 780,
        "fit_coupons": 21,
        "printed_to_ship": 801,
        "stage_A": 73,
        "stage_B": 728,
        "metal_hardware": [],
        "source_sha256": native["native_sha256"],
        "physical_fit": "PENDING",
        "parts": rows,
        "meshes": mesh_checks,
        "exact_static_common_checks": exact,
    }
    write(OUT / "package-manifest.json", package)
    write(
        EVIDENCE / "delivery-mesh-checks.json",
        {
            "status": "PASS",
            "designs": 138,
            "assembly_pieces": 780,
            "fit_coupons": 21,
            "mesh_pairs": mesh_checks,
            "general_self_intersection": "UNRUN",
        },
    )
    guide(package)
    shutil.copy2(PDF, OUT / PDF.name)
    return package


def finalize():
    assert (
        json.loads((OUT / "package-manifest.json").read_text())["assembly_pieces"]
        == 780
    )
    review = json.loads((EVIDENCE / "pdf-review.json").read_text())
    assert review["status"] == "PASS" and sha(PDF) == review["sha256"] == sha(
        OUT / PDF.name
    )
    files = sorted(
        p for p in OUT.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt"
    )
    for p in files:
        assert p.suffix.lower() in (".csv", ".txt", ".json", ".pdf", ".stl", ".3mf")
        if p.suffix in (".csv", ".txt", ".json"):
            assert "/Users/" not in p.read_text()
        if p.suffix == ".3mf":
            with ZipFile(p) as model:
                for entry in model.namelist():
                    if entry.endswith((".xml", ".model")):
                        assert b"/Users/" not in model.read(entry)
    sums = OUT / "SHA256SUMS.txt"
    sums.write_text(
        "".join(f"{sha(p)}  {p.relative_to(OUT).as_posix()}\n" for p in files)
    )
    files.append(sums)
    archive = PROJECT / "All-Plastic-PRINT-KIT-v3.zip"
    assert not archive.exists()
    with ZipFile(archive, "w", ZIP_DEFLATED, compresslevel=6) as z:
        for p in files:
            z.write(p, str(Path(OUT.name) / p.relative_to(OUT)))
    with ZipFile(archive) as z:
        assert z.testzip() is None and len(z.namelist()) == len(files)
        for name in z.namelist():
            assert not name.startswith("/") and ".." not in Path(name).parts
            source = OUT / Path(name).relative_to(OUT.name)
            assert hashlib.sha256(z.read(name)).hexdigest() == sha(source)
    desktop = Path.home() / "Desktop" / archive.name
    assert not desktop.exists()
    shutil.copy2(archive, desktop)
    assert sha(desktop) == sha(archive)
    result = {
        "status": "PASS",
        "archive": str(archive),
        "archive_sha256": sha(archive),
        "desktop_copy": str(desktop),
        "files": len(files),
        "designs": 138,
        "assembly_pieces": 780,
        "fit_coupons": 21,
        "printed_to_ship": 801,
        "stage_A": 73,
        "stage_B": 728,
        "metal_hardware_required": 0,
        "physical_fit": "PENDING",
        "uploaded_or_ordered": False,
    }
    write(EVIDENCE / "delivery-package.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--finalize", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            finalize()
            if args.finalize
            else {k: v for k, v in prepare().items() if k != "parts" and k != "meshes"}
        )
    )
