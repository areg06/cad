# AeroWorkbench decision log

Record the date, source, rationale and consequences of material decisions here.
Preserve previous decisions; supersede them explicitly when the user changes
direction. Unresolved inputs remain unresolved until evidence or the user
provides them.

## 2026-11-14 - Prompt 00: working agreement

Status: accepted by the user's instruction to begin prompt 00.

- Use AeroWorkbench as the working name.
- Start with a custom FreeCAD workbench and independent domain/command layer,
  an embedded Codex assistant and a real terminal. This records the playbook's
  initial direction; implementation and detailed architecture are later tasks.
- Work one authorized numbered task at a time and maintain evidence in
  `docs/progress.md`. No later build prompt is included in prompt 00.
- Use the rules in `AGENTS.md` for preservation, API verification, units and
  geometry validation, GUI-thread mutations, resource use and credentials.
- Default to one heavy worker at a time for the reported M2/8 GB target.
- Require a user instruction before publishing, purchasing services, uploading
  designs or launching physical manufacturing.

Source: supplied playbook, prompt 00 (page 5), and the user's confirmation to
start that prompt. Local source:
`/Users/aregkhachatryan/Downloads/aviation_cad_codex_prompt_playbook.pdf`.

Reason: establish continuity and verifiable completion before building code.

Consequence: prompt 00 creates only project rules and records. Git initialization,
the Python skeleton, detailed scope and architecture belong to prompt 01.

## Known inputs and unresolved items

| Item | State | Resolution point |
| --- | --- | --- |
| Target hardware | Reported Apple M2, 8 GB unified memory; not audited | Prompt 02 |
| User experience | Experienced programmer, as stated in the playbook | Project input |
| Installed FreeCAD, Python, Qt and Codex versions | Not inspected or selected | Prompt 02 |
| Printer dimensions and material | Unresolved | Relevant print-preparation task |
| Engine family and intended use | Unresolved | Engine requirements gate, prompt 38 |
| Detailed architecture and package/runtime compatibility | Deferred | Prompts 01-02 |

No live CAD, Codex, solver, rendering or manufacturing capability has been
established by this documentation task.

## 2026-11-14 - Sequential continuation and prompt 01

The user's instruction "do one after another without asking" supersedes the
original per-prompt confirmation requirement. Advance after evidence supports
each gate, preserving the restrictions on publication, purchases, design uploads
and physical manufacturing. A genuine missing prerequisite blocks its dependent
work, not unrelated diagnosis.

Prompt 01 uses the boundaries and provisional Python floor in
[ADR 0001](adr/0001-host-boundaries.md). The first release scope is recorded in
[product scope](product-scope.md). Runtime compatibility remains for prompt 02.
