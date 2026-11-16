# Static engine display — PENDING acceptance

This initial archive retains **failure and resource-stop history**. It is not an
accepted display example, GUI verification or physical/operational validation.
The engine family remains UNRESOLVED; dimensions describe a static illustrative
prototype with no RPM, thermal/pressure ratings, fatigue or material allowables.

- [native01](attempts/native-01/run.json): bootstrap PASS, native create FAIL.
  The production dispatcher retains its sanitized host error. No display was
  accepted and no reopen phase ran.
- [native02](attempts/native-02/run.json): diagnostic bootstrap PASS/create FAIL.
  Its exact handler trace identifies an API error: Revolution.Angle is float,
  while the old validator accessed `.Value`. The raw trace and executed source
  are preserved. The corrected implementation is a later, separate registration.
- [native03](attempts/native-03/run.json): raw harness FAIL, classified separately
  as [BLOCKED by resources](evidence/prompt37-native03-resource-stop.json).
  Driver preflight observed pressure1, but bootstrap admission observed2 and
  launched no host: no PID, samples or signals. The angle fix was not exercised.

Both earlier attempts retain fresh owned PID/group absence, exact original
preferences and vendor signature0 observations. Four native host phases ran
across native01/02; native03 ran none. These are recorded historical facts;
packaging does not requery or signal any process. No create/reopen acceptance
is inferred from process exit0, cached geometry or a bootstrap pass.

`attempts/` retains exact raw run/result/monitor JSON, native phase logs, every
frozen executed source (45/45/46 files) and only the known90B scoped `.pth` hooks.
Historical `.py.txt` copies are the original executed bytes. `plans/` preserves
the three corresponding prospective registrations; `reference/` contains small
selection/source/API/angle observations. Source46 and plan03 SHA256
73e60deb5a6985487b0e32bc9834038553d0eff2b9dd7ec88032c438c8549b6f
remain unchanged during this I/O-only operation.

All `.cfg` files, private preference contents, generated runtime logs/caches,
owner locks and unrelated userbase content are excluded. Their permitted
size/hash/mode metadata is retained in the [copy proof](provenance/initial-copy-proof.json).
No private configuration contents or full third-party documents are published.
`inventory.json` lists every other archive file and excludes itself. Initial
receipt: [prompt37-artifacts-initial.json](../../docs/evidence/prompt37-artifacts-initial.json).

This packaging adds zero tests, replays, calculations, native/app launches or
process queries/signals. Final accepted native/GUI examples, guide and acceptance
evidence may be added later without rewriting these historical raw attempts.
