# PRINT_COMPANY01 — local printer-company handoff

- [mesh-validation.json](mesh-validation.json): all 15 binary STL conversions pass
  independent parsing, closed/manifold/orientation/component/facet checks, bounds
  comparison and volume comparison against the validated source 3MF. Source3MF and
  STEP hashes match the v3 manifest; STEP units are millimetres. Mesh
  self-intersection analysis remains unrun.
- [package-qa.json](package-qa.json): all 45 format alternatives match their recorded
  hashes; CSV quantities total26 assembly pieces,9 Stage A,20 Stage B and29 shipped
  printed pieces including coupons. The 57-file ZIP passes CRC, member-path and
  extracted-byte hash checks. The Desktop copy has the same SHA256. Relative
  Markdown links resolve; executable macros, native documents/backups and private
  home paths are excluded.
- PDF QA: all three A4 pages are text-checked, rendered with Poppler and visually
  inspected at full-page resolution. Tables, assembly image and instructions are
  legible with no observed clipping. Render paths/hashes and PDF hash are recorded
  in package-qa.json. ReportLab 5.1.0 and pypdf 7.1.1 run in an isolated task venv.

Deliverables: [local package](../../../projects/coursework-variant1/print-company-v3/00_START_HERE.txt),
[ZIP](../../../projects/coursework-variant1/Variant1-PRINT-COMPANY-v3.zip) and
[three-page brief](../../../output/pdf/Variant1-Print-and-Assembly-Brief.pdf).
The same ZIP is placed on Desktop for attachment. MESSAGE_TO_PRINTER.txt is a
prepared quote request with a shipping-destination placeholder.

This reuses the current low-metal-v3 solids/exports without launching a CAD worker
or changing source/native geometry. Prior [native evidence](../mechanism03/README.md)
remains separately qualified. No printer company has received files and no order,
purchase or physical manufacture has been placed. Actual printing, measured fits,
latch elasticity/forces/fatigue, creep, wear and loaded operation remain pending.
