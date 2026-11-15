# Recorded native geometry/output fixtures

asymmetric-geometry.csv is actual OpenVSP3.56.0 DegenGeom output for a1.1m,
0.2/0.12m sharp0012 wing with10deg sweep/5deg dihedral/-3deg twist. The native
geometry JSON contains separately measured FreeCAD BREP station coordinates for
the same parameters. Opaque internal IDs differ between independently created
models; geometric measurements are compared in meters/aft-right-up axes.

api-results.json is actual one-CPU VSPAERO7.2.2 output for the saved flat project
wing at0/4deg, Mach0.1 under explicitly chosen demonstration properties. It tests
parsing/status, not an experiment. In particular a single zero-lift history sample
cannot provide a last-two-iteration comparison. Tests that alter data are labelled
malformed/partial/mirror/scale fixtures; actual live evidence is separate.
