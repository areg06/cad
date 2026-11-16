# One-way analytic load transfer — PASS

The registered analytic-to-wing mapping, serialized loads and corrected native
support reactions pass for all three cases. Physical validation is **not
established**. This is prescribed analytic loading on an illustrative rectangular
solid wing, with one-way static coupling and no actual CFD association.

See [acceptance](evidence/prompt35-acceptance.json), [completion](completion.json)
and the [exact guide snapshot](guide/load-transfer.md.txt). The current project
guide is [docs/load-transfer.md](../../docs/load-transfer.md).

Final source/transferred-load figures, reviewed by the primary agent:

- [Pressure, 80 C3D8](figures/plots-02/pressure_right/load-transfer.png)
- [Asymmetric section, 80 C3D8](figures/plots-02/sectional_right/load-transfer.png)
- [Mirrored full wing, 160 C3D8](figures/plots-03/sectional_mirror_full/load-transfer.png)

[Final visual review](plots/reviews/prompt35-final-visual-review.json) binds these
images to exact plot records. All five render iterations and three exact producer
snapshots remain under `plots/attempts/`, with byte-identical `figures/plots-*`
paths for the guide. Original pressure-header and mirrored-tick layout failures
remain visible in [review01](plots/reviews/prompt35-plots-01-review.json) and
[review02](plots/reviews/prompt35-plots-02-review.json); their native numerical
results were unchanged. Plot producer01 matches registration78f63eb; producer02
is preserved separately; producer03 matches the final current plot source.

`native-01/` preserves every first-pass live attempt: capture, inputs, raw DAT,
accepted receipt/artifacts, complete work files/logs, contexts, recorded cleanup,
and17 frozen implementation files plus exact runner/shared harness per case.
There were three native CalculiX2.23 solves and zero native reruns/failures.
Historical `.py.txt` files retain exact executed bytes and are not current modules.

`reference/` and `execution-plan/` retain source facts, independent analytic
answers, declared criteria and prospective registration. Protocol SHA256 is
566b90d3a86e7ab90f9fc3ed2855ed079e3530cb1a184533ce0b8fdf4244df44;
plan SHA256 is47c2ec5066e36c25b4761e3f7ef61cc75359da987b39ce0800172743f5b48a01.
Registration78f63eb preceded native data. Source/case/revision/geometry, SI units,
FRD/solver rotation, pressure normal/reference and moment origin are explicit.

Mapping/serialization component and L2 limits are1e-10. Corrected native
reaction limits are1e-4 with separate1N/1N*m floors. CalculiX RF includes CLOAD
at constrained nodes: physical support=printed RF minus the load decoded from
the actual deck. Root loads are retained; raw RF and the subtraction are separate.
Native force/moment normalized L2 errors are respectively1.51e-6/3.14e-7,
5.35e-7/1.39e-7 and1.21e-7/9.27e-7. Each case meets its declared checks.

All native processes exited0, observed pressure flags were[1], and the original
runner recorded fresh owned PID/group absence. The largest worker child-lifetime
peak was10,207,232B and longest native run.0773s, within the registered512MiB/120s
policy. Sampled resource guards are not OS hard caps or aircraft-capacity claims.
The pressure pilot passed the75%-memory/<90s gate before expansion.

Final portable/read-only regression evidence records412 tests PASS in each of
developer, embedded and isolated-worker Python. SYNTHETIC process fixtures and
saved actual native-data regressions are distinguished from the three live solves.
Static checks cover247Python files/37macros. Final preservation records17native
source hashes unchanged, exact release/preferences and strict deep vendor seal0.

`provenance/` contains independent source/copied raw replay, byte/mode copy proofs,
producer/record bindings and exact packaging scripts. The original234-file
snapshot is preserved: README/inventory/initialreceipt are in `history/pre-final/`,
all other original files remain in place. Original receipt
`docs/evidence/prompt35-artifacts.json` is unchanged. The current archive receipt
is [prompt35-artifacts-current.json](../../docs/evidence/prompt35-artifacts-current.json).
`inventory.json` lists all other current files and excludes itself.

Only three released ownership locks and generated font caches were omitted;
no private configuration, credentials, unrelated data or third-party papers were
copied. Final packaging runs zero tests, solvers, apps, renderers or process
queries/signals. Earlier checks are retained evidence, not new packaging runs.

This archive establishes neither physical validation nor displacement/stress
accuracy, strength allowables, convergence/GCI, contact, composites, plasticity,
deformation feedback, flutter or flight validity. Fully integrated C3D8 can be
too stiff in bending. The profile is bounded static equilibrium verification.
