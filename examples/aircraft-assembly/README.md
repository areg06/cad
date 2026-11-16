# Aircraft assembly — current prompt34 PASS

See [completion evidence and matched GUI examples](completion/README.md),
[corrected native04 and original GUI02 failure](addendum-view-fix/README.md),
and [current acceptance](completion/acceptance.json). All384 tests pass in each
of three runtimes; native independent fixtures and actual visible GUI controls
pass. Models/mass distributions remain illustrative and physically unvalidated.
The sections below are retained historical checkpoint text; their pending states
are superseded by the completion record, not rewritten.

# Aircraft assembly native evidence archive

**Native attempt03 console/API gate: PASS.** The earlier bootstrap/API failures
remain FAIL and are preserved. This snapshot contains no manual GUI observation;
Terra's GUI evidence and GUI memory measurement are separate and pending here.
Nothing is represented as a flight-ready design or physical mass validation.

## Attempts and model files

- [native-01](attempts/native-01/run.json): guard FAIL before geometry/add-on
  imports because `sys.dont_write_bytecode` was false. Native exit0 does not
  establish macro success. A false flag alone did not prove environment delivery
  failed; the distinction is preserved in the registered correction.
- [native-02](attempts/native-02/run.json): observed scoped bootstrap PASS;
  create FAIL on unsupported `Compound.CenterOfMass`. No full fixture gate.
- [native-03](attempts/native-03/run.json): bootstrap, create/save, then a fresh
  process reopen/edit/SaveAs/reopen all PASS under registered plan03.

The actual baseline pair is
[illustrative-aircraft.FCStd](attempts/native-03/illustrative-aircraft.FCStd) and
[its assembly record](attempts/native-03/illustrative-aircraft.awb-assembly.json).
The edited pair is [edited-aircraft.FCStd](attempts/native-03/edited-aircraft.FCStd)
and [its assembly record](attempts/native-03/edited-aircraft.awb-assembly.json).
`baseline-model.json` and recorded creation/reopen results bind their exact hashes
and model identities. The baseline has seven editable definitions and ten physical
instances, shared engines and an independent payload clone. Its sensor mass is
missing and full mass/CG/inertia are unavailable. After explicitly assigning an
illustrative sensor mass, shared-engine and independent-engine edits demonstrate
mass/CG changes. The edited model retains ten instance UUIDs and adds a distinct
eighth definition. All old model/source bytes remain unchanged.

## Native independent fixtures

The common-density two-box fixture uses 200×100×100 mm and 300×100×100 mm boxes,
density1000 kg/m³, with masses2 and3 kg. Native kernel aggregate volume/CG gives
M≈5 kg and CG_FRD=(0.4,1.2,0) m, or CAD=(400,−1200,0) mm. Its FRD central
inertia is `[[4.8+1/120,2.4,0],[2.4,1.2+1/30,0],[0,0,6+1/30]] kg·m²`,
consistent with independent closed-form primitive and parallel-axis results.
The separately recorded rotated corner-box CG/tensor check passes too.

The [mandatory API erratum](registration/assembly/native-api-erratum.json)
preserves the actual failed Compound API assumption. Compound exposes aggregate
Volume and CenterOfGravity; physical CG from this route is valid for the selected
equal density. There is no aggregate Compound tensor getter. Actual world Solid
central tensors are measured separately and assembled by an independent macro
parallel-axis sum, then compared to the unchanged analytic/domain answers.

Native unit-mass prototype geometry audits are distinct from physical component
masses. Uniform-density or explicit uniform-solid mass distributions are stated
assumptions; unit-mass kernel audits never fill missing mass. No measured aircraft
inertia, printed-material allowable or airworthiness follows.

| Explicit 100 mm cube pair | Minimum distance (mm) | Common volume (mm³) |
|---|---:|---:|
| Separated | 10 | 0 |
| Touching / within tolerance | 0 | 0 |
| Overlapping | 0 | ≈100000 |

These are bounded, explicit supported-solid pair checks, not an automatic large
assembly scan. The native kernel may use internal threads.

## Memory, lazy cache and preservation

Observed console/API demo RSS was115,408,896 B before creation and116,146,176 B
after creation/save. Before explicit tessellation, the add-on cache was empty.
One requested wing prototype produced684 B,12 facets and8 points; the shared
instance reused it, with one total build. RSS after that first mesh was119,914,496 B.
Viewport display tessellation is separate from this add-on lazy cache. These
measurements do not establish large-assembly or GUI memory capacity.

Actual scoped startup `.pth` bytes are retained with their observed hash and
site paths. Native03 records delivered environment value1, initial/effective
no-bytecode flagsTrue and the scoped marker before geometry. No new startup
probe was run during packaging. Global user-site and vendor files were not
modified by this per-launch hook.

All three native03 recorded PIDs/groups (77515,77518,77521) were freshly queried
absent after their phases. This archive validates those **recorded** queries;
it does not signal or kill persisted PIDs, run a new query, or claim current GUI
closure. Every native attempt records source-fence equality, unchanged preference
hash/mode and strict deep vendor signature exit0 before/after. Current GUI
preservation/closure remains a separate root/Terra responsibility.

## Privacy and integrity

Private global-preference backup contents and all generated `*.user.cfg` /
`*.system.cfg` files are deliberately excluded, without reading their contents.
Generated profiles are reproducible from the frozen helper. Only the exact
90-byte launch `.pth` files are retained from scoped userbase directories;
unrelated userbase/cache content is excluded. Logs/results may retain historical
profile paths and preference digests, never the private configuration contents.
No in-progress GUI folder is copied.

[Registration](registration/) retains the selected source/fixture/frame/API
records and all three native plans. Every attempt includes original logs,
monitors/results/run record and exact historical execution-source `.txt` copies.
The archive does not launch native apps, CAD, tests, plots or tessellation.
[verification.json](verification.json) records bounded JSON/hash replay;
[copy-proof.json](copy-proof.json) binds every retained source before/after,
copy bytes/modes and privacy exclusions. [inventory.json](inventory.json) hashes
all files except itself. A final root guide and GUI evidence can be added later,
preserving this pre-GUI manifest as history.


## Later blocked checkpoint

The preceding native archive was retained before GUI startup. Its exact README,
inventory and artifact receipt are preserved under `history/pre-gui/`.
The current task34 status is **BLOCKED**: native independent fixtures and all382
portable tests in three environments PASS, while the Mac remains locked. The
GUI startup hook itself was observed effective after pressure returned to1;
visual assembly controls and actual demo GUI memory remain UNRUN. The owned
host is retained ready, with post-quit preferences/vendor checks PENDING.

[checkpoint/acceptance.json](checkpoint/acceptance.json) records the distinction
and remaining steps; [GUI lock evidence](checkpoint/gui-01/lock-followup.json)
does not establish manual acceptance. The copied guide is a source snapshot;
its relative links refer to the original `docs/assemblies.md` location. No new
CAD job, test, process query, signal, upload or physical action ran during this
checkpoint packaging. Private configuration contents remain excluded.
