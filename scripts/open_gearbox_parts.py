#!/usr/bin/env python3
"""User-requested one-cached-part viewer; never loads the assembly graph."""

import argparse
import hashlib
import json
import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from check_assemblies import prepare_scoped_userbase
from freecad_ui_profile import profile_bytes

from aeroworkbench.adapters.simulation_process import memory_pressure_flag

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "projects/two-stage-gearbox"
APP = Path.home() / "Applications/FreeCAD-weekly-2026.11.11.app"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_name")
    parser.add_argument("--new-ui", action="store_true")
    args = parser.parse_args()
    if not args.run_name or Path(args.run_name).name != args.run_name:
        raise ValueError("Fresh single evidence directory required")
    flag = memory_pressure_flag()
    if flag not in (1, 2):
        raise ValueError("Critical or unknown system memory pressure")
    commands = subprocess.check_output(["/bin/ps", "-axo", "command="], text=True)
    executables = [
        APP / "Contents/Resources/bin/freecad",
        APP / "Contents/MacOS/FreeCAD",
    ]
    if any(
        line == str(p) or line.startswith(str(p) + " ")
        for line in commands.splitlines()
        for p in executables
    ):
        raise ValueError("Preserve the existing FreeCAD host and documents")
    source = PROJECT / "model/Two-stage-gearbox.FCStd"
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    assert digest == json.loads((PROJECT / "CHECKS.json").read_text())["model_sha256"]
    work = PROJECT / "evidence" / args.run_name
    work.mkdir(parents=True, exist_ok=False)
    (work / "parts").mkdir()
    records = []
    with ZipFile(source) as archive:
        document = ET.fromstring(archive.read("Document.xml"))
        objects = {o.get("name"): o for o in document.findall("./ObjectData/Object")}
        links = objects["GearboxAssembly"].findall(
            './Properties/Property[@name="PhysicalParts"]/LinkList/Link'
        )
        for link in links:
            name = link.get("value")
            obj = objects[name]
            member = obj.find('./Properties/Property[@name="Shape"]/Part').get("file")
            data = archive.read(member)
            if not 0 < len(data) <= 8 * 1024 * 1024:
                raise ValueError("Cached part exceeds the bounded viewer limit")
            target = work / "parts" / (name + ".brep")
            target.write_bytes(data)
            pose = obj.find(
                './Properties/Property[@name="Placement"]/PropertyPlacement'
            )
            records.append(
                {
                    "name": name,
                    "file": str(target),
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "translation": [float(pose.get(k)) for k in ("Px", "Py", "Pz")],
                    "quaternion": [
                        float(pose.get(k)) for k in ("Q0", "Q1", "Q2", "Q3")
                    ],
                }
            )
    assert len(records) == 17 and records[0]["name"] == "Shaft1"
    manifest = {
        "source": str(source),
        "source_sha256": digest,
        "parts": records,
        "policy": {
            "mode": (
                "cached mechanism mesh overview; no full parametric graph"
                if args.new_ui
                else "one cached BRep; no full graph or generation"
            ),
            "user_instruction": "open with new ui"
            if args.new_ui
            else "open part by part",
            "pressure_allowed": [1, 2],
            "per_part_bytes_max": 8 * 1024 * 1024,
            "gui_soft_stop_bytes": 768 * 1024 * 1024,
        },
        "initial_pressure": flag,
    }
    (work / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    cfg = work / "user.cfg"
    cfg.write_bytes(
        profile_bytes(
            b'<FCParameters><FCParamGroup Name="Root"/></FCParameters>'
        ).replace(b"AeroWorkbench", b"PartWorkbench")
    )
    userbase, _ = prepare_scoped_userbase(work / "python-userbase")
    overview = PROJECT / "evidence/gui-parts01/overview-manifest.json"
    cmd = [
        "/usr/bin/open",
        "-n",
        "--env",
        "PYTHONDONTWRITEBYTECODE=1",
        "--env",
        f"PYTHONUSERBASE={userbase}",
        "--env",
        f"AWB_SOURCE_ROOT={ROOT}",
        "--env",
        f"GEARBOX_PART_WORK={work}",
        "--env",
        f"GEARBOX_OVERVIEW_MANIFEST={overview}",
        "-a",
        str(APP),
        "--args",
        "--user-cfg",
        str(cfg),
        "--system-cfg",
        str(work / "system.cfg"),
        str(
            PROJECT
            / ("Open-Mechanism-UI.FCMacro" if args.new_ui else "Open-Parts.FCMacro")
        ),
    ]
    (work / "launch.json").write_text(json.dumps({"command": cmd}, indent=2) + "\n")
    subprocess.run(cmd, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, check=True)
    print(
        json.dumps(
            {
                "status": "LAUNCHED",
                "work": str(work),
                "first_part_bytes": records[0]["bytes"],
            }
        )
    )


if __name__ == "__main__":
    main()
