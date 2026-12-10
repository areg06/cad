# PROJECT_TERMINALS01 — one terminal/Codex chat per open document

- [native-routing.json](native-routing.json): actual in-process GUI-thread routing
  and two real independent PTYs. A temporary shell prints its marker and the
  router restores the original project, shell PID 33121 and Codex PID 33175. The
  fixture alone is stopped. No second Codex model turn is claimed.
- [core.json](core.json): 541 portable tests pass in 46.140 s. Includes three focused
  document-identity, Save As and shell-quoting boundary checks; synthetic/replayed
  solver tests remain distinct from live native or physical checks.
- [static.json](static.json): focused Ruff/format/grammar results, installed CLI
  version/recognized options, task-source hashes and preserved-process observation.

Terra separately observes the project-labelled right-side terminal and Codex chat
button, with the existing conversation/completed reply still visible. The migration
does not restart FreeCAD or send input to the original chat. The test context is
synthetic; its terminal/PTY and the original running Codex process are real.

Normal new-project Codex launch arguments are verified against the installed CLI,
not by a second live model conversation. Context routing is per open native
document; reopening a document/application does not automatically resume history.
Closing/ending a terminal affects its owned PTY, while hiding/switching preserves it.
No CAD geometry changes, authentication-policy changes or external uploads occur.
