# Actual local worker-bundle fixture

`request-bundle` is an export-only frozen request. `result-bundle` is its actual
XFOIL6.996 output from the documented isolated runner on the same Mac.
`bundle-airfoil` is the verified request-bound imported study with execution-site
metadata. Both transfers were deliberately interrupted and resumed locally;
all21coefficients match independently read native polar output and the original
0012study. These are actual solver values, not synthetic physics.

No remote host, network upload/download or paid execution was used. Real remote
operation is UNVERIFIED, physical validation not established. Direct viewing of
the raw result-bundle is refused; the imported bundle-airfoil is viewable and
retains its explicitly local-fixture origin. Hashes identify bytes, not an
authenticated remote service.

`contents.json` preserves all saved file sizes/SHA256 except this README and itself.
See [contract, CLI and authentication plan](../../docs/remote-worker-bundles.md).
