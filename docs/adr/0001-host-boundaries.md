# ADR 0001: FreeCAD host with independent Python boundaries

Date: 2026-11-14. Status: accepted for the initial release.

## Context

The project needs editable, persistent aviation geometry and an integrated
assistant on an M2/8 GB Mac. The playbook selects a workbench as the first host.
No runtime has been audited yet. The domain must remain usable outside the GUI.

## Decision

Use a `src/aeroworkbench` package with separate domain, commands, FreeCAD adapter,
Codex adapter and worker interface packages. Domain and command imports must not
load FreeCAD, Qt, GUI libraries or start subprocesses. Only the FreeCAD adapter
will own host geometry and GUI interactions; all CAD mutations must reach its
GUI-thread command path. Workers will consume explicit serialized inputs rather
than live GUI objects. This is an architectural boundary, not an implemented job
service or threading guarantee.

Use the standard-library `unittest` runner and Ruff for lightweight development.
Package the pure core using setuptools and `pyproject.toml`. Require no runtime
third-party dependencies. Keep Python syntax at 3.10 until prompt 02 verifies the
host and revises compatibility if necessary. Do not install any solver stack or
Qt as part of the skeleton. No claim of FreeCAD compatibility is made until
checks run inside its selected interpreter.

## Consequences

Core tests can run without the host. Adapter packages initially contain only
documentation, not fake functioning integrations. Later prompts implement typed
contracts at their intended gates. The application cannot create geometry yet.

Packaging references consulted on 2026-11-14:

- [Python Packaging User Guide](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)
- [Setuptools configuration](https://setuptools.pypa.io/en/stable/userguide/pyproject_config.html)
