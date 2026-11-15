# Direct Codex CLI acceptance

Prompt 14: PASS. A real Codex CLI turn executed 14 CAD MCP calls against GUI
host PID 9953. The evidence is native tool output, with an independent final
state query; assistant prose is not substituted for operations.

Installed Codex 0.169.0 supports a scoped invocation without changing user files:

- `exec --ignore-user-config` skips personal config.toml but continues using
  the existing authentication store. No HOME/CODEX_HOME override is used.
- `--ephemeral` skips session rollout persistence. It does not mean every
  application cache disappears; no broader storage guarantee is claimed.
- `-c key=value` supplies this run's command/args/cwd/timeouts and approvals for
  the single generated-fixture CAD server. No mcp add/remove or persistent
  trust/configuration change is made.
- `--json` exposes executed MCP call events; narrative assistant text is not
  counted as CAD evidence. `--sandbox read-only` limits model shell/file actions,
  with shell/apps/plugins/memory disabled and no web tool. A separate empty
  temporary working directory avoids supplying real repository/design files.
- `--skip-git-repo-check` permits that owned temporary directory. Existing
  ChatGPT login status is verified through the CLI without reading credentials.

The normal merged config's empty mcp_servers CLI table does **not** clear inherited
servers in this installed version (read-only preflight found inherited entries).
Therefore do not rely on an empty table as isolation. The task uses the documented
ignore-user-config flag and one declared server, with app/plugin sources disabled.
The evidence collector rejects any executed MCP call to another server.

Source/flag verification completed before the turn:

- [Official CLI options](https://learn.chatgpt.com/docs/cli/reference):
  ignore-user-config/auth behavior, ephemeral, json, sandbox, skip-git-repo-check.
- [Official configuration](https://learn.chatgpt.com/docs/config-file/config-advanced):
  per-invocation TOML overrides.
- [MCP configuration](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) and
  [configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference):
  stdio command/args/cwd, timeouts and scoped tool approval modes.
- Installed `codex exec --help`, `features list`, `mcp get` override parsing and
  `login status` agree. No --trust, user rules bypass or sandbox-bypass flag used.

The agent-facing [tool guide](cad-tool-guide.md) defines explicit mm/deg, live
session/revision guards, stable/semantic references, measure-after-edit/Undo,
error handling and timeout uncertainty. The bounded live task is to create the
default wing, measure 1000 mm, set full span 1200 mm, inspect/measure it, reject a
missing UUID/unit mismatch/stale revision, then Undo only the span edit and
measure 1000 mm again.

`scripts/check_codex_cli.py` launches the actual isolated-configuration GUI host,
actual Codex CLI and actual project MCP server. It records only CAD tool names,
structured native results, bounded sanitized errors and counts. It does not
retain raw CLI streams or authentication content. It independently queries final
native state rather than trust the assistant's conclusion. The host creates and
closes only its generated fixture; no personal design or file is submitted.

Run with a new work directory:

```sh
.venv/bin/python scripts/check_codex_cli.py \
  --host "$HOME/Applications/FreeCAD-weekly-2026.11.11.app/Contents/Resources/bin/freecad" \
  --work-dir tmp/codex-cli-new --evidence docs/evidence/prompt14-live-codex.json
```

Observed spans were 1000.0000002,1200.0000002 and 1000.0000002 mm after Undo;
volumes 2133055.739160021,2559666.8869920257 and2133055.739160021 mm³. The tiny
bounding-box tolerance expansion is kernel geometry accounting, not a parameter
change. Missing object, wrong unit and stale revision produced their actual
structured error codes. Independent native state confirms one wing at the
restored revision 1, with1000 mm full-span parameter. CLI and host both exit 0;
socket workers/clients/document references are released and endpoint removed.
See [live evidence](evidence/prompt14-live-codex.json).

The first turn timed out locally without any tool events while the desktop was
unavailable; no operation was claimed. After the user unlocked, a separate real
[startup/auth probe](evidence/prompt14-startup-probe.json) returned the exact
READY response in 9.4 seconds, and the full turn passed. No authentication or
workspace-policy override was needed. Terra's separately resumed recipe controls
also passed and original preferences were restored.

If authentication or enforced workspace policy blocks a future turn, preserve prompt13
and record the exact sanitized blocker. Never replace the live gate with a mock,
an expected measurement or a plausible final paragraph.
