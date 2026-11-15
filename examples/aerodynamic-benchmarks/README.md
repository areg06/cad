# Actual aerodynamic benchmark jobs

These three directories contain new real27solver runs of the preregistered
suite: `symmetric-0012`, `lifting-4412`, `finite-wing`. Original captured inputs,
raw solver outputs, mesh/condition data, specifications and accepted receipts
are retained. They are not synthetic fixtures or experimental measurements.

All47reported coefficients match the prior24/25 numerical goldens at stored
precision. Independent native polar readers and21unit/sign/geometry identities
pass. Finite-wing zero-lift numerical stability coverage remains not_run; physical
validation is not established. Independent-code/experiment categories are PENDING.

The original suite SHA is
144df1aa4ef12a539c1e2c355d84f68a37ff9ef4ac375942139ce959ccde09ec, preregistered
in commit3f5a1fd before27execution. No physics, golden or tolerance was tuned.
`contents.json` hashes all saved bytes except this README and the manifest itself.

See [criteria, actual differences and upgrade checklist](../../docs/aerodynamic-benchmarks.md)
and docs/evidence/prompt27-benchmarks.json. Load individual/parent directories in
the26results browser; a saved snapshot does not assert current CAD geometry.
