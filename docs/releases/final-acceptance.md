# AeroWorkbench local0.2.2 acceptance

Date:2026-11-17. **PASS for the bounded local digital/research release.** This
accepts prompt42's reviewable-release gate; individual numerical failures and
unresolved engineering inputs below retain their own status. No physical printing,
flight/engine qualification, public redistribution or publication is established.

The local checkpoint is `v0.2.2-local`, with production source frozen at
`ed8f59b`. Use the [local package](../../releases/0.2.2/AeroWorkbench-0.2.2-local.zip),
[installation/recovery guide](../install-macos.md), [user guide](../user-guide.md)
and [actual workflow outputs](../../examples/release-v0.2.2/inventory.json).
ZIP SHA256: `77e1e1564899b4b7f2dd061529e002861cc626bb33ea14d5fe2adbb2def9006c`.
The package has193files and includes project sources/resources, companion scripts,
project terminal/MCP bridge sources and generated examples. External hosts, SDKs,
native terminal libraries and solvers are separately installed.

## Supported capability and evidence

| Capability/check | Result | Evidence and boundary |
| --- | --- | --- |
| Actual installed new-project workflow | PASS, manual Terra plus native commands | GUI01 began with zero documents, created NACA0012 wing, edited1000->1040mm, Undo/Redo, saved and publicly reopened revision2. GUI02 loaded the installed0.2.2 addon and saved a fresh copy. [GUI01](../evidence/prompt42-manual-controls.json), [GUI02](../evidence/prompt42-manual-controls-02.json), [raw observations](../../examples/release-v0.2.2/gui-02/ui-result.json). |
| Independent geometry, transactions and recovery | PASS, actual fresh installed host | Native1040mm wing volume2218377.968726422mm³ versus independent polygon/loft formula2218377.9687264245mm³. Partial edit/missing-object batch rolled back; Undo/Redo, checkpoint recovery, fresh SaveAs and another-process reopen pass. Original UI pair unchanged. [Native create](../../examples/release-v0.2.2/native-01/create-result.json), [reopen](../../examples/release-v0.2.2/native-01/reopen-result.json). |
| STEP, binary STL,3MF | PASS, actual UI exports and independent reads |474220/54084/11398bytes respectively. Receipts/hash/revision/mm-scale match; fresh STEP read finds one valid closed solid and matching volume. Meshes are outward, closed and connected. General self-intersection/physical manufacturability remain unverified. [Independent exports](../evidence/prompt42-independent-exports.json), [files](../../examples/release-v0.2.2/gui-02/generated-project/exports/Wing.step). |
| CPU rendering and completed-preview freshness | PASS, actual Blender/native UI |640x480,16samples,one CPU thread. Kept a completed revision2 preview open, edited1080mm/revision3, and observed “Source changed; this image belongs to the recorded earlier revision.” Undo restored1040mm. [Manual evidence](../evidence/prompt42-manual-controls-02.json), [retained image](../assets/prompt42-render.png), [receipt](../../examples/release-v0.2.2/renders/d1c5780e-d329-45e7-9b71-df87cf99276e/worker-result.json). |
| Renderer cancellation | PASS, actual worker/API; GUI attempt inconclusive | Observed live owned Blender8107 at rendering boundary, cancelled through production event, confirmed process/group absent and no accepted result/partial image. The GUI Stop attempt finished before Stop took effect and is not counted as a cancellation pass. [Actual cancellation](../evidence/prompt42-actual-render-cancellation.json). |
| Native terminal | PASS, actual installed UI/external library | Start displayed `AWB42_TERMINAL_OK` and correct project directory; End closed the shell. Loader retains binary/shim/Qt/architecture checks. Requires explicit external native directory. [GUI evidence](../evidence/prompt42-manual-controls-02.json). |
| Codex and MCP | PASS for current connection/protocol checks | Installed assistant connected, listed gpt-6.1-sol and closed; no prompt/design was sent. Installed external MCP stdio discovers eight typed tools and produces structured offline errors.3SDK tests separately use in-process server/injected bridge cases. The actual model-mediated CAD edit is historical22 evidence, not a new42 turn. [Stdio](../evidence/prompt42-installed-MCP-stdio.json), [GUI](../evidence/prompt42-manual-controls-02.json), [historical actual turn](v0.1-acceptance.md). |
| Job failures, cancellation, staleness, restart | PASS for labelled lifecycle/contracts | Final497-test suites cover actual synthetic child crashes/partial/false results/log floods, cancellation/timeout/descendant cleanup, geometry/settings stale marks and abrupt controller death/restart. Injected boundaries stay labelled. Native rollback/recovery and actual renderer cancellation are separate live evidence. [Developer suite](../evidence/prompt42-final-core-developer.json). |
| Preliminary performance and installed optimization | PASS, actual mathematical CLI/save/replay | Known analytic powers81.25/275W reproduce; missing stability/CLmax remain unavailable. Assigned-coefficient span optimization repeats the1000mm grid winner,39.53125000000001W at25N/20m/s, with fresh independent evaluation.15analyses,1.150s outer monitored CLI. No new candidate BREP/polar, pitch trim, physical stall or global optimum. [Installed math](../evidence/prompt42-installed-math.json). |
| Gas-turbine reference | PASS, educational ideal-cycle math | User chose gas turbine; delegated default is learning/reference ideal constant-cp Brayton cycle. Installed monitored reference gives300000J/kg net work and0.5efficiency in0.062s. Constructed constants are not operating limits or real-engine stations. [Inputs/scope](../gas-turbine-requirements.md), [actual math](../evidence/prompt42-installed-math.json). |
| Mechanical recipes, assembly and static engine display | PASS within earlier observed scope | Parametric plate/sleeve/circular-station fuselage; box/cylinder linked assembly placements and explicit sourced/illustrative mass/CG/inertia; editable static engine display/casing digital export. Missing mass remains unavailable. Current domain/host implementations are regressed; earlier manual/native evidence remains historical. [Assembly34](../evidence/prompt34-acceptance.json), [display37](../evidence/prompt37-acceptance.json). |
| Package, migration and preservation | PASS locally | Byte-identical builds, isolated profile discovery, owned-only removal, legacy native schema1->2/fresh reopen and newer-schema refusal.193-file installed inventory intact; source336fence/original preferences/release exact, strict vendor seal0,14recorded owned PIDs absent. A second clean Mac is untested. [Package41](../evidence/prompt41-acceptance.json), [final preservation](../evidence/prompt42-final-preservation.json). |

## Numerical verification and unresolved physics

| Branch | Status | Actual scope/remaining limitation |
| --- | --- | --- |
| XFOIL/OpenVSP/VSPAERO | PASS for documented bounded regression/interface checks | Isolated2D and single-wing mathematical/research workflows with external pinned runtimes. Current suite reparses saved fixtures; these are historical native solves, not fresh42 executions. No complete-aircraft or experimental agreement inferred. [Aero regression](../evidence/prompt27-benchmarks.json), [VSPAERO](../openvsp-vspaero.md). |
| SU2 reference and3D M6 | FAIL retained for numerical acceptance | Executions/imports/quality/comparison tools work, but the reference longer-run convergence and all four M6 goldens fail.3D steady residual misses its registered target. Pressure comparison includes226NASA taps with exclusions/qualifications; no agreement pass. Channel study does not justify asymptotic order/Richardson/GCI. No predictive viscous aircraft CFD capability is accepted. [31 checks](../evidence/prompt31-acceptance.json), [29 convergence](../evidence/prompt29-reference-adapter.json). |
| Structural beam/modal/thermal | PASS for separate mathematical references | Homogeneous linear-static cantilever/equilibrium, first modal-frequency reference and steady linear thermal patch tests use native CalculiX. Not measured aircraft materials, printed-part allowables, nonlinear/contact/composites, flutter, fatigue or engine life. [32](../evidence/prompt32-acceptance.json), [33](../evidence/prompt33-acceptance.json). |
| One-way load transfer | PASS for restricted mathematical conservation | Prescribed analytic pressure/section forces map conservatively to affine prismatic structural fixtures with corrected native reaction equilibrium. No actual CFD/CAD coupling, accurate general bending stress/deflection or aeroelastic feedback. [35](../evidence/prompt35-acceptance.json). |
| Advanced real-engine analysis | BLOCKED on required engineering data; explicitly deferred | Architecture, operating conditions, component maps, combustion/loss/cooling/nozzle data, material/thermal limits, strength/life and rotor dynamics remain absent. No production engine worker exists. [Requirements/backlog](../gas-turbine-requirements.md). |
| Physical print/fit, experiment, flight | PENDING / not validated | Actual printer/material/process, coupon dimensions/fit, strengths and aircraft/engine qualification are unavailable. No printer or manufacturing commands issued. Numerical references and digital topology do not establish these. |

Research solver fixtures and third-party datasets remain in the checkout, excluded
from the local addon ZIP. Optional solver modules are not proof of configured/live
integrations on another Mac. Export-only worker bundles/local replay are supported;
no remote service deployment/design upload or authenticated cloud execution was
performed. The MCP contract remains eight wing-oriented tools; recipe/assembly
support does not silently extend that assistant contract.

## Actual resource observations

Observed M2/8GiB arm64, macOS26.5(25F71), pinned FreeCAD weekly2026.11.11,
actual27.1.0devR20261110/Python3.13.18/Qt6.11.3; Codex0.169.0 and external
Blender4.5.16LTS. [Fresh identity](../evidence/prompt42-runtime-identity.json).

- Installed console bootstrap phase1.137s, including process launch/host startup/
  fixture checks/exit. GUI-ready callback0.526s after macro start includes an
  intentional500ms delay; full cold LaunchServices-to-window latency is unmeasured.
- GUI startup RSS345653248B/footprint385303752B; sampled max RSS747290624B and
  lifetime peak755990528B over GUI02. Late footprint833586928B is a point sample.
  GUI edit/rebuild0.726s; native independent cohort sampled max RSS603734016B.
- Retained actual CPU still5.036s rendering, with separate startup/import overhead
  in its worker receipt. Installed math CLI gas/performance/optimization wall times
  0.062/0.055/1.150s, reaped direct-child maxima24788992/25640960/28295168B.

These distinguish point RSS, physical footprint, sampled maxima and lifetime
maxima. They are not a combined-process/OS cap, leak-free-session proof, or larger
aircraft capacity promise. Keep one heavy worker and normal-pressure admission.
The first GUI session stopped model work at actual warning2 and closed; later
native/worker cohorts observed normal1. No pressure criterion was relaxed.

## Fixes, history and reproduction

The42 code audit fixed missing installed terminal/MCP entrypoints, external runtime
selection, missing assistant guide/version metadata, obsolete SYNTHETIC-only test
classification and completed-render freshness. It found no empty production
function stubs/NotImplementedError calls; this scan alone proves no completeness.
[Audit](../evidence/prompt42-code-audit-final.json).

Final497tests PASS in all three runtimes (44.688/43.902/44.598s), zero failures/
errors/skips;278Python/41macro syntax and Ruff checks pass. Raw injected FAIL/BLOCKED
messages are expected unit scenarios, separate from real CFD failures above.

Preserved0.2.0 and0.2.1 artifacts/partial observations. GUI01's observer remained
CAPTURING after its termination request; GUI02 captured normal about-to-quit and
launcher0. Both vendor checks initially found only the known2780B unsealed ASCII
cache addition. After closed-host/manifest/hash/mode proof, its bytes were preserved
outside the bundle and only that addition removed; strict seal0 restored. Creator
is unknown and startup hooks do not guarantee pre-site/other-process suppression.
First successful render cache was normally pruned; two retained successful jobs
are archived. Cancellation's initial missing-source preflight launched nothing.

Reproduce with the pinned host/external runtimes and safe Computer Use startup
profile, preserving preferences exactly. Build/install into a fresh existing
versioned user-data directory as in the install guide. GUI plans/observers are in
`benchmarks/final-release`; run independent native plan/run via
`scripts/check_final_release.py` only with fresh work paths and prospectively
updated input paths/hashes. Its current constants refer to the retained actual
GUI work directories; they are acceptance tooling rather than a general installer.
Archived `path-map.json` maps original paths to portable artifacts. Use the final
core runner with fresh evidence paths; do not overwrite earlier failed attempts.

Computer Use still requires the documented safe profile on this pinned Qt build;
general default-layout accessibility stability is unestablished. Public project
license/contact, external redistribution terms, second-Mac testing and any later
app signing/notarization remain unresolved. This package is UNLICENSED for local
evaluation; no account enrollment, purchase, public release or design upload.

No numbered prompt follows42. Remaining engineering inputs/checks above are
explicit limits of this checkpoint, not silently completed branches.
