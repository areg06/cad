# Actual two-wing comparison studies

`baseline` and `twisted` are actual new OpenVSP3.56.0/VSPAERO7.2.2 jobs from26,
not illustrative values. Both sweep0/2/4deg. Baseline is the saved release wing;
twisted is25's independently measured sweep10deg/dihedral5deg/tip-twist-3deg
mapping fixture. Each includes original input, raw output, immutable result and
job metadata. `contents.json` identifies all saved bytes except this README and
the manifest itself.

The explicit demonstration atmosphere/speed, reference definitions, full solver
and geometry identities, limited numerical checks and unvalidated physical state
are retained. At4deg CLtot is0.332570323268 versus0.222244250350. These figures
are not aircraft performance or validated limits. The fixture's3-point sweep
history differs from25's single4deg run; preserve the actual outputs separately.

Load this parent directory in the aerodynamic results browser. Use folder names
`baseline` and `twisted`. A closed source is an unverified saved snapshot; matching
old records alone never establishes current geometry/settings.

See [results workflow and reproduction](../../docs/results-comparison.md).
