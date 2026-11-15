# Actual supplied-mesh SU2 reference

Prompt29 reference-adapter gate: **PASS**. Separate1000iteration convergence:
**FAIL / NOT CONVERGED**. Physical validation: **not_validated**.

These are actual native SU2v8.6.0 arm64 serial runs from acceptance-03, not mock
solver data. The original supplied mesh, Roe configuration, proposal and source
format erratum remain hashed in every case. Original21iteration numerical
criteria are unchanged; the longer case retains its failed numerical receipt.

| Folder | Actual outcome |
| --- | --- |
| release-regression |21rows; official displayed index20 matches all4targets exactly; no convergence claim |
| convergence |1000rows, native exit0; all4frozen residual/stability checks FAIL |
| lifecycle-cancel |live native child observed; cancelled, child/adapter/supervisor exit confirmed; no accepted result |
| lifecycle-timeout |live native child observed; timed_out, child/adapter/supervisor exit confirmed; no accepted result |

The folder name `convergence` identifies the assessment's purpose. Its result is
not converged. Native density log10RMS ends at-4.67375766 against-10. The last101
printed CL/CD/CMz samples contain two values each; their normalized adjacent
mean changes are5.910169557e-4/1.737857e-4/4.412566e-4, exceeding1e-6. Keep these
outputs for diagnosis; no steady or physical-performance result is established.

| Official21iteration field | Expected printed | Actual printed | Full CSV value |
| --- | ---: | ---: | ---: |
| density log10RMS |-4.031446 |-4.031446 |-4.031445733 |
| energy log10RMS |-3.524530 |-3.524530 |-3.524530049 |
| CL |0.273056 |0.273056 |0.2730561325 |
| inviscid CD |0.009703 |0.009703 |0.009702936573 |

Each printed absolute error is0 against the unchanged1e-5 criterion. CMz is
captured as+0.03603847678 at index20; no official moment target is supplied.
Native CMz is positive counterclockwise/nose-down in x-aft/y-up.

The exact mesh has5233points/10216triangles/200wall nodes. This is a steady2D
Euler STANDARD_AIR case at Mach0.8/alpha1.25deg/p101325Pa/T288.15K. Roe/MUSCL/
Venkat and supplied farfield remain unchanged. No viscosity/Re/turbulence model
or NASA-TMR/experimental geometry is substituted. Reference area1m2/chord1m/
moment origin(.25,0,0)m are explicit. Dimensional loads in JSON assume the2D1m
reference span; no3D wing or aircraft loads are measured. Primitive surface
values are natively nondimensional with explicit SI conversions alongside them.

Native binary SHA2686b8064c02a4de21f67fe23f9a4b11a71cfb3d02a6801943bb809a370291b8;
build receipt SHA1c8595c249a14cd8c25fc36ccac39f5211863899ca03a581cb6ab3b3d81800fc.
Actual worker Python3.13.0/arm64/Darwin is recorded in parsed results. Native
child times/peak RSS:21rows0.367s/38174720bytes,1000rows13.423s/38305792bytes.
These are native-child measurements, not complete application RSS or OS caps.

Both [short history/Cp](release-regression/native-histories.png) and
[long history/Cp](convergence/native-histories.png) were rendered with
Python3.13.18/Matplotlib3.11.2/NumPy2.5.3 and visually inspected. Titles explicitly
separate regression PASS from convergence FAIL. Full original CSVs, solver logs,
configurations, monitors, input hashes and receipts remain beside parsed data.

Independent polygon pressure integration reproduces native CFx/CFy/CMz and
wind-axis CL/CD for both cases within each history writer's10-significant-digit
quantum (maximum absolute difference about4.9e-11). This is arithmetic closure on
the same native data, not an independent flow solver or physical comparison.
Reproduce with `scripts/check_su2_surface.py` and a new evidence destination.

`contents.json` inventories original bytes. These saved cases are read-only
evidence; no saved PID is permission to stop a process or replay a job. Current
general results UI does not support this SU2 method. See
[workflow, limitations and reproduction](../../docs/su2-reference.md).
