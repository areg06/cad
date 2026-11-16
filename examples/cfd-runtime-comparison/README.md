# O2/O3 short runtime comparison

The registered O3-default build did **not** resolve the ONERA M6 regression
discrepancy. Both builds pass the unchanged 2D regression and fail the unchanged
M6 regression with the same four captured printed values. This archive preserves
four actual short jobs across both runtime cohorts; packaging ran no engines.

| Profile | Original targets | O2 and O3 printed observations | Regression |
| --- | --- | --- | --- |
| 2D Euler Roe, index 20 of 21 rows | −4.031446, −3.524530, 0.273056, 0.009703 | −4.031446, −3.524530, 0.273056, 0.009703 | PASS for both; four zero errors |
| Release M6 Euler, index 10 of 11 rows | −4.825509, −4.205271, 0.277086, 0.006619 | −4.820125, −4.199875, 0.277326, 0.006484 | FAIL for both |

The fields are density log10 RMS, energy log10 RMS, CL and CD. The unchanged
inclusive absolute tolerance is 1e-5. M6 absolute errors remain
0.005384, 0.005396, 0.000240 and 0.000135. `comparison.json` independently
recomputes these comparisons from accepted raw solver logs and binds every case
to its accepted receipt, input hashes and numerical report.

**Equality is limited to these selected printed fields.** Raw saved outputs show
that the 2D history CSV bytes match, but its surface CSV differs. Both M6 history
and surface CSV bytes differ between builds. Their separate hashes are retained;
no equality of all higher-precision values or internal states is claimed.

## Controlled inputs and runtime scope

Within each profile, source configuration, captured `run.cfg`, mesh, geometry,
units, frames, conditions, references, numerical profile and resource controls
match. Every captured input hash/role/size matches except the required runtime
build receipt. Binary identity and build paths are recorded separately.

The isolated build used the same SU2 8.6.0 source, Apple compiler/SDK, full
precision and minimal serial feature profile. All 105 Meson options and all
307 normalized compiler commands were compared: only optimization O2→O3 and
the isolated prefix/build paths differ. The build plan and verification evidence
are in `provenance`; full logs/source inventories/tooling are retained in
`docs/evidence/prompt31-o3-build` in the repository.

The original O2 runtime remains the default and its files/results were not
replaced. The original M6 discrepancy remains unresolved. These observations
do not establish an architecture explanation or physical accuracy. No O3 long
run was authorized or performed, and no target/tolerance/physics tuning followed.

## Independent scientific states and reporting correction

All four short jobs completed execution, but their steady assessments remain
FAIL: they do not satisfy their residual/stability requirements. A short release
regression PASS does not establish steady convergence. Experimental comparison
is unavailable for this runtime test and physical validation is not established.

The first O3 2D `run.json` retains its historical top-level `PASS`, which referred
to the legacy accepted regression receipt checks. It is preserved exactly,
alongside its exact executed runner. A later read-only reporting audit makes
the separate steady FAIL explicit. Public runner commit `6efe8d3` corrected
that status scope without changing worker physics, criteria, accepted files
or rerunning the solver. See
`provenance/prompt31-o3-short-reporting-audit.json`.

Each O3 case and the O2 M6 case retains its original execution-source snapshots
and runner, with hashes verified. The older O2 2D job retains the source
provenance recorded by prompt 29, including its worker hash; a missing complete
execution-source inventory is not fabricated. Historical `.py.txt` copies are
inert provenance, distinct from the separately labeled current assessment-runner
snapshot.

## Saved jobs

| Cohort/profile | Job directory |
| --- | --- |
| O2 2D | `cohorts/O2/euler2d/job` |
| O2 M6 | `cohorts/O2/m6/jobs/9fe3cc8a-d333-44c8-965e-1c505856f96a` |
| O3 2D | `cohorts/O3/euler2d/jobs/e38bf3b3-6f6e-4c05-9b97-86872e96685a` |
| O3 M6 | `cohorts/O3/m6/jobs/2ba463cf-c2fb-42ef-a8f9-fa1f5f2e65c5` |

All four archived jobs reload through the read-only accepted-hash validator.
Original case files were checked unchanged while copying. Only released owner
locks were omitted. Fresh O3 process-absence evidence is included; historical
PIDs are not current ownership or instructions to signal processes.

`archive-provenance.json` records exact copy paths and hashes. `inventory.json`
hashes every file except itself. Existing O2 archives remain unchanged elsewhere
in the repository. This is a saved-data comparison, not new CFD or validation.
