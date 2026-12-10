# Variant1 coursework mechanism

The current local model is **revision 3**, the six-link mechanism with 26 printed
pieces and 12 metal fasteners. Its six visible teal bearing assemblies use
printed plain-bearing sleeves and raised collars.

Open the [current assembly](print-kit-v2/low-metal-v3/Variant1-assembly.FCStd)
through AeroWorkbench, use its adjacent
[Open-3D macro](print-kit-v2/low-metal-v3/Open-3D.FCMacro), or run from the checkout:

```sh
.venv/bin/python -B scripts/open_coursework_mechanism.py
```

Use the current [English guide](print-kit-v2/low-metal-v3/README.md),
[Armenian guide](print-kit-v2/low-metal-v3/README-hy.md) and
[print manifest](print-kit-v2/low-metal-v3/print-set.json) for file quantities,
assembly order and pending fit checks. The modern workspace provides Animate,
Exploded view and the embedded Inspector controls. D is a fixed pivot; CD and
DE form one rigid V-shaped lever.

| Revision | Location | Purpose |
| --- | --- | --- |
| 3 — current default | [print-kit-v2/low-metal-v3](print-kit-v2/low-metal-v3/README.md) | Printed bearing collars, reduced metal and sliding latch |
| 2 — retained | [print-kit-v2](print-kit-v2/README.md) | Corrected open V-shaped CDE with earlier metal hardware |
| 1 — historical | [print-kit](print-kit/README.md) | Original delivery, including the superseded C-E brace |

The nested revision 3 directory is an existing delivery path; revision 2 files
beside it are preserved. Delivery receipts record the earlier external UNI
copies separately. The [terminal handoff](TERMINAL_HANDOFF.md) describes that
conversation's revision 2 starting context.

For a printer-company quote, use the [revision 3 supplier ZIP](Variant1-PRINT-COMPANY-v3.zip)
or its [package contents](print-company-v3/00_START_HERE.txt). This contains
individual STL/3MF/STEP alternatives, quantities, staged fit checks, hardware list
and a print/assembly PDF. A matching ZIP is on Desktop. It has not been sent or
ordered; approve the fit stage before the remaining pieces are printed.

[Revision 3 evidence](../../docs/evidence/mechanism03/README.md) distinguishes
native geometry/export checks from live UI observations. Printing, measured fit,
latch response and wear remain pending.
