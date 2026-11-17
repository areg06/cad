# Local package notices

The actual payload is project Python source, project SVG/HTML/JSON resources,
companion command/build scripts, project C++ shim/CMake and MCP adapter sources,
generated CAD fixtures and local documentation.
Every payload file is listed with size/hash in awb-package.json. No executable,
Python distribution, Qt binding, solver, Codex binary, fonts, third-party library,
downloaded research paper, reference mesh or solver test suite is bundled.

The project has no assigned redistribution license: see LICENSE.local.txt.
Generated fixture ownership and a public maintainer/contact also remain unresolved
for external distribution. package.xml uses the FreeCAD-documented no-maintainer
placeholder address; it is not a project support contact or a claimed FreeCAD
endorsement. The package has no hosted repository or Addon Manager publication.

FreeCAD/Python/Qt are supplied by the separately installed host. Codex, MCP SDK,
Blender, slicers, XFOIL, OpenVSP/VSPAERO, SU2, Gmsh, CalculiX, NumPy/Matplotlib and
remote workers are optional external dependencies. Their presence/version/ABI and
applicable terms must be checked for the specific integration and any future
redistribution. Separating executables is not asserted to remove obligations.
They are neither shipped nor automatically downloaded, licensed or activated by
this local package. No blanket redistribution review for them is claimed.

The source integrates documented APIs and implements project algorithms; it does
not include the upstream implementation of those external tools. The package
builder uses an explicit allowlist, not a recursive copy of downloaded runtimes
or benchmark archives. Credentials, preferences, logs, private configuration,
caches and native app bundles are excluded.
