"""Install/remove the developer link after probing the actual FreeCAD host."""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aeroworkbench.adapters.freecad.dev_install import (  # noqa: E402
    install_link,
    remove_link,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "remove"))
    parser.add_argument(
        "--host", type=Path, required=True, help="Actual freecadcmd executable"
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="aeroworkbench-host-probe-") as directory:
        directory = Path(directory)
        result_file = directory / "result.json"
        probe = directory / "probe.py"
        probe.write_text(
            "import FreeCAD, json\nfrom pathlib import Path\n"
            f"Path({str(result_file)!r}).write_text(json.dumps("
            "{'user_app_data_dir': FreeCAD.getUserAppDataDir(),"
            " 'version': list(FreeCAD.Version())}))\n"
        )
        result = subprocess.run(
            [
                str(args.host.resolve()),
                "--user-cfg",
                str(directory / "user.cfg"),
                "--system-cfg",
                str(directory / "system.cfg"),
                str(probe),
            ],
            input="",
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode != 0 or not result_file.is_file():
            raise RuntimeError("Host path probe failed: " + result.stderr[-2000:])
        host_data = json.loads(result_file.read_text())
    mod_dir = Path(host_data["user_app_data_dir"]) / "Mod"
    source = ROOT / "freecad" / "AeroWorkbench"
    if args.action == "install":
        target = install_link(source, mod_dir)
        print(f"Developer workbench installed: {target} -> {source}")
    else:
        print(
            "Owned link removed"
            if remove_link(source, mod_dir)
            else "No link to remove"
        )
    print("Restart FreeCAD to refresh the workbench list.")


if __name__ == "__main__":
    main()
