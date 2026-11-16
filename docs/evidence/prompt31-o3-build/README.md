# Isolated upstream-release optimization build

This archive records a verified native arm64 SU2 8.6.0 build with optimization 3.
It is a runtime/build PASS, not a numerical-regression or physical-validation
PASS. The build script ran no CFD. Original O2 runtime/results remain preserved
and the default runtime was not switched. An O2/O3 build difference alone is not
an established explanation for the existing O2 M6 regression failure.

Only optimization 2→3 and the isolated install prefix differ among all 105 Meson
options. All 307 normalized compiler commands match apart from -O2→-O3 and
expected paths to the same source/new build directory. Compiler/linker
introspection, SDK/minimum OS 15.2, full precision, optional features and the
include-search workaround remain unchanged. Source patches were not applied.

The native 301-step target compiled in 267.870 s with j1. Peak sampled complete
observed descendant-tree RSS was 969,080,832 B, below the original 1536 MiB stop.
All observed memory-pressure flags were normal 1; minimum compile free disk was
3,715,289,088 B. Configure/compile used the registered shared 900 s deadline.
These are sampled measurements, not OS hard caps or guaranteed unseen peaks.

Source verification checked all 2626 release files against the pinned archive
before/after; full source/dependency inventories also match in bytes, modes and
modification times. Original runtime/prefix preservation was checked likewise.
Actual arm64 architecture, matching SDK/linker/dylib metadata, strict signature
and successful native --help were verified before publishing the new receipt.
The short help probe's early sampled RSS is not a lifetime peak or CFD capacity
measurement. No numerical success is inferred from help or compiler exit 0.

`fresh-cleanup.json` records the completed runner and fresh absence of every
captured PID/group; each monitored stage also checked its in-memory tracked
descendants after leader exit. Historical PIDs/start tokens are inert provenance,
not current ownership or kill instructions. The precompile monitor proof used
only tiny Python children, including a child in another process group.

`plan.json` and `tooling/*.py.txt` are exact executed historical originals.
`verified-build-receipt.json` is the new receipt; `baseline-o2-*` are read-only
baseline metadata. Full source inventories, raw compile commands, logs, live
watch summaries and option/flag comparisons remain available. The inventory
hashes every archive file except itself. Compiled binaries remain in ignored
`.deps`; this archive contains their hashes and receipts, not binary copies.

The separately registered unchanged 2D 21-row and M6 v2 short 11-row benchmarks
require root runtime/capacity review before execution. Longer runs require a
further review. Targets, tolerances and physics must remain unchanged.
