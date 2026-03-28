# codex2opencode Design

## Summary

`codex2opencode` is a standalone local one-way bridge from Codex to Opencode.

It inherits the successful boundaries from `codex2claude`:

- standalone single-purpose repository
- thin Codex skill
- bridge-owned session/state/locking/error translation
- full documentation from day one
- releasable quality rather than MVP quality

It does **not** expand into multi-model orchestration, multi-bridge coordination, or a generic framework for arbitrary backends.

## Product Goal

Build a stable and publishable `codex2opencode` repository that lets Codex send prompts to the local `opencode` CLI while preserving deterministic workspace-thread identity, safe local state, diagnostics, and release discipline.

## Non-Goals

- `codex-roundtable`
- Claude and Opencode orchestration in the same repository
- generic multi-backend bridge framework
- bridge-owned retry orchestration
- Opencode agent management UI
- public history browser in v1
- public `--model` or `--agent` flags in v1

## Baseline To Inherit From codex2claude

The following are intentionally inherited with minimal conceptual change:

- one-way bridge architecture
- thin skill wrapper that only maps user intent into CLI calls
- deterministic thread identity from workspace root plus optional thread name
- per-thread non-blocking lock files
- atomic state writes
- `ask`, `status`, `forget`, `gc`, and `doctor` as the baseline command set
- append-only run artifacts and bridge logs
- complete doc set:
  - `README.md`
  - `CONTRIBUTING.md`
  - `AGENTS.md`
  - `ARCHITECTURE.md`
  - `DEVELOPMENT.md`
- GitHub Actions test and release workflows
- PyPI Trusted Publishing release path
- Homebrew Python aware packaging guidance with `.venv-release`
- explicit warning that existing Codex sessions should not be assumed to hot-reload changed skills

## Opencode-Specific Differences

Unlike Claude's single JSON response model, Opencode emits a JSONL event stream during `opencode run --format json`.

Verified local facts for Opencode `1.3.3`:

- `opencode run --format json` emits machine-readable JSONL events
- each event includes `sessionID`
- `opencode run` supports `--session`, `--continue`, `--fork`, `--title`, `--model`, `--agent`, and `--dir`
- `opencode export <sessionID>` returns structured JSON for an existing session
- `opencode export <sessionID>` exits non-zero for missing sessions
- `opencode session delete <sessionID>` deletes an existing session and exits non-zero for a missing one
- `opencode debug paths` and `opencode debug config` provide useful diagnostics

These facts change the bridge implementation in three important ways:

1. `codex2opencode` must parse JSONL incrementally rather than parse a single JSON payload at the end.
2. Session verification should rely on `opencode export`, not on guessed internal storage layout.
3. The bridge can safely expose a small amount of Opencode-native session behavior where it materially improves v1 quality.

## Repository Structure

```text
codex2opencode/
  bridge/codex2opencode/
    __init__.py
    __main__.py
    cli.py
    opencode_cli.py
    event_stream.py
    state.py
    models.py
    paths.py
    threading.py
    locking.py
    logging_utils.py
    errors.py
    version.py
  skills/codex-to-opencode/SKILL.md
  tests/
  README.md
  CONTRIBUTING.md
  AGENTS.md
  ARCHITECTURE.md
  DEVELOPMENT.md
  pyproject.toml
  .github/workflows/test.yml
  .github/workflows/release.yml
  LICENSE
```

## Public CLI For v1

### Commands

`codex2opencode` v1 exposes:

- `ask`
- `status`
- `forget`
- `gc`
- `doctor`

### ask Flags

`ask` supports:

- `--prompt` required
- `--workspace`
- `--thread`
- `--new`
- `--fork`
- `--title`
- `--timeout`

### Explicit v1 Decisions

- `--fork` is included in v1 because it is a native Opencode session operation with clear value.
- `--title` is included in v1 because it improves session readability without complicating bridge state.
- `--model` is deferred to a later release because provider/model availability varies across machines and would make v1 support and diagnostics weaker.
- `--agent` is deferred because it introduces additional semantics that are not required for the one-way bridge product.
- a dedicated `history` command is deferred because `status` plus export-backed metadata is enough for v1 and keeps the first release focused.

### ask Semantics

- default mode:
  continue the mapped Opencode session for the selected workspace/thread if one exists
- `--new`:
  ignore mapped session and start a fresh Opencode session
- `--fork`:
  require an existing mapped session, fork it, and update the selected workspace/thread to point to the new forked session
- `--new` and `--fork` are mutually exclusive
- `--title` passes through to Opencode session creation or fork creation

## Thread Identity Model

Thread identity remains owned by the bridge.

The bridge will:

- canonicalize the workspace root with `Path(...).expanduser().resolve()`
- combine canonical workspace root with optional thread name
- hash that tuple into a deterministic SHA-256 thread key

This preserves the main stability property from `codex2claude`:

- one workspace plus optional thread name maps to one stable local bridge thread identity

The bridge thread identity is separate from Opencode's native `sessionID`.

## State Model

State root:

```text
~/.codex/codex2opencode/
  threads/
  runs/
  logs/
```

The root intentionally lives under `~/.codex/` to match `codex2claude` and keep Codex-related bridge state discoverable in one place.

### Thread State

Path:

```text
threads/<thread_key>.json
```

Proposed fields:

- `thread_key`
- `workspace_root`
- `thread_name`
- `opencode_session_id`
- `opencode_title`
- `created_at`
- `last_used_at`
- `last_status`
- `last_run_mode`
- `bridge_version`
- `opencode_version`
- `last_error`
- `message_count`
- `last_exported_at`

### Lock File

Path:

```text
threads/<thread_key>.lock
```

Locking remains per thread key, not global.

### Run Artifacts

Path:

```text
runs/<thread_key>/<timestamp>-<run_id>.json
```

Run artifacts should include:

- run id
- thread key
- timing
- resume/new/fork mode
- prompt hash
- exit code
- parse status
- session id seen
- session verification status
- stdout preview
- stderr preview
- event counts summary

### Logging

Path:

```text
logs/bridge.log
```

Append-only JSONL bridge log with action, outcome, thread key, and concise error metadata.

## Main ask Flow

1. Resolve canonical workspace root.
2. Derive deterministic thread key from workspace root and optional thread name.
3. Acquire a non-blocking per-thread file lock.
4. Load thread state unless `--new` was requested.
5. Resolve the desired Opencode invocation mode:
   - fresh
   - continue existing session
   - fork existing session
6. Invoke `opencode run --format json`.
7. Parse JSONL events incrementally.
8. Capture the first `sessionID`.
9. Stream all `text` event content to stdout while concatenating it for run recording.
10. Wait for Opencode to exit.
11. Fail if exit code is non-zero or no `sessionID` was captured.
12. Call `opencode export <sessionID>` to verify the session exists and to gather metadata.
13. Persist updated thread state and run artifact.
14. Append a bridge log entry.

## Event Stream Parsing Contract

`event_stream.py` is the highest-risk Opencode-specific module and must have a narrow contract.

### What It Must Do

- read stdout as JSONL
- handle events incrementally
- capture `sessionID`
- concatenate all `type == "text"` parts in order
- count or summarize non-text events for debugging
- tolerate individual malformed lines well enough to surface a useful failure mode

### What It Must Not Do

- scrape human-readable Opencode output
- assume fixed ordering between `step_start`, `tool_use`, and `step_finish`
- assume only one text event exists
- depend on Opencode internal storage
- silently ignore total parse failure

### Success Condition

The `ask` command is considered successful when:

- the Opencode subprocess exits with code `0`
- at least one valid `sessionID` was observed
- `opencode export <sessionID>` succeeds after the run

The displayed answer is the concatenation of all `text` events seen during the stream.

This avoids losing earlier text fragments and preserves streaming UX without requiring a second pass over exported history to reconstruct the answer.

## Error Model

Error translation remains bridge-owned.

Important categories:

- Opencode invocation failure
- Opencode timeout
- lock conflict
- invalid arguments
- state corruption
- event stream contract failure
- session verification failure

Exit codes should remain centralized in `errors.py`, mirroring the discipline used in `codex2claude`.

## doctor Design

`doctor` is part of v1, not a later add-on.

It must print JSON and check:

- resolved bridge root and key paths
- `opencode` executable availability
- readable `opencode --version`
- readable `opencode debug paths`
- parseable `opencode debug config`
- selected thread state is `missing`, `ok`, `error`, or `orphaned`
- mapped session, if present, can be verified with `opencode export`
- lock-path health for the selected thread

`doctor` returns non-zero when:

- Opencode availability checks fail
- state file is corrupted
- mapped session is orphaned

## forget and gc Semantics

### forget

`forget` should:

- delete the bridge thread state file
- delete the lock file
- call `opencode session delete <sessionID>` for the mapped session by default

If the Opencode session no longer exists, `forget` should still succeed after removing bridge state, while surfacing a warning in stderr or logs.

This behavior matches the user expectation that forgetting a thread should actually delete that thread rather than merely dropping a local pointer.

### gc

`gc` should only clean bridge-owned stale files:

- old thread state files
- old lock files that are not currently locked
- old run directories

`gc` should **not** bulk-delete unrelated Opencode sessions from Opencode's own storage.

## Skill Design

Skill path:

```text
skills/codex-to-opencode/SKILL.md
```

Skill principles:

- remain thin
- collect prompt and thread intent
- choose default thread, named thread, `--new`, or `--fork`
- call `codex2opencode`
- return stdout or surface stderr

The skill must not own:

- JSONL parsing
- session storage
- retries
- export verification
- custom lock handling

### Trigger Design

Triggers should be explicit and action-based.

Good examples:

- `Use the codex-to-opencode skill`
- `ask Opencode about this`
- `send this to Opencode`
- `let Opencode review this`
- `ask oc about this`
- `oc review this`
- `给 Opencode 看看`
- `让 Opencode 看一下`
- `问问 Opencode`
- `给 oc 看看`

Rules:

- `oc` is only treated as a trigger when surrounded by action intent like ask, review, check, look, 问, or 看
- bare `oc` must not be treated as a trigger
- docs must explicitly say skill changes are safest to test in a fresh Codex session

## Testing Strategy

v1 requires a full test suite, not a minimal demo suite.

### Unit Tests

- thread key stability
- paths and environment overrides
- state save/load and corruption handling
- lock conflict behavior
- Opencode command construction
- event stream parsing for:
  - single text event
  - multiple text events
  - tool-use events
  - malformed JSON line
  - missing session id
  - empty text response

### Fake-CLI Integration Tests

- first ask creates state and returns success
- second ask resumes existing session
- `--new` forces fresh session
- `--fork` creates a new session id and rewrites mapping
- workspace path is passed as Opencode working directory
- run artifacts record duration, parse summary, and session verification
- corrupted thread state is replaced on next ask when recovery is safe
- `forget` removes mapping and handles missing remote session gracefully
- `doctor` returns correct shapes for ok, missing, corrupted, and orphaned state
- `gc` removes stale files but skips locked threads

### Opt-In Real Opencode Tests

Behind an environment flag such as `CODEX2OPENCODE_RUN_REAL=1`:

- real fresh ask smoke
- real resume smoke
- real fork smoke
- real doctor smoke

### Documentation And Packaging Tests

- skill file exists
- `pyproject.toml` exists
- package metadata is coherent

## Documentation Requirements

The repository must ship from day one with:

- `README.md`
- `CONTRIBUTING.md`
- `AGENTS.md`
- `ARCHITECTURE.md`
- `DEVELOPMENT.md`

Important topics to cover:

- installation
- direct CLI usage
- thread semantics
- `doctor`
- trigger phrase guidance
- fresh-session skill validation
- release process
- Homebrew Python and `.venv-release`
- fork maintenance and Trusted Publishing setup

## Release Strategy

Release strategy mirrors the proven `codex2claude` approach:

- Python packaging with `setuptools`
- tag-driven GitHub Actions release workflow
- PyPI Trusted Publishing
- local `.venv-release` for build and `twine check`

Minimum release verification:

- full unit suite
- fake-CLI integration suite
- build distributions
- `twine check dist/*`
- real Opencode fresh ask smoke
- real Opencode resume smoke
- real Opencode fork smoke
- fresh-session Codex skill smoke if environment allows

## Deferred Decisions

These are explicitly deferred past v1:

- public `--model`
- public `--agent`
- dedicated `history` command
- richer session browsing UI
- any multi-bridge or roundtable orchestration

## Key Risks And Guardrails

### Risks

- Opencode JSONL event contract changes
- malformed or partial JSON lines during failures
- stderr noise while stdout remains machine-readable
- fork semantics rewriting session identity
- orphaned bridge mappings when Opencode sessions are deleted externally

### Guardrails

- rely only on `--format json` and documented commands
- treat `sessionID` as opaque
- verify sessions through `opencode export`
- keep state bridge-owned and minimal
- test fork behavior against the real CLI
- keep public v1 surface intentionally narrow

## Final Recommendation

Ship `codex2opencode` v1 as a standalone, releasable bridge that:

- keeps the `codex2claude` engineering discipline
- exposes `ask/status/forget/gc/doctor`
- adds only the high-value Opencode-native `--fork` and `--title` ask options
- centers correctness on robust JSONL parsing and export-backed session verification
- keeps the skill thin and the repository scope narrow
