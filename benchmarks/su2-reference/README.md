# Preregistered SU2 v8.6.0 supplied-mesh reference

These inputs/criteria were frozen before any local SU2 CFD run. Proposal SHA256:
11ce11e817de3d5fe01e1700a1d4994b385393dd02a9d3aced48cbe01d7bc460.
See the timestamped preregistration receipt and exact observed source checksums.
The source-format erratum is also frozen before CFD (SHAd06c5ee8…c356a39):
SURFACE_CSV uses PointID/scientific15 and requires WRT_RESTART_COMPACT=NO to
retain primitive fields. Original proposal/physics/numerical criteria unchanged.
At preregistration, native heavy compilation was held at macOS memory warning.
This directory contains inputs/criteria rather than solver results. Subsequent
[actual reference-adapter evidence](../../examples/su2-reference/README.md)
preserves the successful official comparison and separate failed convergence.

The mesh is the exact official release8.6.0 QuickStart supplied mesh,485272bytes,
5233points/10216triangles/200wall edges. The configuration is the selected
release's **Roe serial regression** case. Do not substitute a generated NACA
profile, QuickStart's different JST/T273.15/dimensional config or NASA-TMR's
different validation geometry/conditions/models.

The official numerical regression compares displayed index20 after21iterations:
rms density-4.031446, rms energy-3.524530, CL0.273056, CD0.009703, each absolute
tolerance1e-5. The case has no separate ARM/AppleClang targets. Preserve these
criteria and report differences without widening a tolerance to fit a run.

A separate original1000iteration case assesses native RMS density<=-10 and
predeclared additional CL/CD/CMz stability, without changing solver physics.
Neither exit0 nor the short regression establishes convergence. No official CMz
target or matched experiment is supplied. CMz's native positive sign is
counterclockwise/nose-down in the supplied x-aft/y-up plane.

`wall-boundary.json` is an exact extracted boundary of the supplied mesh, not
an analytical profile. Geometry and raw volume-mesh identities remain separate.
`source-receipts.json` also preserves failed source lookups as failed observations.

Primary source: [SU2 release8.6.0](https://github.com/su2code/SU2/tree/7048fd35f56d4bf52e586429d6746a36a10255f8).
SU2 is LGPL2.1; retain upstream attribution in the unmodified configuration and
the source URLs/checksums. This is a local verification fixture, not publication.
