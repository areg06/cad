# Dependency register

Audit date: 2026-11-14. This records tools actually used or selected. Nothing is
bundled for redistribution yet; a later package audit must inspect all bundled
notices and dependencies separately.

| Component | Version / path | Source and role | License identifier / evidence |
| --- | --- | --- | --- |
| Python developer runtime | 3.13.0; `/Library/Frameworks/Python.framework/Versions/3.13` | Existing Python.org framework; creates `.venv` | PSF-2.0; [Python license](https://docs.python.org/3/license.html) |
| Git | 2.39.5 (Apple Git-154); `/usr/bin/git` | Existing Apple Command Line Tools; local version control | GPL-2.0-only; [upstream COPYING](https://github.com/git/git/blob/master/COPYING); Apple bundle includes separate notices |
| Codex CLI | 0.169.0; `~/.codex/packages/standalone/releases/0.169.0-aarch64-apple-darwin/bin/codex` | Existing native standalone package; live ChatGPT-authenticated turn verified | Apache-2.0 for upstream CLI source; [source license](https://github.com/openai/codex/blob/main/LICENSE); binary bundle notices not audited for redistribution |
| FreeCAD | 1.1.4; `~/Applications/FreeCAD.app`; verified arm64 image and signed bundle | [Official release](https://github.com/FreeCAD/FreeCAD/releases/tag/1.1.4); CAD host | LGPL-2.1-or-later for core; [release LICENSE](https://github.com/FreeCAD/FreeCAD/blob/1.1.4/LICENSE); bundled third-party licenses require separate inventory |
| FreeCAD Python | 3.11.14; app `Contents/Resources/bin/python` | Bundled conda-forge osx-arm64 runtime; live version and core check verified | Python-2.0 per bundled conda metadata |
| FreeCAD Qt / PySide6 | Both 6.8.3; app `Contents/Resources`; exposed as `PySide` compatibility alias | Bundled `qt6-main` and `pyside6` osx-arm64 packages; no second Qt installed | Both LGPL-3.0-only per bundled conda metadata; component notices still apply |
| pip | 24.2 in `.venv` | Venv bootstrap; development installation | MIT; installed package metadata |
| setuptools | Build requirement `>=61,<81`, isolated build dependency | PyPI via pip's isolated editable build; not a runtime dependency | MIT; [upstream license](https://github.com/pypa/setuptools/blob/main/LICENSE) |
| Ruff | 0.14.14 in `.venv` | PyPI native macOS arm64 wheel; lint/format only | MIT; installed distribution license files |
| unittest | Standard library of each Python runtime | Core test runner | Included in Python license |
| matplotlib (preview only) | 3.11.2 in the adopted host Python | Existing bundled installation, Agg preview of actual airfoil polygons; not a core dependency | [Upstream licensing](https://matplotlib.org/stable/project/license.html); full bundle notices remain prompt 41 |
| FreeCAD developer host | weekly-2026.11.11, actual 27.1.0dev build 20261110; `~/Applications/FreeCAD-weekly-2026.11.11.app` | [Official weekly](https://github.com/FreeCAD/FreeCAD/releases/tag/weekly-2026.11.11); utility 45 compatibility and prompt 04 GUI checks passed | FreeCAD core LGPL-2.1-or-later; full bundled notices deferred to prompt 41 |
| Developer host Python | 3.13.18 arm64 | Embedded runtime; 14 core tests pass | Bundled `Resources/lib/python3.13/LICENSE.txt` contains PSF and historical Python notices |
| Developer host Qt / PySide6 | 6.11.3 / 6.11.3 | Live Qt version, `libQt6Core.6.11.3.dylib`, PySide6 dist-info Name/Version verified | Upstream Qt/PySide licensing includes LGPLv3, GPL and commercial options; this candidate's PySide METADATA has only Name/Version, no license field. [Qt licensing](https://doc.qt.io/qt-6/licensing.html), [PySide notices](https://doc.qt.io/qtforpython-6/licenses.html). Exact redistributed component inventory remains prompt 41. |

The pure core has zero third-party runtime dependencies. No solver, renderer or
additional Qt installation has been made. Project source licensing is unresolved;
no license or distribution rights are inferred from dependencies.
