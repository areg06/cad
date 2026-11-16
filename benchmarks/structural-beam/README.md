# Registered CalculiX cantilever verification

The primary agent selected the exact proposal SHA256
`7e24294230199cc100b540e38fbc1261f8df4491b1cd2bb9cb88f0d5f06984a4`
before any native beam output. `proposal.json` preserves the reviewed bytes,
including its historical draft-status wording. `selection-record.json` records
the selection; the retained wording does not leave the scientific protocol
unselected. Actual case provenance must record the registration commit.

This is a new mathematical verification case using documented CalculiX 2.23
C3D20R elements, rather than an official supplied regression case. Native beam
solutions, native negative cases and numerical acceptance are **UNRUN** in this
registration bundle. Physical validation is **NOT_VALIDATED**.

All solver inputs use SI units. The solid spans X=0 to 1 m and
Y,Z=-0.01 to +0.01 m. X is length, Y width, Z up; the clamp centroid is the
origin. The homogeneous verification material has E=200 GPa, Poisson ratio 0.3
and density 7850 kg/m3. These are explicit mathematical inputs, not measured
alloy properties or printed-part strength allowables. Density is captured for
provenance; this static case has no gravity, centrifugal load or inertia.

All translations are fixed on X=0. A uniform downward traction on X=1 has
total force (0,0,-1) N. Its consistent quadratic face loads use corner
weights -1/12 and midside weights +1/3, multiplied by each face resultant and
assembled at shared nodes. Their opposite signs are expected. Equal forces at
every tip node would represent a different load. The primary displacement is
the tip-face area average, using the same consistent area weights.

| Level | Divisions X,Y,Z | C3D20R elements | Nodes | Clamp/tip nodes each |
| --- | --- | ---: | ---: | ---: |
| Coarse | 10,1,1 | 10 | 128 | 8 |
| Medium | 20,2,2 | 80 | 621 | 21 |
| Fine | 40,4,4 | 640 | 3665 | 65 |

Euler-Bernoulli theory gives Iy=1.3333333333333335e-8 m4 and
tip U3=-0.000125 m. The expected clamp reaction is (0,0,+1) N and its moment
about the origin is (0,-1,0) N m. The beam is slender, L/h=50; the comparison
assumes small deformation, linear elasticity and plane cross sections normal
to the axis. Shear deformation and local three-dimensional end effects are
omitted by the analytical idealization.

Registered project limits, chosen before solver data, are:

- Fine tip displacement relative error <=1%; medium-to-fine relative change
  <=0.5%. Coarse and medium analytical errors remain recorded diagnostics.
- Every level: force and moment residuals, both each component and Euclidean
  norm, <=1e-4 after normalization by 1 N and 1 N m respectively. Compute
  moment from each original node position crossed with its native RF vector.
- Fine native Sxx region relative RMS error <=5%, for X in [0.4,0.6] m and
  abs(Z)>=0.005 m. Compare at the actual original integration-point positions.
- Each secondary fine probe at (0.5,0,+/-0.005) m has relative Sxx error <=5%;
  its analytical value is +/-187500 Pa. These are trilinear interpolations of
  eight bracketing native Gauss samples, without extrapolation. They are not
  exact native sample locations or extrapolated nodal stresses.
- Clamped translations have abs(U)<=1e-12 m. Native COORD must agree with the
  documented source mapping within rtol 5.1e-7 and atol 1e-14 m, reflecting the
  native seven-significant-digit table precision.

The original-coordinate Gauss grid brackets both fixed probes on every level;
`geometry-only-audit.json` records that arithmetic. C3D20R corner ordering and
native Gauss-point ordering differ. `proofs/format-and-shape-facts.json` and the
short licensed source excerpts establish both orders and the actual DAT table
formats for U, RF, S and COORD. RF includes applied loads as well as reactions;
here the clamped nodes have no CLOAD and the model has no DLOAD, so their RF
values are support reactions.

The prospective negative cases cover an incomplete clamp, missing material and
solver/output failure. Portable synthetic checks must be labelled separately
from native tests. No exit code alone establishes numerical acceptance. Keep
failed attempts and local clamp/load-edge stress peaks visible; no asymptotic
order, converged peak stress, strength allowable or physical qualification is
established by this three-level study.

The registered native stop limits are 120 s and sampled 512 MiB, with a suggested
140 s parent deadline and 16 MiB work/output bound. These are prospective limits,
not measured structural-solve capacity or an OS hard-memory cap. Start with the
coarse pilot, review measured headroom, and run subsequent cases serially at one
thread under normal system pressure.

`source-receipts.json` links and hashes the official manual/source and the
analytical references, recording their terms and retention scope. Full MIT
PDFs, manual HTML and source archives remain in ignored research storage.
Only factual notes, hashes, short GPL version 2 source excerpts and the source
license are copied here. `inventory.json` hashes all benchmark files except
itself; the existing playbook extraction is preserved.

## Effective contract2 correction

The original protocol and prior scalar results are preserved. The original
10x1x1 C3D20R coarse mesh admits a demonstrated sampling-null mode, so its
nodal displacement field is unsafe despite passed average/IP checks.
`mesh-family-erratum.json` supersedes the mesh family only:80/270/640 elements
(20x2x2,30x3x3,40x4x4), with unchanged physics, formulation and tolerances.
Both diagnostic fixtures use the corrected coarse80 base. The correction was
registered before new-family execution and explicitly discloses prior80/640 data.
Legacy v1 results cannot satisfy contract2 acceptance.
