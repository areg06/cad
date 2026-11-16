# Recorded Euler channel study

This package contains actual local SU2 8.6.0 results and read-only verification,
not a successful mesh-convergence or physical-validation claim. The supplied
Inviscid Bump source mesh/configuration is pinned to SU2 Tutorials commit
`310ae180a7789803df0bba1bf53bbe73ec2e6e1e`; URLs, hashes and license are in
`reference/source-receipts.json` and `reference/LICENSE.txt`.

The completed cohort used the same original O2 binary, one thread, fixed 2000
iterations, native 240 s / overall 260 s deadlines and unchanged scientific
criteria for every case. The two observation/runtime errata preserve their
earlier registrations and explain the protocol changes. The historical source
copies in each case bind the code and runner used at execution; they need not
equal the subsequently extended public CLI.

| Case | Quadrilateral cells | Final native log10 RMS density | Numerical screen |
| --- | ---: | ---: | --- |
| stride-16 | 128 | -5.550837209 | FAIL |
| stride-8 | 512 | -8.361289260 | FAIL |
| stride-4 | 2048 | -12.67096106 | PASS |
| stride-2 | 8192 | -14.50971201 | PASS |
| stride-2-extended | 11520 | -14.58525511 | PASS |

The screen requires density <= -10 plus the registered CL/CD/CMz stability
limits. The two failed levels prevent an observed-order/extrapolation/GCI
claim. The plot retains their final Cp values as unconverged diagnostics.
`h = sqrt(3/Nnearfield)` is a declared cell-count proxy, not a pointwise uniform
refinement claim. Measured changing wall polylines and nonuniform terminal gaps
remain visible. First offwall distances refer to nodes, not cell centroids;
Euler/slip flow has no viscous y+ adequacy claim.

The fixed-apex Cp changes from -0.02609675945769442 to
-0.02609740127782667 when 0.5 m is added at each end. The registered normalized
change is 6.418201322494488e-6 <= 1e-5: PASS for this quantity and these two
domains only. All 8385 original nearfield nodes and 8192 cells match under the
recorded index translation. This screen does not establish general domain
independence or experimental agreement.

`channel-history.png`, `channel-refinement.png` and `channel-domain.png` plot the
completed cohort. `channel-studies.json` records independent verification and
quality assessments for both cohorts. History uses the named `Inner_Iter`
column; `Time_Iter` is not the steady iteration count. Exact zero stability
ratios are drawn at 1e-12 solely for logarithmic display.

`raw/current` preserves the completed cohort. `raw/prior-1` preserves the
earlier 120 s cohort: two numerical failures, one numerical pass, the fine
host timeout, and no executed domain case. Its 1628-row partial fine history
has no accepted numerical result or accepted final surface. Only released
`owner.lock` files are omitted from the copies; original manifests, partial
files, logs, source copies and failure records are retained unchanged.

`plot-provenance.json` binds the complete source inventories, copied files,
plotting-script copy and PNG bytes. `verification.json` records replay of the
packaged cohorts. `render-monitor` records plotting resource measurements;
these monitor filenames are inherited from a generic process helper and do
not describe a new CFD execution. `manifest.json` hashes every package file
except itself. No solver or mesh engine ran during plotting or packaging.

To verify and plot another terminal local cohort from the repository, run
`scripts/plot_cfd_channel.py --study STUDY --prior-study PRIOR --output-dir FRESH --archive`
with a Python environment providing the project and Matplotlib. The command
refuses nonterminal records, altered source/artifact bytes and existing output
directories. `--archive-only` avoids importing Matplotlib.
