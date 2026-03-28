# AGENTS.md

This file is for coding agents and developers working in this repository.

## Project Summary

`codex2opencode` is a local one-way bridge from Codex to Opencode.

Current scope:

- Codex sends a prompt to Opencode through the local `opencode` CLI
- the bridge stores Opencode `sessionID`
- later asks can resume the same Opencode thread
- fork and title flow through to native Opencode CLI flags
- a thin Codex skill maps natural-language requests onto the bridge CLI

Out of scope for the current product:

- bidirectional Codex-Opencode protocols
- Claude orchestration inside this repository
- roundtable or multi-model discussion systems
- bridge-owned retry orchestration
- over-generalized multi-backend frameworks

## Repository Map

- `bridge/codex2opencode/cli.py`: CLI entrypoints for `ask`, `status`, `forget`, `gc`, `doctor`
- `bridge/codex2opencode/opencode_cli.py`: Opencode subprocess command construction and diagnostics
- `bridge/codex2opencode/event_stream.py`: JSONL event parsing for `opencode run --format json`
- `bridge/codex2opencode/state.py`: thread-state persistence
- `bridge/codex2opencode/threading.py`: canonical workspace resolution and thread-key hashing
- `bridge/codex2opencode/locking.py`: per-thread file lock
- `bridge/codex2opencode/paths.py`: state-root path layout
- `skills/codex-to-opencode/SKILL.md`: Codex-facing trigger surface
- `tests/`: unit tests and opt-in real Opencode smoke tests
- `README.md`: user-facing usage docs
- `DEVELOPMENT.md`: developer workflow and verification handbook
- `CONTRIBUTING.md`: development and release workflow
- `ARCHITECTURE.md`: design and data-flow reference

## Core Invariants

- Keep the skill thin. Session logic belongs in the bridge, not in `SKILL.md`.
- One workspace plus optional thread name maps to one deterministic thread key.
- Resume and fork behavior must use Opencode's native `sessionID`.
- State writes should remain atomic via temp-file replace.
- Same-thread concurrent asks must fail with lock conflict, not corrupt state.
- `doctor` should stay focused on bridge health, Opencode availability, and thread-state diagnostics.
- `forget` should remove the local mapping and attempt remote session deletion.

## Common Commands

Editable install:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
```

Run tests:

```bash
PYTHONPATH=bridge python3 -m unittest discover -s tests -p 'test_*.py' -v
```

Run real Opencode smoke tests:

```bash
PYTHONPATH=bridge CODEX2OPENCODE_RUN_REAL=1 python3 -m unittest tests.test_real_opencode_cli -v
```

Bridge smoke:

```bash
codex2opencode ask --prompt "Reply with ok only" --workspace "$PWD" --new
codex2opencode doctor --workspace "$PWD"
```

Skill smoke in a fresh Codex session:

```bash
codex exec -C "$PWD" --dangerously-bypass-approvals-and-sandbox "Use the codex-to-opencode skill. Ask Opencode to reply with ok only."
```

Packaging:

```bash
python3 -m venv .venv-release
. .venv-release/bin/activate
python3 -m pip install build twine
.venv-release/bin/python -m build
.venv-release/bin/python -m twine check dist/*
```

## Change Guidance

When changing CLI behavior:

- update unit tests first or in the same change
- keep exit codes aligned with `bridge/codex2opencode/errors.py`
- update `README.md` if user-visible behavior changes

When changing state shape:

- preserve compatibility when practical
- update `doctor` output expectations and related tests
- document the new fields and failure modes

When changing skill triggers:

- update `skills/codex-to-opencode/SKILL.md`
- update trigger examples in `README.md`
- verify at least one natural-language trigger in a fresh Codex session
- avoid vague aliases that could route unrelated requests

## Release Notes For Agents

- GitHub release publishing is tag-driven through `.github/workflows/release.yml`
- PyPI publishing uses Trusted Publishing
- do not claim a release succeeded until GitHub Actions and PyPI both confirm it

## Preferred Direction

Keep this repository narrow and stable. New bridge types belong in sibling repositories, not in this one.
