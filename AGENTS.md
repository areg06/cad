# AeroWorkbench working rules

## Project context

AeroWorkbench is an aviation CAD and analysis application. The initial product
is a custom FreeCAD workbench with an independent domain/command layer, an
embedded Codex assistant and a real terminal. Later phases add printing,
rendering, aerodynamics, structural analysis and aircraft assemblies.

The reported target machine is an Apple M2 Mac with 8 GB unified memory. The
user is an experienced programmer. These are project inputs, not an environment
audit; prompt 02 must record the actual installed hardware and software.

## Scope and preservation

- Work through the playbook in order under the user's standing instruction:
  "do one after another without asking" (2026-11-14). Complete each acceptance
  gate before advancing. Stop dependent work at genuine blockers; continue
  independent work where the prompt explicitly permits it.
- Inspect the current repository, applicable instructions and existing changes
  before editing. Preserve the user's work and merge project records without
  discarding existing content.
- The user delegated unspecified routine scope choices on2026-11-17: "choose
  this things yourself". Choose reasonable bounded defaults and record their
  provenance without repeated preference questions. Preserve explicit user choices
  and the restrictions on publication, purchases, uploads and manufacturing.
- Read `docs/progress.md` and `docs/decisions.md` at the start of each task.
  Read the relevant scope, environment and acceptance records once they exist.
- Keep the domain model, command contracts and worker interfaces independent of
  the FreeCAD host. Keep host-specific UI and integration code in its adapter.

## Implementation and execution

- Use Terra for Computer Use actions and native UI verification, as requested by
  the user. Keep implementation work in the primary agent unless otherwise
  instructed.
- Use current primary documentation and APIs verified for the installed version.
  Record the versions and sources used when implementing an integration. Never
  invent API names, solver results or unavailable capabilities.
- Validate units and geometry at their boundaries. Reject invalid inputs and
  distinguish measured results from assumptions or illustrative values.
- Keep CAD mutations on the host GUI thread. Serialize mutations and use the
  host's supported transaction mechanisms when they are implemented.
- Run one heavy worker at a time by default on the 8 GB target Mac. Keep
  workloads modest and measure resource use before expanding them.
- Keep credentials out of source, fixtures, logs and reports. Do not record
  unrelated personal information in diagnostics.
- Do not publish, purchase services, upload designs or launch physical
  manufacturing without the user's instruction.

## Evidence and completion

For every numbered task:

1. Inspect its prerequisites and completion gate against the actual project.
2. Implement the authorized work and run focused, meaningful checks.
3. Fix in-scope failures before stopping. If an external prerequisite prevents
   completion, record the exact blocker and the remaining action.
4. Record `PASS`, `BLOCKED` or `FAIL` with observed evidence in
   `docs/progress.md`. Use `PENDING` for work that has not been attempted.
5. Label mock tests, live integrations, manual observations and physical checks
   separately. Never call an unrun check passed or treat a mock as a live pass.
6. Update `docs/decisions.md` for decisions and unresolved inputs introduced by
   the task. Do not fabricate a decision when required information is absent.
7. End with changed files, checks and their results, limitations, and the next
   eligible prompt number. Implementation existing is distinct from acceptance
   evidence being complete.

## Continuation authorization

Prompt 00 is complete. The user has authorized subsequent numbered tasks in
sequence without repeated confirmation. Read the latest progress record to find
the next eligible task. This supersedes the original requirement to request a
separate instruction for each prompt. It does not authorize external publication,
purchases, design uploads or physical manufacturing.

Reference: `aviation_cad_codex_prompt_playbook.pdf`, prompt 00, page 5.
