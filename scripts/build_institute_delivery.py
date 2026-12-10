#!/usr/bin/env python3
"""Local institute teaching brief and staged prototype print handoff."""

# ruff: noqa: E501
import csv
import hashlib
import json
import math
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from build_print_company_package import binary_stl  # noqa: E402

from aeroworkbench.domain.engine_printing import (  # noqa: E402
    EnginePrintSpec,
    case_modules,
)
from aeroworkbench.domain.export_validation import check_mesh, parse_mesh  # noqa: E402
from aeroworkbench.domain.institute_axial import teaching_definition  # noqa: E402

PROJECT = ROOT / "projects/private-jet-trainer/axial-institute-v2"
SOURCE = ROOT / "projects/cfm56-5b/print-kit"
NATIVE = PROJECT / "evidence/native-06/model"
OUT = PROJECT / "print-company-v2"
PDF = ROOT / "output/pdf/Axial-Institute-Teaching-and-Assembly.pdf"
FIRST = {
    **{
        name: 1
        for name in (
            "root-fit-male",
            "root-fit-socket-0.3",
            "root-fit-socket-0.4",
            "root-fit-socket-0.5",
        )
    },
    **{
        f"{row}-{piece}": (2 if piece == "retainer" else 1)
        for row in ("Fan", "HPC1", "HPT1")
        for piece in ("blade", "disk", "retainer")
    },
    **{
        name: 1
        for name in (
            "LP-shaft-front",
            "LP-shaft-rear",
            "HP-hollow-shaft",
            "HP-rear-locking-collar",
            "Driven-pulley-2-to-1",
        )
    },
    "LPCCase-quarter": 2,
    "LPC2-stator-quarter": 1,
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def csv_file(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def display(name):
    return "LP-handwheel" if name == "Driven-pulley-2-to-1" else name


def finalize_delivery():
    """Pin the reviewed local handoff and verify every archived byte."""
    manifest = json.loads((OUT / "package-manifest.json").read_text())
    assert len(manifest["parts"]) == 99
    assert manifest["assembly_pieces"] == 434
    assert manifest["ship_printed_pieces"] == 438
    assert sha(PDF) == sha(OUT / PDF.name)
    checks = json.loads((PROJECT / "evidence/delivery-mesh-checks.json").read_text())
    assert checks["status"] == "PASS" and checks["designs"] == 99
    for part in manifest["parts"]:
        for fmt in ("stl", "3mf"):
            assert sha(OUT / part["files"][fmt]) == part["sha256"][fmt]
    files = sorted(
        p for p in OUT.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt"
    )
    assert len([p for p in files if p.suffix == ".stl"]) == 99
    assert len([p for p in files if p.suffix == ".3mf"]) == 99
    for path in files:
        assert path.suffix.lower() in {".stl", ".3mf", ".csv", ".txt", ".json", ".pdf"}
        if path.suffix in {".csv", ".txt", ".json"}:
            assert "/Users/" not in path.read_text()
        if path.suffix == ".3mf":
            with ZipFile(path) as model_zip:
                for entry in model_zip.namelist():
                    if entry.endswith((".model", ".xml")):
                        assert b"/Users/" not in model_zip.read(entry)
    sums = OUT / "SHA256SUMS.txt"
    sums.write_text(
        "".join(f"{sha(p)}  {p.relative_to(OUT).as_posix()}\n" for p in files)
    )
    files.append(sums)
    archive = PROJECT / "Axial-Institute-PRINT-KIT-v2.zip"
    if archive.exists():
        raise FileExistsError("Preserve the existing reviewed archive")
    with ZipFile(archive, "w", ZIP_DEFLATED, compresslevel=6) as bundle:
        for path in files:
            bundle.write(path, str(Path(OUT.name) / path.relative_to(OUT)))
    with ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        expected = {str(Path(OUT.name) / p.relative_to(OUT)): sha(p) for p in files}
        assert set(bundle.namelist()) == set(expected)
        for name, digest in expected.items():
            assert not name.startswith("/") and ".." not in Path(name).parts
            assert hashlib.sha256(bundle.read(name)).hexdigest() == digest
    desktop = Path.home() / "Desktop" / archive.name
    if desktop.exists() and sha(desktop) != sha(archive):
        raise FileExistsError("Preserve the existing Desktop archive")
    shutil.copy2(archive, desktop)
    assert sha(desktop) == sha(archive)
    receipt = {
        "status": "PASS",
        "kind": "local package byte integrity and mesh-quantity checks; no physical print",
        "archive": str(archive),
        "archive_sha256": sha(archive),
        "desktop_copy": str(desktop),
        "files": len(files),
        "print_designs": 99,
        "assembly_pieces": 434,
        "printed_pieces_with_coupons": 438,
        "stage_A": 24,
        "stage_B": 414,
        "archived_bytes_verified": True,
        "physical_fit": "PENDING",
        "uploaded_or_ordered": False,
    }
    (PROJECT / "evidence/delivery-package.json").write_text(
        json.dumps(receipt, indent=2) + "\n"
    )
    return receipt


def profile_drawing():
    from reportlab.graphics.shapes import Drawing, Line, Polygon, String
    from reportlab.lib import colors

    spec = EnginePrintSpec()
    drawing = Drawing(500, 315)
    scale = 1.0
    ox = 20
    cy = 155

    def at(x, r):
        return ox + x * scale, cy + r * scale

    for module in case_modules(spec):
        x0, x1 = module.start * spec.length_mm, module.end * spec.length_mm
        for sign in (-1, 1):
            points = []
            for x, r in (
                (x0, module.inner0),
                (x1, module.inner1),
                (x1, module.inner1 + module.wall_mm),
                (x0, module.inner0 + module.wall_mm),
            ):
                points.extend(at(x, sign * r))
            drawing.add(
                Polygon(
                    points,
                    fillColor=colors.HexColor("#dbe3ec"),
                    strokeColor=colors.HexColor("#718298"),
                    strokeWidth=0.6,
                )
            )
    nozzle = teaching_definition()["core_nozzle"]
    for sign in (-1, 1):
        points = []
        for x, r in (
            (nozzle["start_mm"], nozzle["inlet_radius_mm"]),
            (nozzle["exit_mm"], nozzle["exit_radius_mm"]),
            (nozzle["exit_mm"], nozzle["exit_radius_mm"] + 3),
            (nozzle["start_mm"], nozzle["inlet_radius_mm"] + 3),
        ):
            points.extend(at(x, sign * r))
        drawing.add(
            Polygon(
                points,
                fillColor=colors.HexColor("#dbe3ec"),
                strokeColor=colors.HexColor("#718298"),
                strokeWidth=0.6,
            )
        )
    for section in teaching_definition()["sections"]:
        colour = colors.HexColor(
            "#287ab3" if section["role"] in ("fan", "lpc", "hpc") else "#ba6334"
        )
        for sign in (-1, 1):
            a, b = (
                at(section["x_mm"], sign * section["hub_mm"]),
                at(section["x_mm"], sign * section["tip_mm"]),
            )
            drawing.add(Line(*a, *b, strokeColor=colour, strokeWidth=2.1))
    drawing.add(
        Line(
            *at(15, 0),
            *at(spec.length_mm + 25, 0),
            strokeColor=colors.HexColor("#33485e"),
            strokeWidth=2.5,
        )
    )
    for text, x, y in (
        ("FAN", 75, 296),
        ("COMPRESSOR", 190, 248),
        ("COMBUSTOR", 285, 232),
        ("TURBINE", 370, 260),
        ("NOZZLE", 435, 240),
    ):
        drawing.add(
            String(
                x,
                y,
                text,
                fontName="Helvetica-Bold",
                fontSize=8,
                fillColor=colors.HexColor("#294663"),
                textAnchor="middle",
            )
        )
    drawing.add(
        String(
            10,
            11,
            "Nominal meridional schematic from CAD design parameters. Flanges/support details omitted.",
            fontSize=7.5,
            fillColor=colors.HexColor("#63758a"),
        )
    )
    return drawing


def guide(records, hardware):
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
            "Main",
            fontName="Helvetica",
            fontSize=9.3,
            leading=13,
            textColor=colors.HexColor("#1e3147"),
            spaceAfter=7,
        )
    )
    styles.add(
        ParagraphStyle(
            "Small",
            parent=styles["Main"],
            fontSize=7.6,
            leading=10,
            textColor=colors.HexColor("#62758a"),
        )
    )
    styles.add(
        ParagraphStyle(
            "TitleI",
            parent=styles["Main"],
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=26,
            spaceAfter=12,
        )
    )
    styles.add(
        ParagraphStyle(
            "SubI",
            parent=styles["Main"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=16,
            textColor=colors.HexColor("#216a98"),
            spaceBefore=10,
            spaceAfter=6,
        )
    )

    def p(text, style="Main"):
        return Paragraph(text, styles[style])

    def table(rows, widths):
        obj = Table(
            [[p(str(c), "Small") for c in row] for row in rows],
            colWidths=widths,
            repeatRows=1,
            hAlign="LEFT",
        )
        obj.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5edf5")),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#f4f7fa")],
                    ),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        return obj

    data = teaching_definition()
    comp = [s for s in data["sections"] if s["role"] in ("lpc", "hpc")]
    tur = [s for s in data["sections"] if s["role"] in ("hpt", "lpt")]
    story = [
        p("Axial engine teaching model", "TitleI"),
        p(
            "AVIATION INSTITUTE | REVISION 2 | ORIGINAL STUDENT-ASSEMBLY GEOMETRY",
            "Small",
        ),
        p(
            "A two-spool cutaway with 434 separate assembly pieces, including 252 individual rotor blades. Four additional root-fit coupons bring the prototype shipment to 438 printed pieces. There are 99 unique print designs."
        ),
        profile_drawing(),
        p("Read the changing engine form", "SubI"),
        table(
            [
                ["Section", "What the model shows"],
                [
                    "Fan and bypass",
                    "Large front fan and a separate bypass route around the core.",
                ],
                [
                    "4 LPC + 9 HPC stages",
                    "Alternating rotating blades and stationary vanes. The compressor annulus contracts stage by stage.",
                ],
                [
                    "Combustor",
                    "A wider double-wall chamber for the heat-addition lesson.",
                ],
                [
                    "1 HPT + 4 LPT stages",
                    "The turbine annulus expands as work is transferred to two independent shafts.",
                ],
                [
                    "Core nozzle",
                    "Four separate outer casing quarters form a final converging nozzle around the exhaust cone.",
                ],
            ],
            [105, 405],
        ),
        p(
            "This is a hand-turned educational prototype. Stage architecture is CFM56-style; profiles, internal blade counts and joints are original print-adapted choices. It is not production engine geometry or an operating engine.",
            "Small",
        ),
        PageBreak(),
    ]
    story += [
        p("Compression, expansion and shaft work", "TitleI"),
        p("Compression comes from rotor work", "SubI"),
        p(
            "Compressor rotors add energy to the flow. Pressure and temperature rise. As density rises, the annulus becomes smaller to keep axial velocity roughly steady. Narrowing the casing alone does not create a compressor. Stators redirect and diffuse the flow between rotating rows."
        ),
        p("Expansion does useful work", "SubI"),
        p(
            "Hot gas transfers energy to turbine blades and shafts. Total pressure and temperature decrease through the turbine. The increasing annulus accommodates the expanding flow. The final nozzle then converts remaining pressure energy into velocity; its contraction has a different purpose from compressor contraction."
        ),
        table(
            [
                ["Geometric station", "Blade span mm", "Nominal annulus mm2"],
                *[
                    [s["name"], f"{s['blade_span_mm']:.2f}", f"{s['annulus_mm2']:.1f}"]
                    for s in (comp[0], comp[-1], tur[0], tur[-1])
                ],
            ],
            [180, 150, 180],
        ),
        p(
            f"Compressor exit/inlet annulus: <b>{data['compressor_outlet_inlet_annulus_ratio']:.3f}</b>. Turbine exit/inlet annulus: <b>{data['turbine_outlet_inlet_annulus_ratio']:.3f}</b>. Areas use pi*(Rtip^2-Rhub^2) and exclude blade blockage. These are nominal geometry values, not pressure ratios.",
            "Small",
        ),
        p("Use the digital project", "SubI"),
        p(
            "Open the accepted assembly in AeroWorkbench. Components lists each physical part. Use the eye controls or Isolate to inspect a piece. Engine anatomy offers Cutaway, Complete casing, a stage table and Animate air path. Selecting a stage highlights its actual rotor disc."
        ),
        p(
            "Animate turns the linked LP components: fan, four LPC stages and four LPT stages. Select an HPC/HPT part to turn the independent HP spool. Pause stops motion; Reset pose returns to the engineering position. Uncheck Move connected parts to rotate one selected part around X, Y or Z."
        ),
        p(
            "Moving particles, pressure arrows and colours are teaching illustrations. Particle playback speed is not airspeed. No CFD pressure, mass flow, thrust, temperature field or efficiency has been solved. Visual motion leaves physical CAD placements unchanged.",
            "Small",
        ),
        p("Primary teaching references", "SubI"),
        p(
            '<link href="https://www.faa.gov/sites/faa.gov/files/03_amtp_ch1.pdf" color="#216a98">FAA Powerplant handbook, chapter 1</link>; <link href="https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/857224/Volume_03_Propulsion.pdf" color="#216a98">AP3456, chapters 3-6, 3-8 and 3-9</link>; NASA <link href="https://www.grc.nasa.gov/www/k-12/airplane/compth.html" color="#216a98">compressor</link> and <link href="https://www.grc.nasa.gov/WWW/K-12/BGP/powtrbth.html" color="#216a98">turbine thermodynamics</link>.',
            "Small",
        ),
        PageBreak(),
    ]
    stage = [r for r in records if r["phase_a_qty"]]
    story += [
        p("Staged prototype printing", "TitleI"),
        p(
            "Use PRINT_ORDER.csv as the quantity authority. Each STL/3MF contains one piece; the two formats are alternatives. All coordinates are millimetres, 100% scale. Do not print a full set of every format."
        ),
        p("Starting process", "SubI"),
        p(
            "FDM PETG; 0.4 mm nozzle; 0.20 mm layers; four walls where geometry permits. Use solid roots, sleeves, collars and thin retainers. Supplied 3MF/STL orientations are bed-ready. Allow supports/brims for airfoils, sleeves and overhangs after inspecting the actual sliced paths. The assumed printer envelope is 220 x 220 x 250 mm. These are unmeasured starting choices."
        ),
        p("Stage A: 24 pieces first", "SubI"),
        table(
            [
                ["Sample part", "Qty"],
                *[[display(r["source_name"]), r["phase_a_qty"]] for r in stage],
            ],
            [450, 60],
        ),
        p(
            "Stage A contains 20 real production pieces and four coupons. Check fan/compressor/turbine roots, shafts, collar retention, real screw/nut/head envelopes, case seam alignment and stator seating. Record measurements/photos. If any interface binds, revise the matched CAD parts before continuing. Do not scale one part to force a fit.",
            "Small",
        ),
        p("Stage B: 414 remaining pieces", "SubI"),
        p(
            "After customer approval, print only column B. Reuse the 20 accepted production samples. Final shipment: 434 assembly pieces plus four coupons = 438 printed pieces. Return separate labelled bags. No glue or supplier preassembly."
        ),
        PageBreak(),
    ]
    story += [
        p("Assembly and hardware planning", "TitleI"),
        p("Assembly sequence", "SubI"),
        p(
            "1. Approve the root/shaft/case fit samples. Sort every bag by the CSV ID and stage name. Deburr support scars without changing root flanks."
        ),
        p(
            "2. Build each of the 19 rotors on the bench: matching disc, individually inserted blades and the two retaining rings. Use three through fasteners per rotor. Inspect fastener heads/nuts for clearance to the neighbouring stationary row."
        ),
        p(
            "3. Assemble the two LP shaft sections and spinner. Add fan/LPC rotors and stationary support quarters in axial order. Slide HPC rotors onto the hollow HP shaft; HPT connects to that same shaft."
        ),
        p(
            "4. Seat keyed stationary quarters in the LPC/HPC cases. Install the split combustor, HPT/LPT rows and rear bearing quarters. LP turbines connect to the LP shaft; stationary vanes remain fixed."
        ),
        p(
            "5. Fit the exhaust-cone quarters, then the four outer CoreNozzle quarters. The added front flange shares the aft turbine mounting pattern, beyond the exhaust-cone spokes. Fit the LP sleeve and handwheel; no motor/belt is supplied."
        ),
        p(
            "6. Close case seams, seat the model on both saddles and attach them to a rigid board. Check independent hand rotation slowly and unloaded. Stop and correct binding before any demonstration."
        ),
        p("Nominal hardware schedule - confirm on fit samples", "SubI"),
        table(
            [
                ["Hardware", "Qty", "Nominal use"],
                *[[r["item"], r["quantity"], r["use"]] for r in hardware],
            ],
            [200, 40, 270],
        ),
        p(
            "Lengths/head styles, nut access, thread engagement and set-screw retention remain prototype assumptions. The M3/M2 pilots are unthreaded; establish a suitable tapping/retention method on the sample parts. Board fastener length depends on the actual board. Quote hardware separately; do not procure the full set until sample interfaces are accepted.",
            "Small",
        ),
        p("Digital evidence and physical boundary", "SubI"),
        p(
            "Native source geometry, rigid placements, the added nozzle interfaces, print-mesh topology and fresh-process reopening have separate receipts. These do not establish physical printed strength, balance, wear, retention or useful airflow. The kit is for hand turning; visual RPM is not a qualified operating speed.",
            "Small",
        ),
    ]

    def page(canvas, doc):
        w, h = A4
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#d4e0ed"))
        canvas.line(42, h - 36, w - 42, h - 36)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#6a7e96"))
        canvas.drawString(
            42, h - 26, "AEROWORKBENCH | AXIAL INSTITUTE | REVISION 2 | 21 NOV 2026"
        )
        canvas.drawString(
            42,
            23,
            "Original educational prototype - physical fits and operation remain unverified",
        )
        canvas.drawRightString(w - 42, 23, str(doc.page))
        canvas.restoreState()

    PDF.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(
        str(PDF),
        pagesize=A4,
        leftMargin=42,
        rightMargin=42,
        topMargin=53,
        bottomMargin=42,
        title="Axial institute teaching and assembly guide",
        author="AeroWorkbench",
    ).build(story, onFirstPage=page, onLaterPages=page)


def main():
    native = json.loads((PROJECT / "evidence/native-06/result.json").read_text())
    reopen = json.loads((PROJECT / "evidence/native-07/result.json").read_text())
    assert native["status"] == reopen["status"] == "PASS"
    model = NATIVE / "Axial-Institute-accepted-assembly.FCStd"
    assert sha(model) == native["native_sha256"] == reopen["source_sha256"]
    with ZipFile(model) as archive:
        tree = ET.fromstring(archive.read("Document.xml"))
        node = tree.find(
            "./ObjectData/Object[@name='AeroPrintManifest']/Properties/Property[@name='ManifestJSON']/String"
        )
        manifest = json.loads(node.get("value"))
    assert len(manifest["parts"]) == 99 and not OUT.exists()
    OUT.mkdir(parents=True)
    records = []
    checks = []
    for i, part in enumerate(manifest["parts"], 1):
        source = (NATIVE if part.get("new_part") else SOURCE) / part["file"]
        assert sha(source) == part["sha256"]
        raw = parse_mesh(source.read_bytes(), "3mf")
        before = check_mesh(raw)
        assert before.passed
        name = part["name"]
        coupon = part["role"] == "coupon"
        total = part["quantity"]
        a = FIRST.get(name, 0)
        b = total - a
        assert 0 <= a <= total
        branch = "FIT_COUPONS" if coupon else "PRINT_PARTS"
        stem = f"A{i:03d}-{display(name)}__QTY-{total:02d}"
        files = {}
        for fmt in ("3mf", "stl"):
            target = OUT / branch / fmt.upper() / (stem + "." + fmt)
            target.parent.mkdir(parents=True, exist_ok=True)
            if fmt == "3mf":
                shutil.copy2(source, target)
            else:
                binary_stl(raw, target)
            files[fmt] = str(target.relative_to(OUT))
        after = check_mesh(parse_mesh((OUT / files["stl"]).read_bytes(), "stl"))
        assert after.passed and after.facets == before.facets
        delta = max(
            abs(x - y)
            for a0, b0 in zip(before.bounds_mm, after.bounds_mm)
            for x, y in zip(a0, b0)
        )
        assert delta < 1e-4 and math.isclose(
            sum(before.signed_volumes_mm3), sum(after.signed_volumes_mm3), rel_tol=1e-5
        )
        record = {
            "id": f"A{i:03d}",
            "name": display(name),
            "source_name": name,
            "assembly_qty": 0 if coupon else total,
            "coupon_qty": total if coupon else 0,
            "phase_a_qty": a,
            "phase_b_qty": b,
            "ship_qty": total,
            "files": files,
            "sha256": {fmt: sha(OUT / path) for fmt, path in files.items()},
        }
        records.append(record)
        checks.append(
            {
                "id": record["id"],
                "stl_passed": True,
                "facets": after.facets,
                "bounds_delta_mm": delta,
                "source_3mf_sha256": part["sha256"],
                "self_intersection_checked": False,
            }
        )
    assert (
        sum(r["assembly_qty"] for r in records),
        sum(r["coupon_qty"] for r in records),
        sum(r["phase_a_qty"] for r in records),
        sum(r["phase_b_qty"] for r in records),
    ) == (434, 4, 24, 414)
    csv_file(
        OUT / "PRINT_ORDER.csv",
        [
            {
                "part_id": r["id"],
                "part": r["name"],
                "assembly_qty": r["assembly_qty"],
                "coupon_qty": r["coupon_qty"],
                "stage_A_first": r["phase_a_qty"],
                "stage_B_after_approval": r["phase_b_qty"],
                "total_ship": r["ship_qty"],
                "stl_file": r["files"]["stl"],
                "3mf_alternative": r["files"]["3mf"],
                "cad_part_name": r["source_name"],
            }
            for r in records
        ],
    )
    hardware = [
        {"item": "M3 x 25 through screw", "quantity": 3, "use": "Fan rotor retainers"},
        {
            "item": "M3 x 20 through screw",
            "quantity": 13,
            "use": "12 LPC retainers + 1 spinner pin",
        },
        {
            "item": "M3 x 16 through screw",
            "quantity": 50,
            "use": "42 other rotor retainers + 4 LPC support bosses + 4 aft nozzle/cone stack",
        },
        {
            "item": "M3 x 12 through screw",
            "quantity": 88,
            "use": "72 case seam pairs + 16 other axial flange joints",
        },
        {
            "item": "M3 x 35 through screw",
            "quantity": 8,
            "use": "Inner combustor radial supports",
        },
        {
            "item": "Regular M3 nut",
            "quantity": 162,
            "use": "One per through screw; real envelopes need fit approval",
        },
        {
            "item": "M3 grub screw - length fit trial",
            "quantity": 1,
            "use": "LP handwheel pilot; tapping/retention unverified",
        },
        {
            "item": "M2 grub screw - length fit trial",
            "quantity": 1,
            "use": "HP rear collar pilot; tapping/retention unverified",
        },
        {
            "item": "M4 board fastener - length by board",
            "quantity": 8,
            "use": "Two stands; board, washers and nuts separately sized",
        },
    ]
    csv_file(OUT / "HARDWARE_FIT_PLAN.csv", hardware)
    csv_file(
        OUT / "FIT_MEASUREMENTS.csv",
        [
            {
                "interface": x,
                "actual_mm": "",
                "free_motion_or_fit": "",
                "photo_or_notes": "",
            }
            for x in (
                "Fan root and retainers",
                "HPC root and retainers",
                "HPT fir-tree root and retainers",
                "LP split shaft",
                "HP hollow shaft and collar",
                "Retainer screw head/nut envelope",
                "Case seam and stator seating",
                "Nozzle front flange stack",
            )
        ],
    )
    (OUT / "00_START_HERE.txt").write_text(
        "AXIAL INSTITUTE REVISION 2 - PROTOTYPE PRINT HANDOFF\n\n434 assembly pieces + 4 coupons = 438 printed pieces.\nStage A:24 pieces (20 real production samples + 4 coupons).\nStage B:414 remaining after fit approval; reuse approved production samples.\nUse PRINT_ORDER.csv and ONE format per part, STL or3MF.\nMillimetres,100%scale; supplied files are bed-oriented.\nRead the teaching/assembly PDF. Hardware list is a provisional fit plan.\nShip separate labelled parts, no glue or preassembly.\nPhysical fits,strength,fastener retention and useful airflow are unverified.\n"
    )
    (OUT / "MESSAGE_TO_PRINTER.txt").write_text(
        "Hello,\nPlease quote one unassembled axial institute revision2 prototype kit.\nUse PRINT_ORDER.csv; STL/3MF folders are alternative formats, not duplicate orders.\nQuote PETG FDM at100%millimetre scale, supplied bed orientations.\nFirst quote/print Stage A24 pieces after I accept the quote; send fit photos and measurements.\nQuote the remaining Stage B414 separately and do not start it until I approve sample fits.\nReuse the20 accepted production samples. Return438 printed pieces including4 coupons, bagged by ID.\nPlease review actual sliced supports, small roots, shaft bores and real fastener head/nut clearances.\nHardware lengths/heads and thread retention are provisional: propose changes before full production.\nQuote optional hardware and shipping separately; no glue or preassembly.\nShipping destination:[add city/country/address for quote].\nDo not begin printing until I accept your quote. Thank you.\n"
    )
    guide(records, hardware)
    shutil.copy2(PDF, OUT / "Axial-Institute-Teaching-and-Assembly.pdf")
    manifest_out = {
        "revision": "axial-institute-v2",
        "units": "mm",
        "scale_percent": 100,
        "assembly_pieces": 434,
        "coupons": 4,
        "stage_A": 24,
        "stage_B": 414,
        "ship_printed_pieces": 438,
        "native_source_sha256": native["native_sha256"],
        "physical_fit": "PENDING",
        "hardware_schedule": "Provisional fit plan; actual fastener envelopes and retention unverified",
        "parts": records,
    }
    (OUT / "package-manifest.json").write_text(
        json.dumps(manifest_out, indent=2) + "\n"
    )
    (PROJECT / "evidence/delivery-mesh-checks.json").write_text(
        json.dumps({"status": "PASS", "designs": 99, "parts": checks}, indent=2) + "\n"
    )
    public = PROJECT / "model/Axial-Institute-accepted-assembly.FCStd"
    public.parent.mkdir(parents=True, exist_ok=True)
    assert not public.exists()
    shutil.copy2(model, public)
    finalize_delivery()
    print(
        json.dumps(
            {
                "status": "PASS",
                "folder": str(OUT),
                "pdf": str(PDF),
                "designs": 99,
                "assembly_parts": 434,
                "stage_A": 24,
                "stage_B": 414,
                "printed_to_ship": 438,
            }
        )
    )


if __name__ == "__main__":
    main()
