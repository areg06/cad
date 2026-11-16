"""Temporarily prepare host UI preferences, then restore their exact bytes.

This edits configuration files while the selected host is closed. All native UI
actions remain with Computer Use. It does not patch Qt or disable accessibility.
"""

import argparse
import hashlib
import json
import os
import stat
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


def _closed(host):
    commands = subprocess.run(
        ["ps", "-axo", "command="], check=True, capture_output=True, text=True
    ).stdout.splitlines()
    executable = str(Path(host).absolute())
    if any(c == executable or c.startswith(executable + " ") for c in commands):
        raise ValueError("Close the selected FreeCAD host before changing its profile")


def _atomic(path, content, mode):
    handle, name = tempfile.mkstemp(prefix=".awb-profile-", dir=path.parent)
    try:
        os.fchmod(handle, mode)
        with os.fdopen(handle, "wb") as output:
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def profile_bytes(original):
    root = ET.fromstring(original)
    base = root.find("FCParamGroup[@Name='Root']")
    if base is None:
        raise ValueError("Not a FreeCAD parameter file")

    def group(path):
        node = base
        for name in path.split("/"):
            child = node.find(f"FCParamGroup[@Name='{name}']")
            if child is None:
                child = ET.SubElement(node, "FCParamGroup", Name=name)
            node = child
        return node

    def assign(path, name, value):
        node = group(path)
        for old in list(node):
            if old.get("Name") == name:
                node.remove(old)
        tag = "FCBool" if isinstance(value, bool) else "FCText"
        entry = ET.SubElement(node, tag, Name=name)
        if isinstance(value, bool):
            entry.set("Value", str(int(value)))
        else:
            entry.text = value

    for name in ("ComboView", "TreeView", "PropertyView", "DAGView", "TaskWatcher"):
        assign("BaseApp/Preferences/DockWindows/" + name, "Enabled", False)
    assign("BaseApp/Preferences/DockWindows", "ActivateOverlay", False)
    for name in (
        "Std_ComboView",
        "Std_TreeView",
        "Std_PropertyView",
        "Std_TaskView",
        "Std_SelectionView",
        "Std_ReportView",
        "Std_PythonView",
    ):
        assign("BaseApp/MainWindow/DockWindows", name, False)
    assign("BaseApp/Preferences/Mod/Start", "ShowOnStartup", False)
    assign("BaseApp/Preferences/General", "AutoloadModule", "AeroWorkbench")
    assign("BaseApp/Preferences/General", "LastModule", "AeroWorkbench")
    for entry in list(group("BaseApp/Preferences/MainWindow")):
        if entry.get("Name") == "MainWindowState":
            group("BaseApp/Preferences/MainWindow").remove(entry)
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def prepare(config, state_dir, host):
    _closed(host)
    config, state_dir = Path(config).absolute(), Path(state_dir).absolute()
    record = state_dir / "state.json"
    if record.exists():
        raise ValueError(
            "State directory already used; preserve it and choose a new one"
        )
    original = config.read_bytes()
    prepared = profile_bytes(original)
    mode = stat.S_IMODE(config.stat().st_mode)
    state_dir.mkdir(parents=True, exist_ok=True)
    backup = state_dir / "original-user.cfg"
    with backup.open("xb") as output:
        output.write(original)
        output.flush()
        os.fsync(output.fileno())
    backup.chmod(mode)
    state = {
        "schema_version": 1,
        "active": True,
        "config": str(config),
        "backup": str(backup),
        "original_sha256": hashlib.sha256(original).hexdigest(),
        "original_mode": mode,
        "prepared_sha256": hashlib.sha256(prepared).hexdigest(),
    }
    _atomic(record, (json.dumps(state, indent=2) + "\n").encode(), 0o600)
    _atomic(config, prepared, mode)
    return {"active": True, "original_backup_verified": backup.read_bytes() == original}


def restore(config, state_dir, host):
    _closed(host)
    config, record = Path(config).absolute(), Path(state_dir) / "state.json"
    state = json.loads(record.read_text())
    if state.get("schema_version", 1) != 1:
        raise ValueError("Unsupported profile-state schema")
    if str(config) != state["config"]:
        raise ValueError("Profile state belongs to a different configuration")
    if not state["active"]:
        return {"active": False, "already_restored": True}
    backup = Path(state["backup"])
    original = backup.read_bytes()
    if hashlib.sha256(original).hexdigest() != state["original_sha256"]:
        raise ValueError(
            "Original backup checksum mismatch; configuration left untouched"
        )
    mode = state.get("original_mode", stat.S_IMODE(backup.stat().st_mode))
    _atomic(config, original, mode)
    if config.read_bytes() != original:
        raise ValueError("Restored configuration verification failed")
    state["active"] = False
    state["restored_original_hash_verified"] = True
    _atomic(record, (json.dumps(state, indent=2) + "\n").encode(), 0o600)
    return {"active": False, "restored_original_hash_verified": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "restore"))
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--state-dir", required=True, type=Path)
    parser.add_argument("--host-executable", required=True, type=Path)
    args = parser.parse_args()
    operation = prepare if args.operation == "prepare" else restore
    try:
        result = operation(args.config, args.state_dir, args.host_executable)
    except (ValueError, OSError, ET.ParseError) as exc:
        parser.exit(1, f"UI profile: {exc}\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
