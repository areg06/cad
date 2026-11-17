# AeroWorkbench local0.3.0 user guide

Install the local workbench into a compatible FreeCAD profile and select
AeroWorkbench. The modern workspace has a component navigator, focused inspector
and compact header. Create a wing, plate, sleeve or fuselage section with Create.
Select a component to edit its dimensions; use Undo/Redo and
Save As to keep recoverable native/sidecar pairs. Open the supplied legacy fixture
to check compatibility without overwriting it.

Use⌘K for command search, the left-hand Assistant/Terminal buttons for optional
panels, and the overflow menu for Advanced tools. See modern-workspace.md for
navigation, the standalone engine editor and validated STEP export.

The assistant and terminal are explicit optional panels. Configure your external
Codex installation/authentication and any worker paths before using them. Their
external terminal directory and MCP interpreter settings are documented in
install-macos.md; both are required for the corresponding installed-addon panel.
Availability is not inferred from the package's presence. Keep credentials out
of diagnostics and design outputs. No remote/paid solver is enabled by default.

Verified digital export checks mesh topology, scale and declared print-profile
fit. Physical printing, material strength, supports/adhesion and flight/engine
qualification remain unvalidated. Rendering is a separate external Blender job.
Aircraft assemblies support explicit placements and sourced mass; missing mass
stays unavailable. The engine display is static illustrative geometry.

The installed scripts/check_performance.py and check_gas_turbine.py expose bounded
preliminary math and the educational ideal Brayton reference. Run with -B and
PYTHONDONTWRITEBYTECODE=1. Inputs explicitly declare units, sources and applicability;
missing/out-of-envelope predictions are withheld. The span sweep and constrained
grid scripts save actual mathematical candidate results and keep source CAD
unchanged. Their assigned-coefficient ranking is method-dependent, with no new
native BREP, recomputed aerodynamic polar, trim/stall or global optimum claim.

External XFOIL/OpenVSP/SU2/Gmsh/CalculiX and remote-worker profiles require their
separately verified runtimes/configuration and validation data; none is bundled
or started automatically. Research benchmark datasets/scripts remain in the full
checkout. The local package includes only generated example inputs, not those
third-party datasets or experimental validation. Advanced real-engine component,
thermal, life and rotor-dynamics branches await their required engineering data.

Run scripts/aeroworkbench_package.py diagnose for package/runtime identity and
optional dependency discoverability. See install-macos.md for compatible host,
owned removal, snapshot migration and rollback. Preserve projects outside the
installed addon and retain original native/sidecar pairs.
