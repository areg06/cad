# CFM56-7B reference CAD - first modeling pass

The selected engine family is CFM56-7B. This is an original, non-operating
reference/cutaway model, not a production replica. It uses native FreeCAD named
dimensional sketches, revolutions, lofted blade prototypes and linked repeats.
The saved model needs no custom Python proxy to reopen/recompute.

Published anchors:2508mm engine length and2118x1829mm overall envelope, plus
1fan/3LPC/9HPC/annular combustor/1HPT/4LPT architecture from
[EASA E.004issue07 p13](https://www.easa.europa.eu/en/downloads/7795/en).
The overall envelope includes features not modeled here and is not a casing
diameter. Nominal61in fan diameter comes from
[DGCA p7](https://www.dgca.gov.in/digigov-portal/Upload?attachId=vzb6M37FKURp%2FbrgRTzOZg%3D%3D&flag=iframeAttachView);
1549.4mm is unit conversion, not measurement precision. The24fan count is
confirmed in the [public CFM bulletin, p22](https://downloads.regulations.gov/FAA-2017-0313-0019/attachment_2.pdf).
Source receipts are in sources.json; downloaded PDFs are not redistributed.

Every internal station/profile/chord/twist/wall/gap and downstream blade-repeat
count is a schematic estimate. Nine HPC stages are represented by rings; LPC/HPT/
LPT have sparse illustrative blade rows. Accessories, stators, seals, bearings,
fuel/control/oil systems and production attachments are not detailed. Geometry,
mass, clearances, stress, airflow, thrust, temperature and operating limits are
not validated. No manufacturing or physical operation is authorized.

Edit native Parameters.EngineLength, FanDiameter and ShellSweepDeg (270cutaway,
360closed). Profiles and placements reference these through native expressions.
Blade sections retain editable named dimensional sketch constraints. The current
layout supports2000..3000mm length,1300..1800mm fan diameter and180..360degree
shell sweep for reference editing, not an operational envelope. Changing fan
count or stage architecture requires a fresh generated variant. Modeling includes
separate contacting/overlapping assembly parts, not a fused engine or certified
clearance model. STEP exports the component solids at full scale in millimetres.

Run4portable arithmetic checks with Python unittest discovery in this folder.
Native build/check: scripts/model_reference_jet.py plan/run with fresh work and
plan directories on the pinned FreeCAD weekly2026.11.11 arm64 host. The registered
runner enforces normal pressure1, one heavy lease,1GiB sampled stop,120s/phase
and512MiB disk reserve. It builds fresh, verifies all solids/independent revolution
volumes, tests shell360/Undo and length edit/Abort, saves/exports, then independently
reopens native and STEP files. Actual results and manual viewing are recorded
separately; existence of this code is not acceptance evidence.
