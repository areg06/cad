#!/usr/bin/env python3
"""Package verified individual meshes and the exact staged print order locally."""
# ruff: noqa: E402, E501 -- supplier paragraphs remain whole.

import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from build_private_jet_guide import STEPS, make_pdf

from aeroworkbench.domain.export_validation import check_mesh, parse_mesh
from aeroworkbench.domain.private_jet_kit import catalogue, hardware, plan

PROJECT = ROOT / "projects/private-jet-trainer"
SOURCE = PROJECT / "evidence/native-10/parts"
OUT = PROJECT / "print-company-v1"
PDF = ROOT / "output/pdf/Private-Jet-Trainer-Print-and-Assembly.pdf"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    accepted = json.loads((SOURCE / "result.json").read_text())
    assert accepted["status"] == "PASS" and accepted["native_reopen_verified"]
    assert accepted["unique_designs"] == 44 and accepted["assembly_pieces"] == 128
    assert not accepted["collisions"]
    OUT.mkdir(parents=True, exist_ok=True)
    records = {p["id"]: p for p in accepted["parts"]}
    parts = catalogue()
    staged = {"P17", "P19", "P40", "P41", "P42", "P43", "P44"}
    lines = [
        "PRINT ORDER - PRIVATE JET EDUCATIONAL TURBOFAN KIT - VERSION 1",
        "",
        "44 designs; 128 separate assembly pieces + 5 test pieces = 133 printed pieces.",
        "Use EITHER STL OR 3MF for each detail. Every file contains ONE piece.",
        "The QTY in a filename is its total full-kit repeat count. Stage columns below",
        "control the staged order; do not print the full filename quantity again at Stage B.",
        "Units: mm. Scale: 100%. Keep supplied bed orientation. No welding, glue or preassembly.",
        "Ship separate parts in bags labelled with P number, exact detail and quantity.",
        "",
        "STAGE A: Print the 7 pieces in column A. Customer checks fits and approves Stage B.",
        "STAGE B: Print the remaining 126 pieces in column B. Reuse the two accepted Stage A shafts.",
        "If clearance changes are required, request a matched revised kit; do not scale parts.",
        "",
        "ID   FULL   A   B   EXACT DETAIL",
        "-" * 88,
    ]
    payload = []
    for p in parts:
        a = 1 if p.id in staged else 0
        lines.append(f"{p.id}  {p.quantity:>4}  {a:>2}  {p.quantity - a:>2}   {p.name}")
        lines.append("     FILE: " + p.stem + ".stl OR .3mf")
        record = {**records[p.id], "stage_a": a, "stage_b": p.quantity - a, "files": {}}
        for fmt in ("stl", "3mf"):
            source = SOURCE / (p.stem + "." + fmt)
            target = OUT / fmt.upper() / source.name
            target.parent.mkdir(parents=True, exist_ok=True)
            checked = check_mesh(parse_mesh(source.read_bytes(), fmt))
            assert checked.passed
            shutil.copyfile(source, target)
            assert digest(source) == digest(target)
            record["files"][fmt] = {
                "path": str(target.relative_to(OUT)),
                "sha256": digest(target),
                "facets": checked.facets,
            }
        payload.append(record)
    assert sum(p["stage_a"] for p in payload) == 7
    assert sum(p["stage_b"] for p in payload) == 126
    lines += [
        "",
        "STARTING PRINT PROFILE",
        "PETG FDM; .4 mm nozzle; .2 mm layer; 4 perimeters; 5 top/bottom layers; 30% infill.",
        "Use 100% infill for shafts/collars and blade roots (local modifier or entire blade).",
        "Assumed build volume 220x220x250 mm; supplier to confirm printer/process capability.",
        "Nominal dovetail total width clearance .4 mm; axial allowance .2 mm; fits unmeasured.",
        "Keep supports out of dovetails, shaft bores and nut pockets. Deburr without changing fits.",
        "No motor, compressed air, fuel, ignition, hot operation or functional propulsion.",
        "Quoted hardware is separate; see HARDWARE.txt. Physical fit/strength/wear remain PENDING.",
    ]
    (OUT / "PRINT_ORDER.txt").write_text("\n".join(lines) + "\n")
    (OUT / "START_HERE.txt").write_text(
        "PRIVATE JET TRAINER - SEPARATE PARTS FOR STUDENT ASSEMBLY\n\n"
        "Please quote/print the separate details in PRINT_ORDER.txt, using its Stage A/B columns.\n"
        "Use one format only: STL or 3MF. Both folders contain the same 44 designs.\n"
        "Do not fuse, scale, glue or preassemble parts. Label each part bag.\n"
        "First print Stage A's seven fit samples; wait for the customer's fit approval before Stage B.\n"
        "Final total is 133 printed pieces, including five test pieces; accepted sample shafts are reused.\n"
        "Read the seven-page PDF for all quantities, hardware and student assembly instructions.\n"
        "This is an original hand-turned educational model, not operational engine hardware.\n"
        "Digital solid/assembly/mesh checks pass. Physical fits and durability are unmeasured.\n"
        "STEP files are excluded: an optional STEP round-trip accuracy check failed.\n"
        "No supplier has been contacted and no printing/purchase has been started by this package builder.\n"
    )
    hardware_text = ["PURCHASED HARDWARE - ONE KIT - DO NOT PRINT", ""]
    for h in hardware():
        hardware_text.extend([f"{h['quantity']} x {h['name']}", "    " + h["use"], ""])
    hardware_text += [
        "57 screws + 57 regular M3 nuts = 114 metal items.",
        "Printed plain-bearing half-rings are included; no ball bearings or motor required.",
        "Fastener/hex-pocket fit, clamping and available engagement must be checked on samples.",
    ]
    (OUT / "HARDWARE.txt").write_text("\n".join(hardware_text) + "\n")
    assembly = ["STUDENT ASSEMBLY - HAND-TURNED EDUCATIONAL MODEL", ""]
    for title, text in STEPS:
        if title.startswith("01"):
            text = "Use version1 files and match every bag to the PDF/PRINT_ORDER P number and quantity. Complete and approve the fit samples before full printing. This kit is for hand turning only."
        assembly.extend([title, text, ""])
    assembly.extend(
        [
            "REFERENCE DISCS / COLLARS: mm FROM INTAKE PLANE",
            "Fan disc centre35; booster80; HPT213; LPT1 248; LPT2 278.",
            "LP collar starts:43.8,67.2,86,235.2,254,265.2,284; each7mm long.",
            "HP collar starts:112,132.2,200.2,219; each7mm long.",
            "Use the CAD assembly/physical free motion to check position; never force or over-tighten.",
            "Nonfunctional fuel slinger:144mm axial start. Spinner front0mm.",
        ]
    )
    (OUT / "ASSEMBLY.txt").write_text("\n".join(assembly) + "\n")
    (OUT / "FIT_MEASUREMENTS.txt").write_text(
        "FIT SAMPLES - RECORD BEFORE STAGE B\n"
        "Printer/material/layer settings: ______________________________\n"
        "Dovetail male measured width / chosen socket .3 .4 .5: __________\n"
        "Male slides and retains without force? ________________________\n"
        "LP shaft D diameter/flat and fit in 8.4D gauge: _________________\n"
        "LP shaft free in 8.8 round bore? ______________________________\n"
        "HP shaft D diameter/flat and fit in 18.4D gauge: ________________\n"
        "Nut pockets, grub screw contact/retention and screw fits: ______\n"
        "Customer fit approval / required revision / date: _____________\n"
        "Full assembly independent shaft motion / rubbing / notes: _____\n"
    )
    value = plan()
    value.update(
        status="DIGITAL_EXPORTS_VERIFIED_PHYSICAL_FIT_PENDING",
        parts=payload,
        native_reopen_kind=accepted["reopen_kind"],
        digital_export_status="PASS",
        mesh_self_intersection_analysis="UNRUN",
        supplied_formats=["stl", "3mf"],
        step_status="EXCLUDED - optional round-trip accuracy FAIL retained in native-04",
    )
    make_pdf(value, verified=True, pdf_path=PDF, copy_folder=OUT)
    (OUT / "kit-manifest.json").write_text(json.dumps(value, indent=2) + "\n")
    checksums = []
    for path in sorted(OUT.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS.txt":
            checksums.append(f"{digest(path)}  {path.relative_to(OUT).as_posix()}\n")
    (OUT / "SHA256SUMS.txt").write_text("".join(checksums))
    archive = PROJECT / "Private-Jet-Trainer-PRINT-KIT-v1.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(OUT.rglob("*")):
            if path.is_file():
                z.write(
                    path, "Private-Jet-Trainer-v1/" + path.relative_to(OUT).as_posix()
                )
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for name in z.namelist():
            assert not name.startswith("/") and ".." not in Path(name).parts
            relative = Path(name).relative_to("Private-Jet-Trainer-v1")
            assert hashlib.sha256(z.read(name)).hexdigest() == digest(OUT / relative)
    model = PROJECT / "model"
    model.mkdir(parents=True, exist_ok=True)
    for old, new in (
        ("private-jet-assembly.FCStd", "Private-Jet-Trainer-accepted-assembly.FCStd"),
        (
            "private-jet-unique-parts.FCStd",
            "Private-Jet-Trainer-unique-print-parts.FCStd",
        ),
    ):
        target = model / new
        if target.exists() and digest(target) != digest(SOURCE / old):
            raise ValueError("Refusing to replace changed native model")
        shutil.copyfile(SOURCE / old, target)
    receipt = {
        "status": "PASS",
        "kind": "local staged-print supplier package, not physical fit",
        "unique_designs": 44,
        "assembly_pieces": 128,
        "test_pieces": 5,
        "stage_a": 7,
        "stage_b": 126,
        "stl_files": 44,
        "3mf_files": 44,
        "archive": archive.name,
        "bytes": archive.stat().st_size,
        "sha256": digest(archive),
        "payload_files": len(checksums) + 1,
        "physical_fit": "PENDING",
        "sent_or_uploaded": False,
        "maximum_mesh_relative_volume_error": max(
            abs(e["volume_error_mm3"]) / p["volume_mm3"]
            for p in payload
            for e in p["exports"].values()
        ),
    }
    (PROJECT / "evidence/delivery.json").write_text(
        json.dumps(receipt, indent=2) + "\n"
    )
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
