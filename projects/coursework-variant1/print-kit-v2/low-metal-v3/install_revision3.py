"""Install three reviewed source files and append project records with guards.

Run without --apply to inspect the exact plan. Applying requires parent-project
filesystem permission. All native CAD artifacts already exist beside this file.
"""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
ROOT = FOLDER.parents[3]
CHANGES = {
    "src/aeroworkbench/adapters/freecad/coursework_mechanism.py": (
        "coursework_mechanism.py",
        "652005a54a9527d45df314f29913ddde7ea6e1095b260ba90e5301ac45527f5b",
    ),
    "src/aeroworkbench/adapters/freecad/coursework_motion.py": (
        "coursework_motion.py",
        "672381196dfc17940697746c76b9f28d8f08efcae31d735096c6aaed421326fe",
    ),
    "scripts/open_coursework_mechanism.py": (
        "open_coursework_mechanism.py",
        "95444a338458f1ce28075638ae853106e2bd0d780ad313cdf897d213942b85c0",
    ),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    evidence = FOLDER / "evidence"
    for name in ("prepare-result.json", "show-result.json"):
        assert json.loads((evidence / name).read_text())["status"] == "PASS", name
    geometry = json.loads((evidence / "geometry-result.json").read_text())
    assert sha(FOLDER / "source/coursework_mechanism.py") == geometry["source_sha256"]
    changes = []
    for relative, (name, expected) in CHANGES.items():
        source, target = FOLDER / "source" / name, ROOT / relative
        current, new = sha(target), sha(source)
        assert current in (expected, new), f"Concurrent source edit: {relative}"
        changes.append({"path": relative, "old_sha256": expected, "new_sha256": new})
    plan = {
        "source_files": changes,
        "append_records": ["docs/progress.md", "docs/decisions.md"],
        "update_context": "projects/coursework-variant1/TERMINAL_HANDOFF.md",
        "evidence_directory": "docs/evidence/mechanism03",
        "model": str((FOLDER / "Variant1-assembly.FCStd").relative_to(ROOT)),
        "original_v2_model_preserved": True,
    }
    (evidence / "install-plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    if not args.apply:
        print(json.dumps(plan, indent=2))
        return

    backup = evidence / "source-before-install"
    backup.mkdir(exist_ok=True)
    for relative, (name, _) in CHANGES.items():
        source, target = FOLDER / "source" / name, ROOT / relative
        if not (backup / name).exists():
            shutil.copy2(target, backup / name)
        if sha(source) != sha(target):
            shutil.copyfile(source, target)
    for relative, staged in (
        ("docs/progress.md", "progress-entry.md"),
        ("docs/decisions.md", "decision-entry.md"),
    ):
        target = ROOT / relative
        entry = (FOLDER / staged).read_text()
        marker = entry.strip().splitlines()[0]
        if marker not in target.read_text():
            with target.open("a") as stream:
                stream.write(entry)
    handoff = FOLDER.parent.parent / "TERMINAL_HANDOFF.md"
    if "## Current revision3 — 2026-11-19" not in handoff.read_text():
        shutil.copy2(handoff, backup / "TERMINAL_HANDOFF.md")
        old = handoff.read_text()
        title, body = old.split("\n", 1)
        current = """
## Current revision3 — 2026-11-19

This section supersedes the historical revision2 inventory/model details below.
User approved reducing metal and requested visible bearings. The new native
model is projects/coursework-variant1/print-kit-v2/low-metal-v3/Variant1-assembly.FCStd.
It has38components:26printed and12metal (six M4 screws/six nuts),15unique print
designs including three coupons. Six raised teal collars and sleeves are actual
printed plain-bearing parts; no ball bearings or decorative rolling elements.
Printed lower washers/collars replace nine metal washers. A printed dovetail
stop with two squeeze-release hooks replaces all four M3 end-stop parts.
Fixed D, rigid50deg V, dimensions and source motion are unchanged.

The modern UI is active. Original unsaved v2 document stays open and its
saveCopy backup/state receipt is in low-metal-v3/evidence/live-before.*.
All native/mesh/UI digital checks are documented in docs/progress.md under
MECHANISM03 and low-metal-v3/evidence. Same-host reopen is tested; fresh-process
reopen is deliberately unrun to preserve the FreeCAD-owned terminal. No host
or terminal restart. Physical fit, latch force/life and wear remain PENDING.
English/Armenian guides and revised3MF/STEP/native files are beside the model.
Older UNI revision2 delivery is unchanged. Do not close the host, upload designs,
purchase or manufacture without instruction. Check actual open/unsaved state
again before further changes. No numbered prompt follows42.

## Historical revision2 handoff
"""
        handoff.write_text(title + "\n" + current + body)

    index = ROOT / "docs/evidence/mechanism03"
    index.mkdir(parents=True, exist_ok=True)
    for name in (
        "live-before.json",
        "geometry-result.json",
        "prepare-result.json",
        "show-result.json",
        "live-cua.json",
        "portable-checks.json",
    ):
        shutil.copyfile(evidence / name, index / name)
    installed = evidence / "installed-result.json"
    if installed.is_file():
        assert json.loads(installed.read_text())["status"] == "PASS"
        shutil.copyfile(installed, index / installed.name)
        marker = "**PASS (MECHANISM03 installed-source follow-up):**"
        progress = ROOT / "docs/progress.md"
        if marker not in progress.read_text():
            with progress.open("a") as stream:
                stream.write(
                    "\n\n" + marker + " Native canonical source hashes and "
                    "production controller rebind pass in1.490s; original unsaved "
                    "v2 remains intact. Focused12tests rerun after installation "
                    "pass; Ruff/grammar and delivery checksums pass. Terra sees "
                    "Animate→Pause→Animate and actual mechanism movement. The "
                    "user appears to resume animation; stop CUA on app-change "
                    "rejection and preserve that user state. Exact live angle "
                    "and live Reset remain unverified, distinct from passed "
                    "native API reset. No additional host/terminal action.\n"
                )
    artifacts = [
        p
        for p in FOLDER.iterdir()
        if p.is_file()
        and p.suffix.lower() in (".3mf", ".step", ".fcstd", ".png", ".md", ".fcmacro")
        and not p.name.endswith("-entry.md")
    ]
    receipt = {
        **plan,
        "status": "PASS",
        "kind": "local digital model/source installation",
        "artifacts": {p.name: sha(p) for p in sorted(artifacts)},
        "original_live_backup_sha256": sha(evidence / "live-before.FCStd"),
        "physical_fit": "PENDING",
        "fresh_process_reopen": "UNRUN",
        "external_UNI_delivery": "revision2 unchanged",
    }
    (evidence / "installation.json").write_text(json.dumps(receipt, indent=2) + "\n")
    (index / "installation.json").write_text(json.dumps(receipt, indent=2) + "\n")
    (index / "README.md").write_text(
        "# Mechanism03 — reduced metal and visible printed bearings\n\n"
        "Actual GUI-thread native checks and Terra observations "
        "are separate receipts.\n"
        "Full kit, native backup, source and rebuild workflow:\n"
        "[low-metal-v3](../../../projects/coursework-variant1/print-kit-v2/low-metal-v3/README.md).\n\n"
        "Physical fit, latch force/fatigue and wear are PENDING. Fresh-process reopen\n"
        "was deliberately unrun; original FreeCAD/terminal stays alive.\n"
    )
    print("Installed revision3 source, records and evidence; model already open.")


if __name__ == "__main__":
    main()
