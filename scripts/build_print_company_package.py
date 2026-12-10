#!/usr/bin/env python3
"""Local supplier handoff from validated v3 exports; no CAD job or upload."""
# ruff: noqa: E501 -- authored supplier paragraphs intentionally remain whole.

import csv
import hashlib
import json
import math
import shutil
import struct
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.domain.export_validation import (  # noqa: E402
    check_mesh,
    parse_mesh,
    step_length_unit,
)

SOURCE = ROOT / "projects/coursework-variant1/print-kit-v2/low-metal-v3"
OUT = ROOT / "projects/coursework-variant1/print-company-v3"
PDF = ROOT / "output/pdf/Variant1-Print-and-Assembly-Brief.pdf"

NAMES = {
    "01-base-and-guide": ("01", "Base, guide and latch tracks"),
    "02-crank-wheel-AB": ("02", "Crank wheel AB"),
    "03-connecting-link-BC": ("03", "Connecting link BC"),
    "04-bell-crank-CDE": ("04", "Rigid V-shaped CDE lever"),
    "05-output-link-EF": ("05", "Output link EF"),
    "06-captive-slider-F": ("06", "Captive slider F"),
    "07-removable-guide-stop": ("07", "Squeeze-release guide stop"),
    "08-bushing-short": ("08S", "Short bearing sleeve"),
    "08-bushing-long": ("08L", "Long bearing sleeve"),
    "09-interlink-spacer": ("09", "Interlink spacer"),
    "10-printed-thrust-washer": ("10", "Lower printed thrust washer"),
    "11-visible-bearing-collar": ("11", "Stepped plain-bearing collar"),
    "TEST-guide-clearance-coupon": ("TG", "Guide fit coupon"),
    "TEST-pivot-clearance-coupon": ("TP", "Pivot bore coupon"),
    "TEST-latch-fit-coupon": ("TL", "Latch track/catch coupon"),
}
PHASE_A = {"06", "07", "08S", "08L", "10", "11", "TG", "TP", "TL"}
ORDER = {
    name: i
    for i, name in enumerate(
        (
            "01",
            "02",
            "03",
            "04",
            "05",
            "06",
            "07",
            "08S",
            "08L",
            "09",
            "10",
            "11",
            "TG",
            "TP",
            "TL",
        )
    )
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def csv_file(path, fields, records):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        writer.writerows(records)


def binary_stl(triangles, path):
    raw = bytearray(
        b"AWB Variant1 V3 | UNITS mm | quantities in PRINT_ORDER.csv".ljust(80, b" ")
    )
    assert len(raw) == 80
    raw.extend(struct.pack("<I", len(triangles)))
    for a, b, c in triangles:
        u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
        n = (
            u[1] * v[2] - u[2] * v[1],
            u[2] * v[0] - u[0] * v[2],
            u[0] * v[1] - u[1] * v[0],
        )
        length = math.sqrt(sum(x * x for x in n))
        assert length > 0
        raw.extend(struct.pack("<12fH", *(x / length for x in n), *a, *b, *c, 0))
    path.write_bytes(raw)


def create_pdf(records, hardware):
    from PIL import Image as PILImage
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import (
        Image,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    PDF.parent.mkdir(parents=True, exist_ok=True)
    blue, ink, grey = (
        colors.HexColor("#2455a8"),
        colors.HexColor("#15263c"),
        colors.HexColor("#65758a"),
    )
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            "TitleV3",
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=26,
            textColor=ink,
            spaceAfter=10,
        )
    )
    styles.add(
        ParagraphStyle(
            "SectionV3",
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=16,
            textColor=blue,
            spaceBefore=12,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            "BodyV3",
            fontName="Helvetica",
            fontSize=9.4,
            leading=13,
            textColor=ink,
            spaceAfter=7,
        )
    )
    styles.add(
        ParagraphStyle(
            "SmallV3",
            fontName="Helvetica",
            fontSize=8,
            leading=10.5,
            textColor=grey,
            spaceAfter=5,
        )
    )
    styles.add(
        ParagraphStyle(
            "CellV3", fontName="Helvetica", fontSize=8.8, leading=11, textColor=ink
        )
    )

    def p(text, style="BodyV3"):
        return Paragraph(text, styles[style])

    story = []

    def table(rows, widths, header=True):
        values = [[p(str(cell), "CellV3") for cell in row] for row in rows]
        t = Table(
            values, colWidths=widths, hAlign="LEFT", repeatRows=1 if header else 0
        )
        commands = [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LINEBELOW", (0, 0), (-1, 0), 0.7, colors.HexColor("#ccd7e5")),
        ]
        if header:
            commands.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eaf0f9")))
        commands.append(
            (
                "ROWBACKGROUNDS",
                (0, 1),
                (-1, -1),
                [colors.white, colors.HexColor("#f6f8fb")],
            )
        )
        t.setStyle(TableStyle(commands))
        return t

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(grey)
        canvas.drawString(
            36,
            817,
            "AEROWORKBENCH  |  VARIANT 1 / LOW-METAL REVISION 3  |  19 NOV 2026",
        )
        canvas.setStrokeColor(colors.HexColor("#dfe6ef"))
        canvas.line(36, 806, 559, 806)
        canvas.drawString(
            36,
            24,
            "Prototype handoff - supplier review and fit approval before full production",
        )
        canvas.drawRightString(559, 24, str(doc.page))
        canvas.restoreState()

    story += [
        p("Print order + assembly brief", "TitleV3"),
        p(
            "<b>One complete kit, delivered unassembled.</b> Revision 3 uses 26 printed assembly pieces and 12 off-the-shelf metal fasteners. Print three additional fit coupons. This package supersedes earlier triangular-brace and higher-metal kits."
        ),
        table(
            [
                ["Assembly plastic", "Fit coupons", "Metal hardware"],
                ["26 pieces / 12 designs", "3 pieces / 3 designs", "6 screws + 6 nuts"],
            ],
            [174, 174, 175],
        ),
        p("Quantities and staged printing", "SectionV3"),
        p(
            "<b>A:</b> Print nine fit-stage pieces first (six real assembly pieces plus three coupons). Report fits, photos and measurements. <b>B:</b> After customer approval, print the remaining 20 pieces. Reuse the six approved samples: the final shipment is <b>29 printed pieces including coupons</b>, not 26 plus another full set."
        ),
    ]
    rows = [["Bag ID", "Part", "A", "B", "In model"]]
    rows += [
        [
            r["id"],
            r["description"],
            r["phase_a_qty"],
            r["phase_b_qty"],
            r["assembly_qty"],
        ]
        for r in records
    ]
    rows += [["TOTAL", "29 printed pieces shipped, including 3 coupons", 9, 20, 26]]
    story += [
        table(rows, [49, 327, 44, 44, 59]),
        Spacer(1, 8),
        p(
            "Use PRINT_ORDER.csv as the order quantity list. STL, 3MF and STEP are alternative formats of the same designs: choose one format per part. Each file contains one piece, even when its name says QTY-06. STL coordinates are millimetres; use 100% scale."
        ),
        p(
            "Quote Stage A, Stage B, optional hardware supply and shipping separately. Base quote: one standard PETG colour. Quote six contrasting teal collars as an optional colour surcharge. Do not start production until the customer accepts the quote.",
            "SmallV3",
        ),
        PageBreak(),
    ]

    story += [
        p("Supplier process + fit checks", "TitleV3"),
        table(
            [
                ["Item", "Requested starting specification"],
                [
                    "Process / material",
                    "FDM/FFF PETG. Propose any material/process change for review before printing.",
                ],
                [
                    "Layer / nozzle",
                    "0.20 mm layers; 0.4 mm nozzle. Confirm thin features survive the actual sliced toolpaths.",
                ],
                [
                    "Walls / fill",
                    "Four walls where geometry permits; five top/bottom layers; 25% infill for base/links. Solid sleeves, spacers, washers, collars and latch arms.",
                ],
                [
                    "Orientation",
                    "Use supplied STL/3MF bed orientation. Latch crossbar and full arm lengths on bed, feet upward; slider flange down; sleeve bores vertical; collar cups upward.",
                ],
                [
                    "Finishing",
                    "Deburr first-layer flare and strings. Keep sliding/bearing faces clean. Propose dimensional rework rather than silently changing clearances.",
                ],
                [
                    "Largest part",
                    "Base: approximately 201.5 x 176.3 x 11.6 mm. Allow extra bed space for the supplier's brim/exclusion zones.",
                ],
            ],
            [91, 432],
        ),
        p("Record these nominal dimensions", "SectionV3"),
        p(
            "QC_MEASUREMENTS.csv has blank measurement fields. These are design nominals, not a claim of printer tolerance. Supplier must state achievable accuracy and demonstrate the functional fits."
        ),
        table(
            [
                ["Feature", "Nominal mm"],
                ["Pivot hole / sleeve outside / sleeve bore", "8.3 / 7.8 / 4.4"],
                ["Short / long sleeve length", "4.4 / 14.4"],
                ["Interlink spacer / lower washer thickness", "5.6 / 1.0"],
                ["Collar outside / seat / raised rim", "13.6 / 1.0 / 1.4"],
                [
                    "Small collar rim wall / axial running gap per link face",
                    "0.9 minimum / 0.2 nominal",
                ],
            ],
            [365, 158],
        ),
        p("Fit-stage acceptance", "SectionV3"),
        p(
            "Check the actual sleeve in the pivot coupon, slider in the guide coupon, and stop in the latch coupon. The sleeve must turn without a press fit; the slider must move freely and remain captured. Both stop hooks must release by hand and retain the stop when released. Check collar seating with the intended M4 nut and screw. Keep the approved process for Stage B and send photos/measurements before proceeding."
        ),
        p("Hardware to supply separately (or confirm customer-supplied)", "SectionV3"),
        table(
            [
                ["Item", "Qty", "Required envelope"],
                *[[h["description"], h["quantity"], h["envelope"]] for h in hardware],
            ],
            [215, 35, 273],
        ),
        p(
            "Prototype status: digital solids/meshes and sampled motion/insertion checks pass. Physical fit, latch elasticity/retention/fatigue, creep and wear are untested. This is a hand-operated teaching model, not a powered or load-rated mechanism.",
            "SmallV3",
        ),
        p(
            'Material/process references: <link href="https://help.prusa3d.com/article/petg_2059" color="#2455a8">Prusa PETG guidance</link>; <link href="https://www.hubs.com/knowledge-base/how-design-snap-fit-joints-3d-printing/" color="#2455a8">Protolabs snap-fit guidance</link>. Process and material affect fit; generic guidance does not validate this model.',
            "SmallV3",
        ),
        PageBreak(),
    ]

    image_path = SOURCE / "assembly-preview.png"
    iw, ih = PILImage.open(image_path).size
    factor = min(245 / iw, 170 / ih)
    preview = Image(str(image_path), width=iw * factor, height=ih * factor)
    diagram_text = p(
        "<b>Source links</b><br/>1 = AB crank; 2 = BC; 3 = rigid V-shaped CDE; 4 = EF; 5 = F slider.<br/><br/>D is fixed in position. CD and DE move together at 50 degrees.<br/><br/>Lower links: Z10-14 mm.<br/>Upper links: Z20-24 mm.<br/>Nominal slider stroke: 24.5 mm.<br/><br/>Image colours identify parts; physical colours depend on the agreed quote."
    )
    story += [
        p("Owner assembly checklist", "TitleV3"),
        Table([[preview, diagram_text]], colWidths=[265, 258]),
        p("1. Identify and inspect", "SectionV3"),
        p(
            "Use the bag IDs and PRINT_ORDER.csv. Check fit-stage pieces first. Keep the six M4 screws and six regular nuts separate from printed pieces. The teal-looking collars are printed plain-bearing parts, not ball bearings."
        ),
        p("2. Build the B / C / E / F joints", "SectionV3"),
        p(
            "Use a long sleeve at each joint. The lower members are 02 / 04 / 04 / 06 and the upper members are 03 / 03 / 05 / 05. Put a 5.6 mm spacer between layers. At B/C/E, insert an M4x25 screw from below through one printed lower washer and the sleeve. At F, omit the lower washer: the button head bears directly on the sleeve and clears the guide."
        ),
        p("3. Seat the upper collars and nuts", "SectionV3"),
        p(
            "Place a stepped collar above each upper link, cup upward, and seat the regular M4 nut inside it. Tighten against the sleeve while checking free rotation; the moving links must remain free."
        ),
        p("4. Install F, then the grounded A / D pivots", "SectionV3"),
        p(
            "With the stop removed, slide F endwise into the open guide. Install the two M4x16 screws from beneath the base. Use short sleeves at A/D, with the crank and V lever on them, then collars and nuts above. Check full nut engagement and free movement."
        ),
        p("5. Fit the printed guide stop", "SectionV3"),
        p(
            "Drop its dovetail feet into the enlarged launch pockets 26 mm behind the final position. Squeeze both side hooks inward, slide 26 mm toward the guide, then release. Check that the stop cannot lift or slide back. To remove: squeeze, slide back to the pockets, then lift."
        ),
        p("6. Hand-check one complete revolution", "SectionV3"),
        p(
            "Turn the wheel slowly, unloaded. Check free joints, collar/spacer seating and slider motion. Stop and correct binding before further use. Source motion is preserved, but physical operation remains to be demonstrated."
        ),
        p(
            "Supplier packing: return all parts unassembled. Bag each ID with its quantity label; protect the base from bending and protect the two latch arms. Include the coupons, QC results and any separately agreed metal hardware. Full English/Armenian guides and exploded reference are in ASSEMBLY_REFERENCE.",
            "SmallV3",
        ),
    ]
    doc = SimpleDocTemplate(
        str(PDF),
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=47,
        bottomMargin=40,
        title="Variant1 revision3 - print order and assembly",
        author="AeroWorkbench",
    )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def main():
    source = json.loads((SOURCE / "print-set.json").read_text())
    assert source["interfaces"]["design_revision"] == 3
    assert (
        source["printed_assembly_parts"] == 26 and source["metal_assembly_parts"] == 12
    )
    if OUT.exists():
        raise SystemExit("Output already exists; preserve it before rebuilding")
    OUT.mkdir(parents=True)
    records, validations = [], []
    for part in sorted(source["parts"], key=lambda p: ORDER[NAMES[p["name"]][0]]):
        ident, description = NAMES[part["name"]]
        coupon = part["coupon"]
        final = 0 if coupon else part["quantity"]
        phase_a = int(ident in PHASE_A)
        phase_b = final - phase_a if not coupon else 0
        branch = "FIT_COUPONS" if coupon else "PRINT_PARTS"
        stem = part["name"] + f"__QTY-{part['quantity']:02d}"
        mesh_raw = (SOURCE / part["file"]).read_bytes()
        assert hashlib.sha256(mesh_raw).hexdigest() == part["sha256"]
        triangles = parse_mesh(mesh_raw, "3mf")
        original = check_mesh(triangles)
        assert original.passed
        step = SOURCE / part["step_file"]
        assert (
            digest(step) == part["step_sha256"]
            and step_length_unit(step.read_bytes()) == "mm"
        )
        files = {}
        for fmt in ("stl", "3mf", "step"):
            target = OUT / branch / fmt.upper() / (stem + "." + fmt)
            target.parent.mkdir(parents=True, exist_ok=True)
            if fmt == "stl":
                binary_stl(triangles, target)
            else:
                shutil.copy2(SOURCE / part["file"] if fmt == "3mf" else step, target)
            files[fmt] = str(target.relative_to(OUT))
        stl = check_mesh(parse_mesh((OUT / files["stl"]).read_bytes(), "stl"))
        assert stl.passed and stl.facets == original.facets
        delta = max(
            abs(a - b)
            for aa, bb in zip(original.bounds_mm, stl.bounds_mm)
            for a, b in zip(aa, bb)
        )
        assert delta < 1e-4
        assert math.isclose(
            sum(stl.signed_volumes_mm3), sum(original.signed_volumes_mm3), rel_tol=1e-5
        )
        records.append(
            {
                "id": ident,
                "name": part["name"],
                "description": description,
                "assembly_qty": final,
                "phase_a_qty": phase_a,
                "phase_b_qty": phase_b,
                "coupon": coupon,
                "dimensions_mm": part["dimensions_mm"],
                "files": files,
                "sha256": {fmt: digest(OUT / f) for fmt, f in files.items()},
            }
        )
        validations.append(
            {
                "id": ident,
                "source_3mf_sha256": part["sha256"],
                "stl_check": asdict(stl),
                "stl_passed": stl.passed,
                "stl_max_bound_change_mm": delta,
                "step_units": "mm",
                "self_intersection_checked": False,
            }
        )
    assert (
        sum(r["assembly_qty"] for r in records),
        sum(r["phase_a_qty"] for r in records),
        sum(r["phase_b_qty"] for r in records),
    ) == (26, 9, 20)
    rows = [
        {
            "part_id": r["id"],
            "description": r["description"],
            "final_assembly_qty": r["assembly_qty"],
            "phase_A_print_qty": r["phase_a_qty"],
            "phase_B_after_approval_qty": r["phase_b_qty"],
            "ship_qty_including_coupons": r["phase_a_qty"] + r["phase_b_qty"],
            "stl_file": r["files"]["stl"],
            "3mf_alternative": r["files"]["3mf"],
            "step_alternative": r["files"]["step"],
            "size_x_mm": round(r["dimensions_mm"][0], 3),
            "size_y_mm": round(r["dimensions_mm"][1], 3),
            "size_z_mm": round(r["dimensions_mm"][2], 3),
        }
        for r in records
    ]
    csv_file(OUT / "PRINT_ORDER.csv", list(rows[0]), rows)
    hardware = [
        {
            "description": "M4x16 low button-head screw",
            "quantity": 2,
            "location": "A and D",
            "envelope": "Head <=7.6 mm diameter, <=2.2 mm high",
        },
        {
            "description": "M4x25 low button-head screw",
            "quantity": 4,
            "location": "B, C, E, F",
            "envelope": "Head <=7.6 mm diameter, <=2.2 mm high",
        },
        {
            "description": "Regular M4 hex nut",
            "quantity": 6,
            "location": "All six pivots",
            "envelope": "7 mm across flats, <=3.2 mm thick",
        },
    ]
    csv_file(OUT / "HARDWARE_NOT_FOR_PRINT.csv", list(hardware[0]), hardware)
    qc = [
        ("Pivot hole", 8.3),
        ("Sleeve OD", 7.8),
        ("Sleeve ID", 4.4),
        ("Short sleeve length", 4.4),
        ("Long sleeve length", 14.4),
        ("Spacer length", 5.6),
        ("Lower washer thickness", 1),
        ("Collar nut-seat thickness", 1),
        ("Collar OD", 13.6),
    ]
    csv_file(
        OUT / "QC_MEASUREMENTS.csv",
        ["feature", "nominal_mm", "actual_mm", "notes"],
        [{"feature": n, "nominal_mm": v, "actual_mm": "", "notes": ""} for n, v in qc],
    )
    ref = OUT / "ASSEMBLY_REFERENCE"
    ref.mkdir()
    for name in (
        "README.md",
        "README-hy.md",
        "assembly-preview.png",
        "exploded-preview.png",
    ):
        shutil.copy2(SOURCE / name, ref / name)
    guide = ref / "README.md"
    text = guide.read_text()
    a, b = text.index("## Open and move"), text.index("## Print quantities")
    text = text[:a] + text[b:]
    a, b = (
        text.index("Native receipts and the original"),
        text.index("Design references:"),
    )
    text = text[:a] + text[b:]
    guide.write_text(
        "Manufacturing/assembly copy. App source, native documents and executable macros are retained by the designer. Use the package PDF and CSV as the supplier order.\n\n"
        + text
    )
    guide_hy = ref / "README-hy.md"
    text_hy = guide_hy.read_text()
    a, b = text_hy.index("Բացեք հարակից"), text_hy.index("Նախ փորձարկեք")
    guide_hy.write_text(
        text_hy[:a]
        + "Տպման քանակների համար տեսեք [PRINT_ORDER.csv](../PRINT_ORDER.csv)-ը, "
        "իսկ հավաքման քայլերի համար՝ [ուղեցույցը](../00-Print-and-Assembly-Brief.pdf)։ "
        "STL/3MF/STEP տարբերակները նույն մասերի այլընտրանքային ձևաչափերն են. "
        "օգտագործեք միայն մեկ ձևաչափ։ Չափերը միլիմետրերով են, մասշտաբը՝ 100%։\n\n"
        + text_hy[b:]
    )
    (OUT / "00_START_HERE.txt").write_text(
        "VARIANT1 LOW-METAL V3 - ONE UNASSEMBLED KIT\n\n"
        "Read 00-Print-and-Assembly-Brief.pdf and PRINT_ORDER.csv first.\n"
        "26 printed assembly pieces +3 coupons =29 printed pieces to ship.\n"
        "Stage A:9 fit-stage pieces; Stage B:20 remaining after customer approval.\n"
        "Choose ONE file format per part. STL/3MF/STEP folders are alternatives.\n"
        "Every file contains one design; use CSV quantities, not one copy per file.\n"
        "All dimensions are millimetres, 100% scale. Preserve supplied bed orientation.\n"
        "Base quote: FDM PETG, one colour. Quote hardware/optional teal collars/shipping separately.\n"
        "Ship unassembled, bagged by part ID. Do not print the metal hardware list.\n"
        "This is a prototype; physical fit/latch life remain untested.\n",
        encoding="utf-8",
    )
    (OUT / "MESSAGE_TO_PRINTER.txt").write_text(
        "Hello,\n\nPlease quote one complete unassembled Variant1 revision3 mechanism kit from this package.\n"
        "The final model uses 26 printed pieces and 12 off-the-shelf metal items.\n"
        "Please use PRINT_ORDER.csv and the attached PDF, not one copy of every format.\n"
        "Quote Stage A (9 printed fit/sample pieces), Stage B (20 remaining pieces),\n"
        "optional supply of the listed M4 screws/nuts, and shipping separately.\n"
        "Use PETG FDM at 100% millimetre scale with the supplied orientations.\n"
        "Please confirm your process can reproduce the 0.9 mm collar rim and the\n"
        "sliding/snap-fit/bearing interfaces, and state achievable dimensional accuracy.\n"
        "After the quote is approved, please produce Stage A and send photos, measurements\n"
        "and fit-check results for approval before Stage B. Reuse approved assembly samples.\n"
        "Return all 29 printed pieces (including coupons) unassembled and labelled by ID.\n"
        "I will assemble it myself. Base quote may be one colour; quote teal collars separately.\n"
        "Please propose material/geometry changes before applying them.\n"
        "Shipping destination:[add city/country/address for your shipping quote].\n"
        "Please do not start printing until I accept your quote. Thank you.\n",
        encoding="utf-8",
    )
    create_pdf(records, hardware)
    shutil.copy2(PDF, OUT / "00-Print-and-Assembly-Brief.pdf")
    manifest = {
        "model": "Variant1 reduced-metal revision3",
        "units": "mm",
        "scale_percent": 100,
        "printed_assembly_pieces": 26,
        "coupons": 3,
        "total_printed_to_ship": 29,
        "phase_A_pieces": 9,
        "phase_B_pieces_after_approval": 20,
        "metal_pieces": 12,
        "material": "FDM PETG; supplier DFM and fit-stage approval required",
        "physical_fit": "PENDING",
        "delivery": "unassembled,labelled by part ID",
        "source_manifest_sha256": digest(SOURCE / "print-set.json"),
        "parts": records,
    }
    (OUT / "package-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    evidence = ROOT / "docs/evidence/print-company01"
    evidence.mkdir(parents=True, exist_ok=True)
    (evidence / "mesh-validation.json").write_text(
        json.dumps({"status": "PASS", "parts": validations}, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                "status": "PASS",
                "folder": str(OUT),
                "pdf": str(PDF),
                "designs": len(records),
                "assembly_pieces": 26,
                "coupons": 3,
                "phase_A": 9,
                "phase_B": 20,
            }
        )
    )


if __name__ == "__main__":
    main()
