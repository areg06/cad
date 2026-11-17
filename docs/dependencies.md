# Dependency register

Current local0.2.2 [payload inventory](../releases/0.2.2/payload-inventory.json)
and [notices](../packaging/NOTICES.md) cover193project source/resource/example
files, including project C++/MCP adapter/build sources. No external host/library/
SDK/solver binary or research dataset is bundled. Dated observations below remain
historical records of separately installed dependencies, without a blanket
redistribution review. Public project licensing remains unresolved; this local
artifact is UNLICENSED for evaluation.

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

The pure core has zero third-party runtime dependencies. Project source licensing
is unresolved; no license or distribution rights are inferred from dependencies.

## Prompt17 optional native terminal

| Component | Actual version / role | Source and constraints |
| --- | --- | --- |
| QTermWidget | 2.5.0; maintained Konsole-derived native Qt widget/PTY/parser | [Pinned upstream](https://github.com/lxqt/qtermwidget/tree/2.5.0), source archive SHA256 recorded in local build manifest. Upstream GPL-2.0-or-later with separately licensed compatible files; LICENSE retained. Redistribution remains a separate audit. |
| Local C ABI adapter | `integrations/terminal_native`; ~800KiB dylib under ignored `.deps/terminal-native` | Compiles the unchanged maintained widget source plus narrow project-owned bridge. Uses existing host Qt6.11.3; no second PySide ABI. Loader checks Qt/architecture and source/binary hashes. |
| Qt SDK build input | conda-forge qt6-main6.11.3, osx-arm64 `pl5321h5e99df6_1` | [Exact package](https://conda.anaconda.org/conda-forge/osx-arm64/qt6-main-6.11.3-pl5321h5e99df6_1.conda), SHA256 pinned in build script.275688592 extracted file bytes in ignored tmp, headers only used for compilation; dylib links installed FreeCAD Qt. SDK libraries are not added to the host runtime. |
| CMake / zstandard | 4.4.5 /0.25.0 in developer `.venv` | Build-only PyPI tools; no FreeCAD/core install. CMake project uses installed host moc/uic, one compiler at a time. |

Native pyside6-qtermwidget0.6.6.11.2 wheel was evaluated but not installed: it
requires Qt/PySide/shiboken6.11.2 and expects framework/abi3 install names absent
from this conda-based6.11.3 host. Native source/C-ABI integration resolves that
packaging obstacle without changing vendor files. Existing QtWebEngine Python
stubs also failed actual import because underlying host libraries are absent.
The downloaded xterm6.0.0/addon-fit0.11.0 candidates stay under ignored spike data;
no WebEngine runtime or JS terminal assets are added to the product.

## Prompt20 local slicer

PrusaSlicer2.9.7 official universal macOS app is installed independently at
`~/Applications/PrusaSlicer-2.9.7.app`. The official142446004-byte DMG digest and
both source/copied app deep/strict signatures were verified; only the app was
copied, no drivers. GNU AGPL version3 upstream; see
[pinned license](https://github.com/prusa3d/PrusaSlicer/blob/version_2.9.7/LICENSE).
It runs isolated local `--info` imports with one thread, without slicing or printer
commands. No new Python/core/host dependencies. CLI version/help, hashes,
assumptions and actual file checks are in [print preparation](print-preparation.md).
An existing signed-in GUI session is separate from the temporary CLI data dir;
no account data is read or retained. Redistribution is not authorized/audited.

## Prompt21 separate Blender CPU worker

Blender4.5.16 LTS arm64, build3f6797307da5, installed independently at
`~/Applications/Blender-4.5.16.app`. Official DMG311568732 bytes matches the
published SHA256 and source/copied app strict deep signatures. Installed help,
RNA probe and pinned source verify the background/glTF/Cycles interface. One
CPU thread; no CUDA, Metal or Apple GPU option selected. No Python/core/FreeCAD
runtime dependency added. See [rendering APIs, source and evidence](rendering.md).

Bundled copyright identifies GPL-2.0-or-later source and dependencies compatible
with GPL3-or-later, with separate SPDX notices included. This records observed
notices rather than authorizing redistribution; the full inventory remains41.
