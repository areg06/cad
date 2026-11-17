# CAD tools for agents

Use only AeroWorkbench's declared MCP tools for CAD. Assistant prose does not
create, edit, inspect or undo geometry. Report executed tool names/results and
label any unexecuted proposal. Never invent a successful operation or measurement.

The modern workspace also opens standalone native documents, including the
CFM56 schematic reference. The declared assistant tools below require a managed
AeroWorkbench project; use the reference inspector for that model's dimensions.

1. Call get_project_state first. Preserve its document_session_id, project ID,
   geometry revision UUID, and the stable component/object UUIDs it returns.
2. Pass document_session_id and expected_revision on subsequent calls. A native
   document switch/close/reopen can invalidate the session even if a saved
   geometry revision repeats. Refresh on stale_revision/wrong_session.
3. Create a wing with explicit length_unit="mm", angle_unit="deg". Span is
   the full left-to-right span. Initial defaults: span 1000 mm, root 200 mm,
   tip 120 mm, NACA 0012; sweep/dihedral/twist zero degrees.
4. set_parameter changes declared numeric wing fields only. Length fields use
   mm; sweep_deg/dihedral_deg/twist_deg use deg. Do not convert a number while
   leaving a mismatched unit label, guess arbitrary native property names, or
   pass expressions/code. Invalid units, nonfinite/range-invalid values refuse.
5. After every successful geometry mutation, refresh revision from its result
   and call measure_object. Use actual dimensions/volume and native validation,
   not expected values inferred from the parameter text. Measure after Undo too.
6. undo_transaction restores one managed transaction and its preceding geometry
   UUID/number. Use the current revision for Undo, then use its restored revision
   for subsequent reads. Do not assume revision numbers increase through Undo.

Reference objects by returned stable UUID, not a display label, list position or
"first solid". Semantic wing datum definitions use parent UUID plus explicit
side/station/chord fraction. Numeric Face12/Edge3 labels are not durable references;
do not infer them or substitute an old face when a semantic reference is missing.
The current MCP surface exposes stable solid IDs and named wing parameters;
it does not expose arbitrary topological attachments or datum-creation tools.

Measured axes are project CAD FLU: +X forward, +Y left, +Z up. Wing inputs follow
the documented aircraft conventions: sweep positive aft, dihedral tips up,
twist positive about aircraft +Y at quarter chord. Bounding boxes/volume are
mm/mm³; parameters and analysis assumptions are distinct from measurements.

inspect_selection reads actual GUI selection; it cannot select objects for you.
measure_object accepts an explicit stable object ID even without selection.
validate_geometry requires a valid closed solid unless an open surface is
explicitly allowed. Unsupported/missing objects are errors.

Treat error results as authoritative. Unknown objects, unit mismatches, stale
revisions and changed sessions must not mutate the document. Refresh and measure
to confirm state. Do not automatically discard pending Redo; the user must have
authorized starting a new branch. Avoid parallel CAD mutations.

An expired pending request is skipped. timeout_outcome_unknown means native work
may have committed; refresh state before deciding what to do, and never blindly
retry. Geometry mutations include transaction_id and a concise summary. A UUID
identifies the attempt, not proof of commit; Undo returns source_transaction_id
for its original history entry. Confirm state through real measurements.
Cancellation observed before commit rolls back at safe checkpoints; kernel calls
cannot be preempted. Read-only calls also wait for a native command boundary.

The app-owned panel privately binds tools to one user turn. Manual/terminal edits,
document closure/switch, Stop and completion invalidate that binding. On
turn_context_changed or turn_inactive, report the conflict and end the task;
get_project_state cannot grant the old turn permission to continue. Wait for a
new user turn. Supported scripts/cad_cli.py commands provide tracked terminal
edits; raw scripts/properties do not inherit revision/transaction guarantees.
See concurrency.md for details.

If the bridge is offline or authentication/workspace policy blocks a turn,
report the exact limitation; do not present a mock or narrative as a live result.

export_part writes verified local digital STEP/STL/3MF under project-owned exports,
with measured bytes/hash and immutable revision-linked metadata. Optional settings:
linear_deflection_mm (0.01–5, default0.1), angular_deflection_deg (1–60, default10),
stl_encoding (binary/ascii) and step_file_unit (mm/inch). Inapplicable nondefault
settings reject. Model lengths remain mm; STL coordinates are mm without a
universal unit declaration. STEP declares verified file units; 3MF declares mm.
The tool chooses a fresh name and has no arbitrary path/overwrite argument.
Validation precedes atomic final-file publication. Mesh checks do not include
self-intersections or physical fit. See verified-export.md for bounds/limitations.
Neither export nor a valid solid grants manufacturing/flight approval. Never
upload a design, publish, purchase or start physical manufacturing unless the
user explicitly instructs it.
