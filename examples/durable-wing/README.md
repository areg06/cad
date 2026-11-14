# Durable wing round-trip fixture

Open wing.FCStd through **AeroWorkbench > Open project…**, keeping wing.awb.json
beside it. See [persistence contracts](../../docs/persistence.md) and
[the exact round-trip record](round-trip.json).

The saved wing has NACA 0012, full span 1200 mm, root/tip chords 240/140 mm and
zero sweep/dihedral/twist. The semantic left-tip quarter-chord datum is
(-35, 600, 0) mm in CAD FLU. The fixture's stable wing ID is
f10e8823-773e-4df9-8bef-909aa923b150; reference ID is
b4b03c31-2abc-4e56-8f9e-57888f3d0281. Project/revision identities and actual
measured dimensions/volume are recorded in the manifest and round-trip JSON.

An optional analysis reference deliberately points to results/missing.json with
method persistence-fixture-pointer-only-no-solver. Opening reports that missing
optional file and still permits editing. It is metadata only; no analysis or
solver result exists. This fixture establishes no flight/manufacturing claim.

The native process acceptance script generates the geometry and manifest from
typed commands, verifies backups/failure handling, then tests fresh-process
reopen and a moved folder. To regenerate in a new directory, follow
scripts/check_persistence.py in the persistence documentation and copy only
wing.FCStd, wing.awb.json and round-trip.json from the accepted moved directory.
New generations have fresh project/revision UUIDs, timestamps and native hashes;
wing/reference UUIDs and geometry recipe remain fixed. Do not replace these
committed files during ordinary acceptance runs; use copies under tmp.
