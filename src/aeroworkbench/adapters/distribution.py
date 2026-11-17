"""Deterministic local source package and ownership-preserving installation."""

import hashlib
import stat
import zipfile
from pathlib import Path, PurePosixPath

from aeroworkbench import __version__
from aeroworkbench.domain.jobs import canonical
from aeroworkbench.domain.manifest import decode_json, portable_path

ROOT = Path(__file__).resolve().parents[3]
NAME = "AeroWorkbench"
MAX_BYTES = 32 * 1024**2
EXTRA = {
    "freecad/AeroWorkbench/Init.py": "Init.py",
    "freecad/AeroWorkbench/InitGui.py": "InitGui.py",
    "packaging/package.xml": "package.xml",
    "packaging/LICENSE.local.txt": "LICENSE.local.txt",
    "packaging/NOTICES.md": "NOTICES.md",
    "docs/install-macos.md": "docs/install-macos.md",
    "docs/user-guide.md": "docs/user-guide.md",
    "docs/cad-tool-guide.md": "docs/cad-tool-guide.md",
    "docs/modern-workspace.md": "docs/modern-workspace.md",
    "integrations/mcp/server.py": "integrations/mcp/server.py",
    "integrations/mcp/requirements.lock": "integrations/mcp/requirements.lock",
    "integrations/terminal_native/shim.cpp": "integrations/terminal_native/shim.cpp",
    "integrations/terminal_native/CMakeLists.txt": (
        "integrations/terminal_native/CMakeLists.txt"
    ),
    "examples/release-v0.1/project/release.FCStd": "examples/release.FCStd",
    "examples/release-v0.1/project/release.awb.json": "examples/release.awb.json",
    "examples/durable-wing/wing.FCStd": "examples/legacy-wing/wing.FCStd",
    "examples/durable-wing/wing.awb.json": "examples/legacy-wing/wing.awb.json",
    "benchmarks/performance/analytic-aircraft.json": "examples/analytic-aircraft.json",
}
EXTRA["benchmarks/engine-analysis/ideal-brayton-reference.json"] = (
    "examples/ideal-brayton.json"
)
COMPANIONS = (
    "check_performance.py",
    "check_gas_turbine.py",
    "check_span_sweep.py",
    "check_optimization.py",
    "aeroworkbench_package.py",
    "build_terminal.py",
)


def _raw(path, limit=2_000_000):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Regular package file required")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Package file exceeds bound")
    return data


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _manifest(data):
    if not isinstance(data, dict) or (
        type(data.get("schema_version")) is not int
        or data["schema_version"] != 1
        or data.get("kind") != "AeroWorkbench local source package"
        or data.get("name") != NAME
        or not isinstance(data.get("version"), str)
        or not data["version"]
        or not isinstance(data.get("files"), dict)
        or not 1 <= len(data["files"]) <= 800
    ):
        raise ValueError("Unsupported package inventory schema/identity")
    for name, row in data["files"].items():
        portable_path(name)
        if (
            name == "awb-package.json"
            or not isinstance(row, dict)
            or (
                set(row) != {"bytes", "sha256"}
                or type(row["bytes"]) is not int
                or not 0 <= row["bytes"] <= 2_000_000
                or not isinstance(row["sha256"], str)
                or len(row["sha256"]) != 64
            )
        ):
            raise ValueError("Invalid package payload descriptor")
    return data


def build_package(destination):
    files = {}
    paths = sorted((ROOT / "src/aeroworkbench").rglob("*"))
    for path in paths:
        if path.is_file() and path.suffix in (".py", ".json", ".svg", ".html", ".qss"):
            files[str(path.relative_to(ROOT))] = _raw(path)
    for name in COMPANIONS:
        files["scripts/" + name] = _raw(ROOT / "scripts" / name)
    for source, destination_name in EXTRA.items():
        files[destination_name] = _raw(ROOT / source)
    if len(files) > 800 or sum(map(len, files.values())) > MAX_BYTES:
        raise ValueError("Local package exceeds file/size bound")
    manifest = {
        "schema_version": 1,
        "kind": "AeroWorkbench local source package",
        "name": NAME,
        "version": __version__,
        "supported_host": "weekly2026.11.11 arm64;27.1.0dev/Python3.13.18/Qt6.11.3",
        "redistribution": "UNLICENSED; private local evaluation only",
        "files": {
            name: {"bytes": len(raw), "sha256": _sha(raw)}
            for name, raw in sorted(files.items())
        },
    }
    files["awb-package.json"] = (canonical(manifest) + "\n").encode()
    destination = Path(destination)
    if destination.is_symlink() or destination.exists():
        raise ValueError("Fresh package filename required")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(
        destination, "x", zipfile.ZIP_DEFLATED, compresslevel=9
    ) as out:
        for name, raw in sorted(files.items()):
            info = zipfile.ZipInfo(NAME + "/" + name, (2026, 11, 17, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            out.writestr(info, raw)
    return {
        "package": str(destination),
        "sha256": _sha(destination.read_bytes()),
        "payload_files": len(files),
        "uncompressed_bytes": sum(map(len, files.values())),
    }


def read_package(archive):
    if Path(archive).is_symlink() or Path(archive).stat().st_size > MAX_BYTES:
        raise ValueError("Regular bounded package archive required")
    files = {}
    names = set()
    total = 0
    with zipfile.ZipFile(archive) as package:
        entries = package.infolist()
        if len(entries) > 801:
            raise ValueError("Too many package entries")
        for entry in entries:
            prefix = NAME + "/"
            if not entry.filename.startswith(prefix) or entry.is_dir():
                raise ValueError("Unsupported package member")
            name = entry.filename[len(prefix) :]
            portable_path(name)
            if name in names or stat.S_IFMT(entry.external_attr >> 16) != stat.S_IFREG:
                raise ValueError("Duplicate/nonregular package member")
            names.add(name)
            total += entry.file_size
            if entry.file_size > 2_000_000 or total > MAX_BYTES:
                raise ValueError("Expanded package exceeds bound")
        for entry in entries:
            files[entry.filename[len(NAME) + 1 :]] = package.read(entry)
    manifest = _manifest(decode_json(files.pop("awb-package.json").decode()))
    if manifest.get("kind") != "AeroWorkbench local source package" or (
        type(manifest.get("schema_version")) is not int
        or manifest.get("schema_version") != 1
        or manifest.get("name") != NAME
        or manifest.get("version") != __version__
        or set(manifest["files"]) != set(files)
    ):
        raise ValueError("Package identity/inventory mismatch")
    for name, raw in files.items():
        if manifest["files"][name] != {"bytes": len(raw), "sha256": _sha(raw)}:
            raise ValueError("Package payload checksum mismatch")
    for required in ("Init.py", "InitGui.py", "package.xml", "LICENSE.local.txt"):
        if required not in files:
            raise ValueError("Incomplete workbench package")
    return manifest, files


def install_package(archive, mod_directory):
    manifest, files = read_package(archive)
    mod_directory = Path(mod_directory)
    if mod_directory.is_symlink():
        raise ValueError("Mod directory link refused")
    mod_directory.mkdir(parents=True, exist_ok=True)
    target = mod_directory / NAME
    target.mkdir(mode=0o700, exist_ok=False)  # Never adopt/overwrite another addon.
    # Entry points last. Interrupted installs remain visible as incomplete owned files.
    order = sorted(
        files, key=lambda name: (name in ("Init.py", "InitGui.py", "package.xml"), name)
    )
    for name in order:
        path = target / PurePosixPath(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as output:
            output.write(files[name])
        path.chmod(0o644)
    with (target / "awb-package.json").open("xb") as stream:
        stream.write((canonical(manifest) + "\n").encode())
    inspect_install(target)
    return target


def inspect_install(target):
    target = Path(target)
    if target.is_symlink() or not target.is_dir():
        raise ValueError("Regular owned installation required")
    manifest = _manifest(decode_json(_raw(target / "awb-package.json").decode()))
    if (
        manifest.get("kind") != "AeroWorkbench local source package"
        or manifest.get("name") != NAME
    ):
        raise ValueError("Not an owned AeroWorkbench installation")
    paths = list(target.rglob("*"))
    if len(paths) > 1600 or any(p.is_symlink() for p in paths):
        raise ValueError("Linked/excessive installation refused")
    actual = {str(p.relative_to(target)) for p in paths if p.is_file()}
    if actual != set(manifest["files"]) | {"awb-package.json"}:
        raise ValueError("Unlisted/missing installation files; preserve before removal")
    for name, expected in manifest["files"].items():
        portable_path(name)
        raw = _raw(target / name)
        if {"bytes": len(raw), "sha256": _sha(raw)} != expected:
            raise ValueError("Modified installation; preserve before removal")
    return manifest


def uninstall_package(target):
    target = Path(target)
    manifest = inspect_install(
        target
    )  # Verify the entire tree before deleting any file.
    for name in manifest["files"]:
        (target / name).unlink()
    (target / "awb-package.json").unlink()
    for path in sorted(
        (p for p in target.rglob("*") if p.is_dir()),
        key=lambda p: len(p.parts),
        reverse=True,
    ):
        path.rmdir()
    target.rmdir()
    return {
        "removed_owned_files": len(manifest["files"]) + 1,
        "version": manifest["version"],
    }
