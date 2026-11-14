"""Manage only the developer symlink owned by this checkout."""

from pathlib import Path


def install_link(source, mod_directory):
    source = Path(source).resolve()
    if not (source / "InitGui.py").is_file():
        raise ValueError("Workbench source must contain InitGui.py")
    target = Path(mod_directory) / "AeroWorkbench"
    if target.is_symlink() and target.resolve() == source:
        return target
    if target.exists() or target.is_symlink():
        raise FileExistsError(f"Refusing to replace an existing workbench: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.symlink_to(source, target_is_directory=True)
    return target


def remove_link(source, mod_directory):
    target = Path(mod_directory) / "AeroWorkbench"
    if not target.exists() and not target.is_symlink():
        return False
    if not target.is_symlink() or target.resolve() != Path(source).resolve():
        raise FileExistsError(
            f"Refusing to remove a workbench not owned here: {target}"
        )
    target.unlink()
    return True
