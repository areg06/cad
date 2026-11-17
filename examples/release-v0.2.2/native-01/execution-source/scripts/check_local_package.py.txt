#!/usr/bin/env python3
"""Use the shared guarded native harness with a private installed user-data root."""

import importlib.util
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "releases/0.2.0/AeroWorkbench-0.2.0-local.zip"


def harness():
    spec = importlib.util.spec_from_file_location(
        "local_package_native_harness", ROOT / "scripts/check_assemblies.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    from aeroworkbench.adapters.distribution import inspect_install, install_package

    class ScopedProcesses:
        """Real process factory; only add registered isolated directory variables."""

        def __getattr__(self, name):
            return getattr(subprocess, name)

        def Popen(self, arguments, **kwargs):
            environment = dict(kwargs["env"])
            work = Path(environment["AWB_WORK_DIR"])
            data = work / "user-data/v27-1"
            home = work / "home"
            data.mkdir(parents=True, exist_ok=True)
            home.mkdir(exist_ok=True)
            target = data / "Mod/AeroWorkbench"
            if not target.exists():
                install_package(ROOT / ARCHIVE, data / "Mod")
            inspect_install(target)
            environment.update(
                HOME=str(home),
                FREECAD_USER_HOME=str(home),
                FREECAD_USER_DATA=str(data),
                FREECAD_USER_TEMP=str(work),
                AWB_INSTALLED_ROOT=str(target),
            )
            kwargs["env"] = environment
            if module.memory_pressure_flag() != 1:
                raise module.ResourceAdmissionBlocked(
                    "Pressure changed while preparing isolated package directories"
                )
            return subprocess.Popen(arguments, **kwargs)

    extra = (
        ARCHIVE,
        "scripts/check_local_package.py",
        "tests/freecad/local_package.FCMacro",
        "src/aeroworkbench/adapters/distribution.py",
        "scripts/aeroworkbench_package.py",
        "freecad/AeroWorkbench/Init.py",
        "freecad/AeroWorkbench/InitGui.py",
        "packaging/package.xml",
        "packaging/NOTICES.md",
        "packaging/LICENSE.local.txt",
    )
    module.SOURCES = tuple(dict.fromkeys((*module.SOURCES, *extra)))
    module.MACRO = "tests/freecad/local_package.FCMacro"
    module.CASE_KIND = "prospective clean-profile installed-package console validation"
    module.POLICY = {
        **module.POLICY,
        "sampled_memory_stop_bytes": 1024 * 1024**2,
        "prelaunch_wait_s": 30,
    }
    module.subprocess = ScopedProcesses()
    return module


if __name__ == "__main__":
    harness().main()
