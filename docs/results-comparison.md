# Aerodynamic results and comparison

Prompt26 adds a modeless FreeCAD results browser and local comparison bundles.
It reads actual accepted XFOIL and OpenVSP/VSPAERO studies from24/25 and fresh
studies from26. It does not launch a solver or establish physical accuracy.

## Use

Open **AeroWorkbench > Aerodynamic results and comparison**. Enter a study
directory, or a parent whose immediate children are studies, and press
**Load / refresh studies**. Select A and optionally B. The selectors accept an
exact folder name as text; press **Read selected studies** after typing. Previous
and Next buttons also select studies without opening a popup. `No study` clears B.
Typing a different name clears the old view and disables export until Read or
Return resolves the name. The resolved selector index is synchronized for navigation.

The source and numerical states stay above all tabs. Conditions and status shows
the method, solver identity, full geometry revision/hash, speed, explicit fluid
properties or their absence, Re/Mach, reference quantities, geometry parameters,
mesh/transition assumptions, numerical qualification and physical status. Plots
shows sampled coefficients and native section loading or pressure. Values and
failures retains exact parsed coefficients and null failed rows.

The browser stays modeless so a wing edit and Undo can be inspected. Close hides
the browser, stops its timer and retains the selection; reopening restarts it.
Quit stops the timer. All CAD reads and changes use the host GUI thread. Browsing
and exporting do not change CAD geometry, the source pair or accepted studies.

## State meanings

- `CURRENT GEOMETRY`: a live, valid managed source has the exact project UUID,
  revision UUID and canonical geometry SHA256 of the study. This says nothing
  about numerical or physical validity.
- `STALE`: the live source geometry/revision differs, or a live store's last
  declared settings digest differs. Exact Undo can restore current geometry.
  The whole project geometry is checked conservatively, including changes beyond
  the selected wing. The browser polls at600ms; it does not rewrite job records.
- `UNVERIFIED`: the source is not open/verified, conflicting documents share its
  identity, or the required native/context read is unavailable. Opening an old
  saved result alone never establishes current geometry.
- `SAVED SETTINGS SNAPSHOT`: an exported study has no live settings context. A
  matching live store context is labelled separately; last declared is not a
  filesystem watcher or a physical measurement.
- Execution, numerical checks, physical validation and engineering validity are
  independent. Completed XFOIL can contain nonconverged points. Completed VSPAERO
  can have `not_run` limited checks. No physical pass, uncertainty band, stall or
  flight limit is inferred.

An incomplete/altered receipt, artifact, input or required data array produces
`INCOMPLETE / UNVERIFIED` with no numerical view. Failed, cancelled, timed-out,
interrupted, queued and running jobs have no accepted coefficients. Their actual
state/reason remains available. Unknown adapters/formats/conventions refuse with
an explicit-importer requirement; they are never guessed into a known method.

## Coefficients and conversions

Compare2D with2D or3D with3D. A2D airfoil polar cannot be overlaid as a wing polar.
Known adapters retain their captured axes and reference definitions. Native
coefficients are the default, with each study's references visible.

The optional checkbox explicitly rescales two valid wing studies to A's Sref and
MAC. It requires identical solver axes and physical moment origins:

`C_force_display = C_force_raw * S_source / S_A`

`C_pitch_display = C_pitch_raw * S_source * MAC_source / (S_A * MAC_A)`

The conversion receipt, factors, target references, raw and displayed values all
survive JSON/CSV/PDF export. Each study retains its own explicit dynamic pressure;
scaling does not assert equivalent operating conditions. Native spanwise arrays
remain in their native convention and are labelled accordingly. Moment-origin
translation, arbitrary axis conversion and other external formats are outside
this importer and require an explicit conversion implementation before import.

Drag reports stay separate:

| Method | Available | Unavailable / qualification |
| --- | --- | --- |
| XFOIL | isolated2D `cd`, pressure part `cd_pressure` | Pressure is a part of cd, not an addition. Wing induced and aircraft parasite drag unavailable. |
| VSPAERO | near-field `CDi`, alternate wake-plane `CDiw`, empirical `CDo`, solver `CDtot` | CDi and CDiw are alternate reports, not summed. CDo is the source-documented turbulent/lift correction, not XFOIL profile drag. Isolated profile and unknown aircraft parasite drag unavailable. |

Nonconverged XFOIL points retain null values, a failure reason, plot gaps and
explicit markers. Numerically failed wing points retain their reported values in
the table, appear as failed markers and break the connecting line. `not_run`
points retain their measured values and explicit check state. Lines join sampled
points without fitted smoothing or invented intermediates.

## Bounds and export

Discovery scans at most128 entries/64 immediate cases, never recurses. Header
JSON is at most128KiB/case. Full loading is limited to two selections,2MB/JSON,
the established job inventory bounds and16MiB of captured raw files/study.
Symlinked cases/files/inventory directories refuse. All accepted input/artifact
sizes and SHA256 hashes and the accepted result receipt are checked. Known sweep
counts, mandatory finite coefficients and aligned distributions are validated.
At most64 open native documents are considered; a larger set stays unverified.

Only plotted distributions are downsampled, at most240 points/series. A bucket
extrema envelope retains end points and conservative null gaps; a bucket with a
gap suppresses its finite interior rather than inventing continuity. JSON, CSV,
accepted artifacts and source files retain their full precision and samples.

Enter a new output directory and press **Export PDF + raw report**. Export stages
the bundle, bounds/rechecks copied bytes and validates the copied study against
the displayed snapshot before an atomic local rename. Existing destinations are
preserved. A changed raw source aborts and removes the unpublished staging folder.

The bundle contains:

- `comparison.pdf`: human-readable conditions/status, plots, values/conversions,
  captured specifications and input/output hash provenance.
- `comparison.json`: full view rows, conversion receipts, source/context states
  at export, captured specs and accepted results. No invented uncertainty.
- `values.csv`: all raw and displayed coefficient rows; explicit `unavailable`
  for failed point values.
- `comparison.png`: scientific plot snapshot.
- `raw/A`, `raw/B`: exact verified original input/artifact/receipt/spec/record
  bytes for accepted studies. Incomplete jobs have diagnostics/spec metadata,
  never exported as accepted numerical data.
- `contents.json`: byte counts and SHA256 of every bundle file except itself.

## Actual acceptance and reproduction

Fresh native VSPAERO runs use the previously measured, hash-bound native geometry
of the saved baseline and the sweep10deg/dihedral5deg/tip-twist-3deg fixture.
Both sweep0/2/4deg with the same explicit demonstration atmosphere,34m/s,
Mach0.1, nominal S0.176m2 and MAC0.163333333333m. These are chosen conditions,
not user measurements. All42 coefficient values agree exactly with an independent
reader of native `model.polar`, without using the API/adapter result parser.
The new3-point path for the twisted case gives slightly different final values
than25's single4deg run; actual mesh/wake history is retained, not normalized away.

At4deg baseline CLtot0.332570323268 and twisted CLtot0.222244250350. Baseline0deg
has one history sample and limited stability check `not_run`; other points pass
their limited checks. This is not full mesh/wake convergence or experimental
validation. Actual under-iterated XFOIL native polar independently confirms three
failed angles0/1/2 and four converged rows3/4/5/6.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src \
  ~/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/python \
  scripts/check_results.py --worker-python "$PWD/.venv-vsp/bin/python" \
  --work-dir tmp/results-repeat --examples tmp/results-repeat-examples \
  --report tmp/results-repeat-report --evidence tmp/results-repeat.json
```

The local pinned distribution paths in the old captured cases must still exist;
otherwise recapture against verified local dependencies. Do not edit immutable
receipts to make another machine appear identical. Core checks need no GUI,
solver or Matplotlib installation. Plot/report functions lazily use the installed
FreeCAD Matplotlib3.11.2 with Agg/PdfPages, not a second Qt event loop.

Primary API sources: [Qt6.11 modeless dialogs](https://doc.qt.io/Qt-6/dialogs.html),
[Qt6.11.3 QComboBox](https://doc.qt.io/qt-6.11/qcombobox.html),
[Qt6.11.3 QTimer](https://doc.qt.io/qt-6.11/qtimer.html), and
[Matplotlib3.11.2 PdfPages](https://matplotlib.org/stable/api/backend_pdf_api.html).
Actual host: FreeCAD27.1.0dev, Python3.13.18, Qt/PySide6.11.3 on arm64.

See prompt26 evidence records for actual solver, native API, Terra manual UI,
portable checks, report rendering and host preservation. Fault injections and
synthetic process tests remain explicitly separate from real solver/native checks.
