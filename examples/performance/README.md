# Preliminary performance and local stability — PASS

The documented bounded analytic subset is reproducible and convention-checked.
These are **analytic calculations, not native solver runs**. Physical validation
is not established, and declared input freshness is not observed live CAD status.

- [Analytic aircraft inputs](analytic-aircraft/inputs.json) and
  [saved results](analytic-aircraft/results.json): wing loading and bounded
  linear-lift/parabolic-drag/shaft-power feasibility. Missing stability and CLmax
  remain missing. Force/power feasibility is not pitch trim.
- [MIT B747 local inputs](mit-b747-local/inputs.json) and
  [saved results](mit-b747-local/results.json): documented fixed-control
  longitudinal derivative/reference translation in equilibrium stability axes.
  Absolute MAC-LE CG and fuselage incidence are unknown; no body-axis transform,
  re-trim, speed continuation or dynamic/control response is inferred.

Each original case retains its exact inputs, outputs, completion record and four
historical calculation-source `.py.txt` copies. [Reference records](reference/README.md)
retain the selected small source metadata, independent derivations, geometry
snapshots, capability audit and declared inputs. Full third-party publications
are not redistributed here. Existing XFOIL/VSPAERO/SU2 adapters provide no
dedicated verified stability derivatives for these calculations.

See [acceptance](evidence/prompt36-acceptance.json), the
[exact guide snapshot](guide/performance-stability.md.txt),
[public saved-case checks](evidence/prompt36-public-calculations.json) and
[declared-input invalidation checks](evidence/prompt36-public-freshness.json).
The current [project guide](../../docs/performance-stability.md) describes bounds,
missing data, explicit justified aircraft CLmax and refusal of extrapolation.
Changing weight, atmosphere, propulsion, coefficients, CG or geometry digest
invalidates the relevant study fingerprints. Unknown current inputs stay unknown.

Evidence records17 focused checks and429 tests PASS in each developer, embedded
and isolated-worker environment. Those existing automated/SYNTHETIC and read-only
checks are separate from this packaging operation. Final static251Python/37macro,
release/preferences and strict deep vendor seal0 records are retained.
No prompt36 native solver or GUI launch occurred; no figure is required.

[Copy proofs](provenance/final-copy-proof.json) preserve all14 original case
files and all28 staging files byte/mode exact, with source/evidence hashes before
and after copying. `inventory.json` lists every other current archive file and
excludes itself. The external [archive receipt](../../docs/evidence/prompt36-artifacts.json)
records final counts and inventory SHA256. Packaging adds zero tests, calculations,
replays, native/app/render actions or process queries/signals; no configs/caches,
credentials, unrelated personal content or full third-party papers were copied.

No aircraft CLmax is inferred from isolated/unconverged airfoil data. These
results do not establish complete-aircraft pitch trim, dynamic or lateral/control
stability, flutter clearance, a flight envelope, flight approval or physical safety.
