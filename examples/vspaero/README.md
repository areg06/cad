# Actual single-wing VSPAERO cases

These saved jobs contain real OpenVSP3.56.0/VSPAERO7.2.2 output and actual native
CAD measurements. See [mapping, method, assumptions and limits](../../docs/openvsp-vspaero.md).

- `reference`: adapted documented sharp rectangular-wing API case; half area25,
  root/tip3 gives full area50/span50/3. SI and explicit demonstration fluid properties.
- `project`: saved v0.1 wing source, span1.1m, nominal Sref0.176m², MAC0.163333m,
  sharp0012; Mach0.1,34m/s under chosen properties. Actual0/4deg outputs.
- `asymmetric`: actual CAD/solver agreement with10deg sweep,5deg dihedral and
  -3deg twist; a4deg solve retains real coefficients and spanwise distributions.

Inputs retain source geometry/project, airfoil points and measured native BREP
station references. Work/artifacts preserve actual VSP model, generated mesh,
degen CSV, setup, history/polar/load/database, native logs and parsed output.
Read artifacts/vspaero-results.json for definitions and status; result.json and
record.json anchor immutable hashes. Inspect retained api-results.json for all
available parsed fields and unavailable auxiliary metric indices.

At zero lift only one wake sample is returned, so the last-two-CL check is unrun;
finite-output checks still pass. At4deg the recorded stability check runs. These
limited checks do not establish full mesh/wake convergence or physical accuracy.

CDi/CDiw are alternate reported induced-drag calculations; CDo is the solver's
empirical viscous correction. No XFOIL/aircraft parasite components are added.
All physical status remains not_validated. Native child exit code is unavailable
through this API and is not invented. Source paths in immutable specs describe
the observed machine; another setup requires a newly captured verified case.

[Actual plot](../../docs/assets/prompt25-wing-study.png) and SVG counterpart are
snapshots with revision/hash, references and assumptions. They are not live
applicability indicators or aircraft/stall/flight validation.
