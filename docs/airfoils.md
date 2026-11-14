# Normalized airfoils and closed section wires

Prompt 07, 2026-11-14: PASS. Prompt 06 passed before this task began.

The pure domain supplies deterministic NACA four-digit sampling and one explicit
coordinate-text importer. Normalized coordinates contain no chord length or wing
placement. The FreeCAD adapter builds polygonal closed wires on the main thread;
it does not smooth, fit splines, create a document or modify project state.

## Equation and trailing edge

For normalized chord station x, thickness fraction t and half-thickness yt:

```text
yt = 5*t*(0.2969*sqrt(x) - 0.1260*x - 0.3516*x^2 + 0.2843*x^3 + a4*x^4)
```

The original convention is `a4=-0.1015`, leaving a finite trailing-edge gap.
The default `sharp` variant uses `a4=-0.1036`, obtained by making the coefficient
sum zero at x=1. These conventions are distinct. NACA 0012 has t=.12 and zero
camber. Optional cambered four-digit sections use the usual two parabolic mean
line segments and normal thickness offsets. The first digit is maximum camber
in percent, the second its location in tenths, and the last two thickness percent.
The equation/source convention was checked against
[NASA TM X-3284](https://ntrs.nasa.gov/api/citations/19760003945/downloads/19760003945.pdf)
(printed pp. 3-4, 6-7, 10). The zero-sum sharp closure is an explicitly selected
implementation variant, not the original finite-gap coefficient.

Supported generator input: exactly four ASCII digits, thickness 01..40%, zero
camber as `00`, or nonzero camber/location digits 1..9. All generated contours must
also pass validation; these ranges are software bounds, not an aerodynamic
design envelope. Sampling is `x_i=(1-cos(pi*i/(N-1)))/2`, N=11..201 per surface,
default 41. The default sharp 0012 contour has 80 distinct vertices/edges.
An original-finite-gap wire includes the explicit straight trailing-edge cap.

Sharp geometry is an aerodynamic idealization. Neither this sharp variant nor
the original finite-gap variant establishes a printable edge thickness. Material,
printer resolution and a deliberate manufacturing modification belong to later
print-preparation work. No coordinates are moved to meet a printable minimum.

## Supported text format

Only UTF-8 **AWB-AIRFOIL 1** is supported. Selig, Lednicer, CSV, implicit units and
count-prefixed variants are rejected explicitly. Example:

```text
AWB-AIRFOIL 1
NAME Example sharp diamond
COORDINATES NORMALIZED
TRAILING_EDGE sharp
1.0 0.0
0.3 0.06
0.0 0.0
0.3 -0.06
```

`TRAILING_EDGE` accepts `sharp` or `original_finite_gap`. Blank lines and full-line
`#` comments are allowed. Every coordinate line requires exactly two finite
whitespace-separated numbers x/c and z/c. The contour is implicitly closed by a
straight final-to-first segment. Coordinates may start at any contour vertex and
use either winding. There is no implicit scale, translation, rotation or smoothing.
`(0,0)` is the nominal chord leading-edge reference; a sharp TE is `(1,0)`. A
finite-gap pair must have midpoint `(1,0)`. Normal offsets of cambered sections
may extend slightly beyond 0..1; bounds are x/c in [-.05,1.05], z/c in [-.5,.5].

`import_airfoil(text, source_name)` retains the exact provided text, its SHA-256,
source name and all original coordinate pairs, including duplicates. File callers
should decode `read_bytes()` as UTF-8 to preserve newline bytes in the hash.
Only exact consecutive/closure duplicate points are removed. Clockwise winding
is reversed and the start rotated to the upper trailing edge; every operation is
reported in `normalization`. Nonadjacent duplicates/contact, self-intersection,
zero area, nonmonotone surface chains, and negative/vanishing interior thickness
are rejected. Thickness is checked at all piecewise-linear breakpoints and
interval midpoints. Validation uses a normalized distance tolerance of 1e-10.

Input is bounded to 200000 UTF-8 bytes and 4..1000 retained vertices. Close but
distinct points are never silently merged. Invalid numbers include NaN/infinity.
Errors name unsupported format/header, offending coordinate line or geometric
finding. The [diamond fixture](../tests/fixtures/diamond.awbfoil) is original,
illustrative test geometry with exact normalized area .06, not aerodynamic data.

## Host placement and measured evidence

For a chord c in mm, the section adapter maps `(u,v)` to CAD `(-c*u,0,c*v)`.
Positive airfoil u is aft, consistent with the project's CAD +X forward/+Z up
frame. Span/wing sweep/twist/dihedral remain separate placement operations.
Chord software range is 1..100000 mm; section edges below 1e-6 mm are rejected
before host construction. That is a chosen modeling minimum, not a measured
universal kernel tolerance. Polygon coordinates/vertices remain explicit.

- All 26 core tests pass on Python 3.13.0 and host Python 3.13.18, including
  host-free imports, symmetry, unit chord references, CCW winding, cosine spacing,
  deterministic regeneration, 2412 camber, original TE gap, malformed files,
  source preservation, reordered/reversed inputs and crossing contours.
- Independent exact 0012 checks: full thickness at x=.25 is .118815 for sharp
  closure; original finite TE gap is .00252. Continuous sharp-area integral is
  .081706. The 41-sample polygon area is .08162203083520499 (error
  8.3969164795e-5); 81 samples reduce error to 2.0998188561e-5, approximately
  fourfold. Sampled maximum thickness .11997686696 is checked against a sampling
  band [.1198,.1202], not forced equal to the continuous nominal .12.
- [Live FreeCAD evidence](evidence/prompt07-wire.json): sharp and finite-gap 0012
  plus imported diamond each produce one valid closed wire, byte-identical
  repeated BREP, a valid face and a valid single-solid ruled loft. Independent
  diamond face/loft answers are 2400 mm^2 and 560000 mm^3. Generated loft volumes
  use the sampled polygon area and independent similar-section frustum formula;
  no exact continuous-airfoil volume claim is made. Tolerances are 1e-9 mm bounds,
  1e-6 mm^2 face area and 1e-5 mm^3 loft volume.
- Host `Part.makePolygon`, `Part.Face`, `Part.makeLoft`, shape checks and BREP
  export were exercised on FreeCAD 27.1.0dev. Installed Part tests and runtime
  makeLoft signature confirm the APIs. No project document was created.
- The preview below plots the actual straight-edge contours using existing
  bundled matplotlib 3.11.2 with Agg. Visually inspected: labels/contours fit and
  the imported diamond remains unsmoothed. No new runtime dependency installed.

![Generated and imported airfoil contours](assets/airfoil-preview.png)

Reproduce host acceptance with `tests/freecad/airfoil.FCMacro`, AWB_SOURCE_ROOT and
AWB_EVIDENCE_FILE under isolated freecadcmd configuration. The JSON must report
PASS. Render the preview with the host Python, `PYTHONPATH=src`,
`MPLCONFIGDIR=tmp/matplotlib`, and
`scripts/preview_airfoils.py docs/assets/airfoil-preview.png`.

Limitations: polygonal sampling, one explicit text format, geometric checks only;
no lift/drag, manufacturing accuracy or flight suitability is established. The
wing command/placement/model is prompt 08. Next eligible prompt: 08.
