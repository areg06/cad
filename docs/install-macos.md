# Local macOS installation and upgrades

This unsigned local0.2.1 workbench ZIP is separate from the developer symlink.
The tested target is Apple Silicon/macOS26.5 with FreeCAD weekly2026.11.11
(27.1.0devR20261110), embedded Python3.13.18 and Qt6.11.3. Other host builds are
untested. Core source uses Python3.10+; OpenVSP's optional native ABI specifically
requires the separately verified3.13 worker. No Python/Qt/solver runtime is bundled.

Use an existing compatible host; keep it closed while installing/upgrading.
Read NOTICES.md/LICENSE.local.txt and verify the archive SHA256 against the local
release receipt. Checksums detect changes; this package has no publisher signature.
No project-wide redistribution license or public maintainer is assigned, and no
external publication is authorized. The documented no-maintainer metadata address
is a placeholder, not a support contact.

Build with the checkout's Python:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/aeroworkbench_package.py build \
  --output <fresh-package.zip>
```

The builder includes only explicit project source/resources, companion command
and build scripts, project C++/MCP sources, guides and generated sample CAD/JSON.
It excludes downloaded
runtimes, credentials, preferences, logs, cache and third-party publications/data.
Repeated builds with identical payload and Python/zlib toolchain are byte-identical.
awb-package.json lists every payload file except itself. package.xml uses the
[official metadata format](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Package_Metadata.md).
No Addon Manager registration or hosted repository is asserted.

Choose the actual user Mod directory from App.getUserAppDataDir()/Mod, as described
in [FreeCAD's workbench guide](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Workbench_creation.md).
For a disposable clean profile, create an empty user-data directory and set
FREECAD_USER_DATA to it before launching the host, with separate --user-cfg and
--system-cfg files. The selected host's pinned ApplicationDirectories.cpp verifies
that an existing custom user-data path is used without appending subdirectories.
An absent directory makes the variable ineffective: create it first and verify
the actual App.getUserAppDataDir() and imported package path inside the host.
This leaves the existing developer symlink and global preferences untouched.
For the pinned host use an existing user-data/v27-1 directory to identify the
current version explicitly and avoid unrelated configuration migration.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/aeroworkbench_package.py install \
  --archive <package.zip> --mod-directory <user-data>/Mod
PYTHONDONTWRITEBYTECODE=1 python3 -B <user-data>/Mod/AeroWorkbench/scripts/aeroworkbench_package.py diagnose
```

The installed layout is Mod/AeroWorkbench/{Init.py,InitGui.py,package.xml,src,scripts,...}.
The helper refuses existing files/directories/symlinks at that addon target. It
does not replace the source checkout's developer symlink or change an app bundle.
Interrupted installations remain incomplete; do not treat them as installed.
Optional tools are lazy: PATH/module diagnostics report discoverability only,
not correct ABI/API, authentication or a functioning integration. Configure and
verify each solver/worker separately using its documented adapter/runtime setup.
No package startup launches solvers, purchases services or sends designs remotely.

The terminal and assistant require external runtimes. Before starting FreeCAD,
set AWB_TERMINAL_DIRECTORY to the absolute directory containing your locally
built terminal manifest.json, libawb_terminal.dylib and widget resources. Its
binary and bundled project shim hashes must match; Qt6.11.3/arm64 is mandatory.
Alternatively build it locally using the included scripts/build_terminal.py and
integrations/terminal_native sources, with separately installed CMake/zstandard
and the pinned downloads described in that script. No downloaded widget/SDK or
compiled library is included in this ZIP or installed automatically.

Set AWB_MCP_PYTHON to an absolute executable Python in your separately prepared
MCP2.3 environment (requirements are in integrations/mcp/requirements.lock).
The package supplies its own integrations/mcp/server.py and cad-tool-guide.md;
the configured environment supplies the SDK. The developer defaults remain
.deps/terminal-native and .venv-mcp under the checkout. Missing native terminal
or MCP dependencies produce explicit unavailable/error states. Codex CLI0.169.0
and its existing authentication are external; never copy auth into the addon.
Environment settings select trusted local executable code and must be deliberate.

Before an upgrade, archive the exact installed addon, its inventory and your
native project/sidecar pairs outside that addon. Inspect/remove only an unchanged
owned installation, then install the new archive. Keep the old ZIP for rollback:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/aeroworkbench_package.py inspect --target <addon>
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/aeroworkbench_package.py remove --target <addon>
```

Removal verifies all listed hashes and refuses links, modified or unlisted files
before deleting anything. Preserve such files outside the addon and investigate;
the helper never deletes another addon or a development symlink. Roll back by
removing the unchanged new version and reinstalling the retained old ZIP. Keep
work/project files outside the addon so removal cannot remove them.

Project schemas1/2 are supported; future schemas refuse instead of guessing.
Open an older native project in the host and Save As a new native/sidecar pair,
preserving originals. Adding schema2 recipes performs the existing host migration.
Standalone JSON project snapshots also have an explicit copy-only1->2 command:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B scripts/aeroworkbench_package.py migrate-snapshot \
  --input <old-project.json> --output <fresh-project-v2.json>
```

This preserves IDs/geometry and never edits embedded FCStd data or a paired
sidecar alone. Unsupported newer schemas are rejected before output. Use the
saved original pair for rollback/recovery and the project's existing recovery
checkpoints for interrupted editing. Do not mix a migrated JSON copy with an
unmodified native document and call it a valid pair.

Clean-profile native tests on this Mac are separate from clean-machine testing.
No second Mac, signing/notarization or experimental/physical validation is implied.
A workbench source ZIP is not a signed standalone macOS application. If later
shipping an app/installer, resolve redistribution, Apple signing identity,
notarization and Gatekeeper requirements with the actual distribution plan;
this task does not enroll an account, buy certificates or publish anything.
