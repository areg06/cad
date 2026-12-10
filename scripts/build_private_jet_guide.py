#!/usr/bin/env python3
"""Create the clearly labelled draft print order and educational assembly brief."""
# ruff: noqa: E402, E501 -- authored document paragraphs stay intact.

import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aeroworkbench.domain.private_jet_kit import catalogue, plan

PROJECT = ROOT / "projects/private-jet-trainer"
OUT = PROJECT / "design-draft"
PDF = ROOT / "output/pdf/Private-Jet-Trainer-DRAFT-Print-and-Assembly.pdf"

STATUS = (
    "DESIGN DRAFT - CAD GENERATION BLOCKED\n"
    "No STL, 3MF, STEP or native model has been generated or validated for this kit.\n"
    "Do not send this draft as an instruction to print. It is a design/quote planning list.\n"
    "The native run stopped before importing FreeCAD: macOS memory pressure2; normal1 required.\n"
)

STEPS = (
    (
        "01  Inspect the released files",
        "This is a candidate sequence. Start only after a validated geometry package replaces the draft. Match every bag to its P number and quantity. The engine is a teaching model for hand turning only.",
    ),
    (
        "02  Prove the fits first",
        "Print P40-P44 test pieces plus P17 LP front shaft and P19 HP hollow shaft. Check the 0.4 mm dovetail socket and shaft gauge without forcing. If 0.3 or 0.5 mm is preferred, regenerate and validate the matching geometry; do not scale individual parts.",
    ),
    (
        "03  Build five independent rotor rows",
        "For each row, slide individual blade roots axially into its disc. Fit one retainer ring each side. Fit three M3 screws and nuts. Fan: 16 blades and M3 x 25. Booster, HPT, LPT1, LPT2: 12 blades each and M3 x 16. Remove support from slots and holes; do not glue roots.",
    ),
    (
        "04  Join the LP shaft",
        "Insert P17's D spigot into P18's socket. Align the transverse hole at x102 mm. Fit one M3 x 12 screw and nut. Slide the HP hollow shaft over the rear of the LP shaft before fitting the rear LP rotors. Check that the shafts turn independently.",
    ),
    (
        "05  Make the HP spool",
        "Slide the centrifugal impeller onto the 18 mm D shaft. Add its two collars. Place the separate fuel-slinger teaching ring behind the diffuser position. Fit the HPT rotor and two more collars. Lock the four collars with captured nuts and M3 x 6 grub screws; the slinger uses M3 x 10.",
    ),
    (
        "06  Position the LP rotors",
        "Fit fan, booster, LPT1 and LPT2 to the 8 mm D shaft. Nominal disc centre stations are 35, 80, 248 and 278 mm from the intake plane. Use seven LP collars: one behind the fan and two around each other LP rotor. Spinner provides the fan's front stop. Clamp with nuts and M3 x 6 grub screws.",
    ),
    (
        "07  Build the stationary core around the spools",
        "Seat lower bearing/stator halves in the lower case grooves. Add the two combustor halves around the central spool and seat both support lips. Locate the rotor assembly in its plain-bearing halves. Fit upper bearing/stator halves; align their outer keys with the case notches. Keep rotating blades clear of stationary vanes.",
    ),
    (
        "08  Close the modular case",
        "Fit the corresponding upper case halves. Each of four modules uses four M3 x 12 screws along its long seams (16 total). Each of three axial module joints uses four M3 x 12 screws (12 total). Use nuts, tighten lightly and cross-check the halves and shaft clearances before final seating.",
    ),
    (
        "09  Finish the student model",
        "Fit the separate spinner with its M3 x 10 screw and captured nut. Rest the completed engine on two display cradles. No glue is specified. Remove a top case half during a lesson to expose the independently assembled internal parts; keep its screws with its labelled bag.",
    ),
    (
        "10  Demonstrate and disassemble",
        "Turn the fan slowly by hand: fan, booster and both LP turbines should move together. Turn the HP rotor separately: impeller, slinger and HPT should move together. Stop if parts rub. Follow the reverse assembly order for disassembly. No operating speed, airflow, power or heat demonstration is validated.",
    ),
)


def make_text(value):
    OUT.mkdir(parents=True, exist_ok=True)
    parts = catalogue()
    lines = [
        STATUS,
        "PRIVATE JET TURBOFAN TRAINER - REVISION 1 CANDIDATE",
        "",
        "Nominal design: 330 mm long; fan 160 mm; case lug envelope 208 mm.",
        f"{len(parts)} unique printable designs; 128 assembly pieces + 5 test pieces = 133 printed pieces.",
        "Each STL/3MF/STEP alternative will contain ONE piece. Print its stated quantity ONCE, using ONE format.",
        "The quantity in a filename is a repeat instruction, not multiple copies inside that file.",
        "",
        "PART ID | QTY | EXACT DETAIL / FUTURE FILE STEM",
        "-" * 83,
    ]
    for p in parts:
        lines.append(f"{p.id} | {p.quantity:2d} | {p.name}")
        lines.append(f"  Future export: {p.stem}.stl (or .3mf / .step)")
    lines += ["", "PURCHASE SEPARATELY - DO NOT PRINT METAL HARDWARE"]
    for h in value["hardware"]:
        lines += [f"{h['quantity']:2d} x {h['name']}", "  " + h["use"]]
    lines += [
        "",
        "57 screws total + 57 nuts = 114 purchased metal items.",
        "Printer baseline: FDM PETG, 0.4 mm nozzle, 0.2 mm layer, 4 perimeters,",
        "5 top/bottom layers, 30% infill (shafts, collars and blade roots 100%).",
        "Assumed build volume: 220 x 220 x 250 mm. No actual printer has been supplied.",
        "These are starting settings, not a physical print/strength certification.",
        "Export coordinates must be mm, 100% scale; do not scale to fit or weld parts.",
        "Follow validated bed orientations when exports become available. Keep supports out of bores/slots.",
        "Stage A after geometry acceptance: P40-P44 plus one P17 and one P19 = 7 pieces.",
        "Stage B after measured fit approval: remaining 126 pieces; reuse both Stage A shafts.",
        "Ship all parts separately in labelled bags. Do not glue or preassemble.",
        "",
        STATUS,
    ]
    (OUT / "DRAFT-PRINT-ORDER.txt").write_text("\n".join(lines), encoding="utf-8")
    assembly = [STATUS, "CANDIDATE STUDENT ASSEMBLY SEQUENCE", ""]
    for title, text in STEPS:
        assembly.extend([title, text, ""])
    assembly.extend(["ARCHITECTURE AND TEACHING ADAPTATIONS", ""])
    assembly.extend(value["teaching_adaptations"])
    assembly.extend(["", "REFERENCES"])
    for source in value["sources"]:
        assembly.extend([source["title"], source["url"], source["use"], ""])
    (OUT / "DRAFT-ASSEMBLY.txt").write_text("\n".join(assembly), encoding="utf-8")
    (OUT / "DESIGN-STATUS.txt").write_text(STATUS, encoding="utf-8")


def make_pdf(value, *, verified=False, pdf_path=PDF, copy_folder=OUT):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import (
        Flowable,
        KeepTogether,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    navy, blue, amber = (
        colors.HexColor("#152A3A"),
        colors.HexColor("#12768E"),
        colors.HexColor("#A85B00"),
    )
    pale = colors.HexColor("#EAF1F3")
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            "SmallText",
            fontName="Helvetica",
            fontSize=8.1,
            leading=11,
            textColor=navy,
            spaceAfter=5,
        )
    )
    styles.add(
        ParagraphStyle(
            "BodyKit",
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.5,
            textColor=navy,
            spaceAfter=7,
        )
    )
    styles.add(
        ParagraphStyle(
            "TitleKit",
            fontName="Helvetica-Bold",
            fontSize=28,
            leading=31,
            textColor=navy,
            spaceAfter=10,
        )
    )
    styles.add(
        ParagraphStyle(
            "HeadingKit",
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=19,
            textColor=navy,
            spaceAfter=10,
        )
    )
    styles.add(
        ParagraphStyle(
            "StepKit",
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13,
            textColor=blue,
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            "StatusKit",
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=amber,
            spaceAfter=8,
        )
    )

    def p(text, style="BodyKit"):
        return Paragraph(escape(text), styles[style])

    def table(data, widths):
        t = Table(
            [[p(str(cell), "SmallText") for cell in row] for row in data],
            colWidths=widths,
            repeatRows=1,
            hAlign="LEFT",
        )
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), pale),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.7, blue),
                    ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#CFDADF")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        return t

    class Architecture(Flowable):
        def __init__(self):
            super().__init__()
            self.width, self.height = 490, 210

        def draw(self):
            c = self.canv
            c.setFillColor(pale)
            c.roundRect(0, 0, 490, 210, 8, fill=1, stroke=0)
            c.setFont("Helvetica-Bold", 9)
            c.setFillColor(navy)
            c.drawString(
                14, 189, "TWO SPOOLS / FIVE AXIAL ROTOR ROWS + ONE RADIAL IMPELLER"
            )
            c.setStrokeColor(navy)
            c.setLineWidth(1)
            c.line(20, 103, 470, 103)
            c.setStrokeColor(blue)
            c.setLineWidth(4)
            c.line(45, 103, 439, 103)
            c.setStrokeColor(amber)
            c.setLineWidth(9)
            c.line(180, 103, 313, 103)
            c.setStrokeColor(blue)
            c.setLineWidth(2)
            c.line(180, 103, 313, 103)
            for x, h, label, color in (
                (70, 66, "FAN", blue),
                (133, 36, "BOOSTER", blue),
                (200, 37, "IMPELLER", amber),
                (303, 29, "HPT", amber),
                (365, 37, "LPT 1", blue),
                (425, 42, "LPT 2", blue),
            ):
                c.setFillColor(color)
                c.rect(x - 5, 103 - h, 10, 2 * h, fill=1, stroke=0)
                c.setFillColor(navy)
                c.setFont("Helvetica-Bold", 7.2)
                c.drawCentredString(x, 19, label)
            c.setStrokeColor(amber)
            c.setLineWidth(2)
            c.roundRect(230, 143, 50, 24, 3, fill=0, stroke=1)
            c.setFillColor(navy)
            c.setFont("Helvetica", 7)
            c.drawCentredString(255, 153, "COMBUSTOR")
            c.setFont("Helvetica", 8)
            c.drawString(
                14,
                5,
                "Illustrative layout - separate shapes show modules; not a CAD render or to scale.",
            )

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=44,
        rightMargin=44,
        topMargin=44,
        bottomMargin=43,
        title="Private Jet Trainer - Print and Assembly"
        if verified
        else "Private Jet Trainer - DRAFT Print and Assembly",
        author="AeroWorkbench",
    )
    story = [
        p("PRIVATE JET\nTURBOFAN TRAINER".replace("\n", " "), "TitleKit"),
        p("Revision 1 / educational assembly design", "HeadingKit"),
        p(
            "DIGITAL EXPORTS VERIFIED / PHYSICAL FIT PENDING"
            if verified
            else "DESIGN DRAFT - CAD GENERATION BLOCKED",
            "StatusKit",
        ),
        p(
            "128 separate printed assembly pieces + 5 test pieces. 44 unique designs. Length 330 mm; fan diameter 160 mm; maximum case lug span 208 mm."
        ),
        Architecture(),
        Spacer(1, 14),
        p("Purpose", "HeadingKit"),
        p(
            "Students assemble the two shafts, separate rotor discs and blades, centrifugal impeller, stationary vane sections and split casings. The model is intended for slow hand turning and repeated disassembly."
        ),
        p("Real architecture, original kit geometry", "StepKit"),
        p(
            "The stage arrangement follows the FJ44-1A business-jet turbofan description. Dimensions, blade counts and fittings are original teaching choices. Fan and booster blades detach for class exercises; production integrated fan/compressor construction is not reproduced.",
            "SmallText",
        ),
        p("Release status", "StepKit"),
        p(
            "All 44 native solids and 128 separate assembly instances pass digital validation. The 88 STL/3MF files pass independent topology, orientation, size and volume checks. The saved models reopen in the same isolated console process. Physical printer accuracy, assembly fits and wear remain pending: print the seven-piece fit stage first. Optional STEP accuracy failed and STEP is excluded."
            if verified
            else "No print geometry exists for this candidate yet. The isolated native attempt stopped before importing FreeCAD at macOS warning memory pressure2. Normal1 is required. Solid topology, collisions, bed fit, mesh exports, native reopen and all physical fits remain unverified. This PDF is a planning document, not an instruction to print.",
            "SmallText",
        ),
        PageBreak(),
    ]
    parts = list(catalogue())
    for start, end in ((0, 22), (22, 44)):
        story.extend(
            [
                p("Exact detail quantities", "TitleKit"),
                p(
                    f"Parts {parts[start].id}-{parts[end - 1].id} / one complete kit",
                    "HeadingKit",
                ),
                p(
                    "Each supplied file contains one piece. Print the stated count using either STL or 3MF for each detail. These are alternative formats of the same piece: do not print both."
                    if verified
                    else "Candidate quantities. Each future file will contain one piece; print the stated count. Select one of STL, 3MF or STEP for each detail, never all three formats.",
                    "SmallText",
                ),
            ]
        )
        data = [["ID", "QTY", "EXACT DETAIL"]]
        data += [
            [part.id, part.quantity, part.name.replace("-", " ")]
            for part in parts[start:end]
        ]
        story.extend(
            [
                table(data, [42, 40, 425]),
                Spacer(1, 10),
                p(
                    "Filename example: P01-Fan-blade__QTY-16.stl. Its alternative 3MF file has the same P number and quantity. QTY is the full-kit repeat count, not copies inside the file. P40-P44 are test pieces. Use Stage A/B counts in PRINT_ORDER.txt."
                    if verified
                    else "Future filename convention: P01-Fan-blade__QTY-16.stl. The same P number and quantity will appear in its alternative 3MF/STEP files. Test pieces P40-P44 are excluded from the engine assembly count.",
                    "SmallText",
                ),
                p(
                    "ONE PIECE PER FILE / USE ONE FORMAT / NO GLUE OR PREASSEMBLY"
                    if verified
                    else "PLANNING ONLY - export files have not been generated.",
                    "StatusKit",
                ),
                PageBreak(),
            ]
        )
    story.extend(
        [
            p("Printer & hardware order", "TitleKit"),
            p(
                "Print the fit stage before the remaining production parts"
                if verified
                else "Candidate order - obtain geometry acceptance before printing",
                "StatusKit",
            ),
            table(
                [["QTY", "PURCHASED DETAIL", "USE"]]
                + [[h["quantity"], h["name"], h["use"]] for h in value["hardware"]],
                [36, 207, 264],
            ),
            Spacer(1, 12),
            p("114 purchased metal items", "HeadingKit"),
            p(
                "57 screws and 57 regular M3 nuts. Nuts and screws are bought separately; do not print them. Printed split plain bearings are included in the kit; no ball bearings or motor are specified.",
                "BodyKit",
            ),
            p("Starting print specification", "HeadingKit"),
            p(
                "Assume PETG FDM, 0.4 mm nozzle, 0.2 mm layers, four perimeters, five top/bottom layers and 30% infill. Use 100% infill for shafts, collars and blade roots. These are unmeasured starting choices. The assumed machine volume is 220 x 220 x 250 mm; supplier must confirm process and fit capability."
            ),
            p(
                "Millimetres, 100% scale. No automatic scaling, welding, glue or print-in-place assembly. Export files are already oriented to the bed; preserve their orientation. Deburr mating faces and remove supports from slots and bores. Pack each P number separately with its quantity label."
            ),
            p("Two-stage fit order", "HeadingKit"),
            p(
                "Stage A is P40-P44 plus one P17 and one P19: seven pieces. Approve measured dovetail/shaft fits before Stage B's remaining 126 pieces. Reuse the two accepted shaft samples; final delivery is 128 assembly pieces plus five test pieces, not a second complete kit."
            ),
            PageBreak(),
        ]
    )
    for first, last in ((0, 5), (5, 10)):
        story.extend(
            [
                p("Student assembly", "TitleKit"),
                p(
                    "Hand-turned teaching model / check physical fits before full assembly"
                    if verified
                    else "Candidate sequence / geometry and fit acceptance still pending",
                    "StatusKit",
                ),
            ]
        )
        for title, text in STEPS[first:last]:
            if verified and title.startswith("01"):
                text = "Match every bag to its P number and quantity. Use only the supplied version 1 files at 100% millimetre scale. The engine is a teaching model for hand turning only; complete and approve the fit stage before the full run."
            story.append(
                KeepTogether([p(title, "StepKit"), p(text, "BodyKit"), Spacer(1, 7)])
            )
        if last == 10:
            story.extend(
                [
                    p("Two independent mechanical paths", "HeadingKit"),
                    p(
                        "LP: fan -> booster -> inner shaft -> LPT1 + LPT2. HP: centrifugal impeller -> hollow shaft -> HPT. Stators, combustor and case stay stationary. There are no gears between the spools."
                    ),
                    p("Teaching adaptations", "StepKit"),
                    p(
                        "Separate fan/booster blades, printed D shafts and plain bearings, simplified stationary vanes, split case fittings and a nonfunctional fuel-slinger ring serve assembly learning. No production maintenance instructions, real blade profiles, thermal capability or working fuel system are supplied.",
                        "SmallText",
                    ),
                ]
            )
        story.append(PageBreak())
    story.extend(
        [
            p("Acceptance & records", "TitleKit"),
            p(
                "Digital checks passed / supplier fit measurements required"
                if verified
                else "Do not release the order until the digital checks pass",
                "StatusKit",
            ),
            table(
                [
                    ["CHECK", "CURRENT RESULT"],
                    [
                        "Project identity / empty target",
                        "PASS - native read-only probe and separate Terra UI observation",
                    ],
                    [
                        "Architecture / quantities",
                        "Defined; portable consistency checks recorded separately",
                    ],
                    [
                        "Native construction / intersections",
                        "PASS - valid solids, repeated interface proofs and zero remaining solid intersections"
                        if verified
                        else "BLOCKED before CAD import - pressure2",
                    ],
                    [
                        "STL / 3MF / native reopen"
                        if verified
                        else "STL / 3MF / STEP / native reopen",
                        "PASS - 88 separate meshes; same-process native reopen. STEP excluded after accuracy failure."
                        if verified
                        else "UNRUN - no candidate exports exist",
                    ],
                    [
                        "Real printed fit / assembly / wear",
                        "PENDING - no physical samples",
                    ],
                    [
                        "Powered / airflow / heat operation",
                        "Outside this hand-turned trainer design",
                    ],
                ],
                [235, 272],
            ),
            Spacer(1, 12),
            p("Supplier fit measurement sheet", "HeadingKit"),
            table(
                [
                    ["FEATURE", "MEASURED VALUE / DATE"],
                    [
                        "Chosen dovetail clearance; slides freely?",
                        "____________________________",
                    ],
                    [
                        "LP shaft + 8.4 D / 8.8 round gauge",
                        "____________________________",
                    ],
                    ["HP 18 mm D shaft + 18.4 D gauge", "____________________________"],
                    [
                        "Nut capture, retention and independent rotation",
                        "____________________________",
                    ],
                ],
                [270, 237],
            ),
            Spacer(1, 12),
            p("Primary references", "HeadingKit"),
        ]
    )
    for source in value["sources"]:
        story.extend(
            [
                p(source["title"] + ": " + source["use"], "SmallText"),
                Paragraph(
                    '<link href="'
                    + escape(source["url"])
                    + '" color="#12768E">Open primary reference</link>',
                    styles["SmallText"],
                ),
            ]
        )

    def footer(canvas, document):
        canvas.setStrokeColor(colors.HexColor("#CFDADF"))
        canvas.line(44, 34, 551, 34)
        canvas.setFillColor(amber)
        canvas.setFont("Helvetica-Bold", 7)
        canvas.drawString(
            44,
            23,
            "AEROWORKBENCH / EDUCATIONAL KIT V1 / PHYSICAL FIT PENDING"
            if verified
            else "AEROWORKBENCH / DESIGN DRAFT / NO PRINT GEOMETRY YET",
        )
        canvas.setFillColor(navy)
        canvas.drawRightString(551, 23, str(document.page))

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    shutil.copyfile(pdf_path, copy_folder / pdf_path.name)


def main():
    value = plan()
    make_text(value)
    make_pdf(value)
    (OUT / "design-plan.json").write_text(json.dumps(value, indent=2) + "\n")
    hashes = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(OUT.iterdir())
        if p.is_file() and p.name != "SHA256SUMS.txt"
    }
    (OUT / "SHA256SUMS.txt").write_text(
        "".join(f"{digest}  {name}\n" for name, digest in hashes.items())
    )
    archive = PROJECT / "Private-Jet-Trainer-DESIGN-DRAFT.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(OUT.iterdir()):
            z.write(path, "Private-Jet-Trainer-DESIGN-DRAFT/" + path.name)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert not any(
            name.endswith((".stl", ".3mf", ".step", ".FCStd")) for name in z.namelist()
        )
    print(
        json.dumps(
            {
                "pdf": str(PDF.relative_to(ROOT)),
                "draft_zip": str(archive.relative_to(ROOT)),
                "payload_files": len(hashes) + 1,
                "status": "DESIGN_DRAFT_NOT_PRINTABLE",
            }
        )
    )


if __name__ == "__main__":
    main()
