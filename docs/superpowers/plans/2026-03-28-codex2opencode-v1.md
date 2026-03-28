# codex2opencode v1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and release a stable standalone `codex2opencode` bridge with `ask`, `status`, `forget`, `gc`, and `doctor`, plus Opencode-native `--fork` and `--title` support.

**Architecture:** The bridge remains a thin local Python CLI around the local `opencode` executable. It owns deterministic workspace-thread identity, lock files, atomic bridge state, JSONL event parsing, session verification via `opencode export`, and user-facing error translation. The Codex skill stays thin and only maps intent into CLI invocations.

**Tech Stack:** Python 3.11+ stdlib, `unittest`, `setuptools`, local `opencode` CLI, GitHub Actions, PyPI Trusted Publishing

---

## File Structure

### Runtime Files

- Create: `bridge/codex2opencode/__init__.py`
  Purpose: package marker exporting version
- Create: `bridge/codex2opencode/__main__.py`
  Purpose: `python -m codex2opencode` entrypoint
- Create: `bridge/codex2opencode/version.py`
  Purpose: single source of truth for bridge version
- Create: `bridge/codex2opencode/errors.py`
  Purpose: exit codes and bridge exception types
- Create: `bridge/codex2opencode/models.py`
  Purpose: typed dataclasses for thread state, run records, and parsed stream summary
- Create: `bridge/codex2opencode/paths.py`
  Purpose: `~/.codex/codex2opencode` path layout and env overrides
- Create: `bridge/codex2opencode/threading.py`
  Purpose: canonical workspace resolution and thread-key hashing
- Create: `bridge/codex2opencode/locking.py`
  Purpose: per-thread `fcntl` lock context manager
- Create: `bridge/codex2opencode/logging_utils.py`
  Purpose: UTC timestamps and JSONL bridge logging
- Create: `bridge/codex2opencode/state.py`
  Purpose: atomic save/load helpers for thread state and run artifacts
- Create: `bridge/codex2opencode/event_stream.py`
  Purpose: JSONL parsing, text concatenation, event counts, session capture
- Create: `bridge/codex2opencode/opencode_cli.py`
  Purpose: subprocess wrapper for `opencode run/export/session delete/debug/--version`
- Create: `bridge/codex2opencode/cli.py`
  Purpose: command parser and command handlers for `ask/status/forget/gc/doctor`

### Skill And Docs

- Create: `skills/codex-to-opencode/SKILL.md`
  Purpose: thin Codex wrapper with explicit action-based triggers
- Create: `README.md`
  Purpose: install, usage, threading, doctor, troubleshooting, trigger guidance
- Create: `CONTRIBUTING.md`
  Purpose: contributor workflow, test matrix, release checklist, fork guidance
- Create: `AGENTS.md`
  Purpose: repo constraints for coding agents
- Create: `ARCHITECTURE.md`
  Purpose: main flow, event stream contract, state model, error model
- Create: `DEVELOPMENT.md`
  Purpose: local setup, verification matrix, `.venv-release`, real smoke guidance

### Packaging And CI

- Create: `pyproject.toml`
  Purpose: project metadata, Python requirement, console script, package discovery
- Create: `.github/workflows/test.yml`
  Purpose: unit and packaging checks on push and PR
- Create: `.github/workflows/release.yml`
  Purpose: tag-driven build and PyPI Trusted Publishing
- Create: `LICENSE`
  Purpose: MIT license text
- Create: `.gitignore`
  Purpose: ignore Python artifacts, dist, virtualenvs, and temp state

### Tests

- Create: `tests/test_cli_smoke.py`
- Create: `tests/test_package_metadata.py`
- Create: `tests/test_paths.py`
- Create: `tests/test_threading.py`
- Create: `tests/test_locking.py`
- Create: `tests/test_state.py`
- Create: `tests/test_event_stream.py`
- Create: `tests/test_opencode_cli_mock.py`
- Create: `tests/test_ask_flow_mock.py`
- Create: `tests/test_admin_commands.py`
- Create: `tests/test_concurrency.py`
- Create: `tests/test_recovery.py`
- Create: `tests/test_skill_docs.py`
- Create: `tests/test_real_opencode_cli.py`

## Task 1: Bootstrap Package, Version, And Skeleton

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `LICENSE`
- Create: `bridge/codex2opencode/__init__.py`
- Create: `bridge/codex2opencode/__main__.py`
- Create: `bridge/codex2opencode/version.py`
- Test: `tests/test_cli_smoke.py`
- Test: `tests/test_package_metadata.py`

- [ ] **Step 1: Write the failing metadata smoke tests**

```python
from pathlib import Path
import unittest


class VersionSmokeTest(unittest.TestCase):
    def test_version_is_defined(self) -> None:
        from codex2opencode.version import __version__

        self.assertIsInstance(__version__, str)
        self.assertTrue(__version__)


class PackageMetadataTest(unittest.TestCase):
    def test_pyproject_exists(self) -> None:
        self.assertTrue(Path("pyproject.toml").exists())
```

- [ ] **Step 2: Run the smoke tests to verify they fail**

Run: `PYTHONPATH=bridge python3 -m unittest tests.test_cli_smoke tests.test_package_metadata -v`
Expected: FAIL with import errors and missing files.

- [ ] **Step 3: Create the package skeleton and metadata**

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "codex2opencode"
version = "0.1.0"
description = "Local Codex-to-Opencode bridge CLI"
readme = "README.md"
requires-python = ">=3.11"
license = "MIT"
authors = [{ name = "OpenAI Codex" }]
dependencies = []

[project.scripts]
codex2opencode = "codex2opencode.cli:main"

[tool.setuptools]
package-dir = {"" = "bridge"}

[tool.setuptools.packages.find]
where = ["bridge"]
```

```python
# bridge/codex2opencode/version.py
__version__ = "0.1.0"
```

```python
# bridge/codex2opencode/__init__.py
from .version import __version__
```

```python
# bridge/codex2opencode/__main__.py
from .cli import main

raise SystemExit(main())
```

- [ ] **Step 4: Add a minimal CLI stub that keeps imports valid**

```python
# bridge/codex2opencode/cli.py
def main(argv: list[str] | None = None) -> int:
    raise SystemExit("cli not implemented yet")
```

- [ ] **Step 5: Re-run the smoke tests**

Run: `PYTHONPATH=bridge python3 -m unittest tests.test_cli_smoke tests.test_package_metadata -v`
Expected: PASS

- [ ] **Step 6: Commit the bootstrap slice**

```bash
git add pyproject.toml .gitignore LICENSE bridge/codex2opencode/__init__.py bridge/codex2opencode/__main__.py bridge/codex2opencode/version.py bridge/codex2opencode/cli.py tests/test_cli_smoke.py tests/test_package_metadata.py
git commit -m "chore: bootstrap codex2opencode package"
```

## Task 2: Implement Core Paths, Threading, Errors, Locking, State Models

**Files:**
- Create: `bridge/codex2opencode/errors.py`
- Create: `bridge/codex2opencode/models.py`
- Create: `bridge/codex2opencode/paths.py`
- Create: `bridge/codex2opencode/threading.py`
- Create: `bridge/codex2opencode/locking.py`
- Create: `bridge/codex2opencode/logging_utils.py`
- Create: `bridge/codex2opencode/state.py`
- Test: `tests/test_paths.py`
- Test: `tests/test_threading.py`
- Test: `tests/test_locking.py`
- Test: `tests/test_state.py`

- [ ] **Step 1: Write failing tests for path layout and env overrides**

```python
class PathsTest(unittest.TestCase):
    def test_thread_file_path_uses_codex_root(self) -> None:
        with mock.patch.dict(os.environ, {"HOME": "/tmp/c2o-home"}, clear=False):
            from codex2opencode.paths import thread_file_path

            path = thread_file_path("abc123")

        self.assertIn("codex2opencode", str(path))
        self.assertEqual(path.name, "abc123.json")

    def test_bridge_root_honors_override_env_var(self) -> None:
        with mock.patch.dict(os.environ, {"CODEX2OPENCODE_HOME": "/tmp/c2o-root"}, clear=False):
            from codex2opencode.paths import bridge_root

            self.assertEqual(str(bridge_root()), "/tmp/c2o-root")
```

- [ ] **Step 2: Write failing tests for thread key stability, locking, and state round-trip**

```python
class ThreadKeyTest(unittest.TestCase):
    def test_thread_key_is_stable_for_same_workspace_and_name(self) -> None:
        from codex2opencode.threading import make_thread_key

        self.assertEqual(make_thread_key("/tmp/project", None), make_thread_key("/tmp/project", None))
```

```python
class LockingTest(unittest.TestCase):
    def test_second_lock_attempt_fails(self) -> None:
        from codex2opencode.locking import LockConflictError, acquire_thread_lock

        with tempfile.TemporaryDirectory() as temp_dir:
            lock_path = Path(temp_dir) / "thread.lock"
            with acquire_thread_lock(lock_path):
                with self.assertRaises(LockConflictError):
                    with acquire_thread_lock(lock_path):
                        pass
```

```python
class StatePersistenceTest(unittest.TestCase):
    def test_save_and_load_thread_state(self) -> None:
        from codex2opencode.models import ThreadState
        from codex2opencode.state import load_thread_state, save_thread_state
```

- [ ] **Step 3: Run the core tests to verify they fail**

Run: `PYTHONPATH=bridge python3 -m unittest tests.test_paths tests.test_threading tests.test_locking tests.test_state -v`
Expected: FAIL with missing modules and classes.

- [ ] **Step 4: Implement errors, dataclasses, and helpers**

```python
EXIT_OK = 0
EXIT_OPENCODE_ERROR = 1
EXIT_TIMEOUT = 2
EXIT_LOCK_CONFLICT = 3
EXIT_INVALID_ARGS = 4
EXIT_STATE_ERROR = 5
EXIT_STREAM_ERROR = 6
EXIT_SESSION_ERROR = 7


class BridgeError(Exception):
    exit_code = EXIT_OPENCODE_ERROR
```

```python
@dataclass(slots=True)
class ThreadState:
    thread_key: str
    workspace_root: str
    thread_name: str | None
    opencode_session_id: str | None
    opencode_title: str | None
    created_at: str
    last_used_at: str
    last_status: str
    last_run_mode: str | None
    bridge_version: str
    opencode_version: str | None
    last_error: str | None
    message_count: int
    last_exported_at: str | None
```

```python
def bridge_root() -> Path:
    override = os.environ.get("CODEX2OPENCODE_HOME")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".codex" / "codex2opencode"
```

- [ ] **Step 5: Implement atomic persistence and JSONL logging**

```python
def save_thread_state(path: Path, state: ThreadState) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(".tmp")
    temp_path.write_text(json.dumps(state.to_dict(), indent=2, sort_keys=True), encoding="utf-8")
    temp_path.replace(path)
```

```python
def append_bridge_log(payload: dict[str, object]) -> None:
    log_path = logs_dir() / "bridge.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")
```

- [ ] **Step 6: Re-run the core tests**

Run: `PYTHONPATH=bridge python3 -m unittest tests.test_paths tests.test_threading tests.test_locking tests.test_state -v`
Expected: PASS

- [ ] **Step 7: Commit the core foundation slice**

```bash
git add bridge/codex2opencode/errors.py bridge/codex2opencode/models.py bridge/codex2opencode/paths.py bridge/codex2opencode/threading.py bridge/codex2opencode/locking.py bridge/codex2opencode/logging_utils.py bridge/codex2opencode/state.py tests/test_paths.py tests/test_threading.py tests/test_locking.py tests/test_state.py
git commit -m "feat: add bridge state and locking foundation"
```

## Task 3: Implement JSONL Event Stream Parsing

**Files:**
- Create: `bridge/codex2opencode/event_stream.py`
- Test: `tests/test_event_stream.py`

- [ ] **Step 1: Write failing parser tests for text accumulation and session capture**

```python
class EventStreamTest(unittest.TestCase):
    def test_collects_text_and_session_id(self) -> None:
        from codex2opencode.event_stream import parse_event_lines

        lines = [
            '{"type":"step_start","sessionID":"ses_123","part":{"type":"step-start"}}\n',
            '{"type":"text","sessionID":"ses_123","part":{"type":"text","text":"Hello"}}\n',
            '{"type":"text","sessionID":"ses_123","part":{"type":"text","text":" world"}}\n',
        ]

        summary = parse_event_lines(lines)

        self.assertEqual(summary.session_id, "ses_123")
        self.assertEqual(summary.text_output, "Hello world")
```

- [ ] **Step 2: Write failing tests for malformed lines and missing session IDs**

```python
    def test_records_malformed_lines(self) -> None:
        summary = parse_event_lines(['not-json\n'])
        self.assertEqual(summary.malformed_lines, 1)

    def test_missing_session_id_is_detectable(self) -> None:
        summary = parse_event_lines(['{"type":"text","part":{"type":"text","text":"ok"}}\n'])
        self.assertIsNone(summary.session_id)
```

- [ ] **Step 3: Run the parser tests to verify they fail**

Run: `PYTHONPATH=bridge python3 -m unittest tests.test_event_stream -v`
Expected: FAIL with missing parser module.

- [ ] **Step 4: Implement the parser summary model and parser**

```python
@dataclass(slots=True)
class StreamSummary:
    session_id: str | None
    text_output: str
    malformed_lines: int
    event_counts: dict[str, int]
```

```python
def parse_event_lines(lines: Iterable[str]) -> StreamSummary:
    session_id = None
    text_parts: list[str] = []
    malformed_lines = 0
    event_counts: dict[str, int] = {}

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            malformed_lines += 1
            continue

        event_type = str(event.get("type", "unknown"))
        event_counts[event_type] = event_counts.get(event_type, 0) + 1
        session_id = session_id or event.get("sessionID")
        part = event.get("part") or {}
        if event_type == "text" and isinstance(part, dict):
            text = part.get("text")
            if isinstance(text, str):
                text_parts.append(text)

    return StreamSummary(session_id=session_id, text_output="".join(text_parts), malformed_lines=malformed_lines, event_counts=event_counts)
```

- [ ] **Step 5: Add a streaming iterator helper for real subprocess stdout**

```python
def iter_stream_events(handle: TextIO) -> Iterator[str]:
    for line in handle:
        yield line
```

- [ ] **Step 6: Re-run the parser tests**

Run: `PYTHONPATH=bridge python3 -m unittest tests.test_event_stream -v`
Expected: PASS

- [ ] **Step 7: Commit the parser slice**

```bash
git add bridge/codex2opencode/event_stream.py tests/test_event_stream.py
git commit -m "feat: add opencode event stream parser"
```

## Task 4: Implement the Opencode CLI Adapter

**Files:**
- Create: `bridge/codex2opencode/opencode_cli.py`
- Test: `tests/test_opencode_cli_mock.py`

- [ ] **Step 1: Write failing tests for command construction**

```python
class OpencodeCliAdapterTest(unittest.TestCase):
    def test_build_run_command_for_new_prompt(self) -> None:
        from codex2opencode.opencode_cli import build_run_command

        cmd = build_run_command(prompt="hello", cwd="/tmp/project", session_id=None, fork=False, title=None, opencode_bin="opencode")

        self.assertEqual(cmd[:2], ["opencode", "run"])
        self.assertIn("--format", cmd)
        self.assertIn("json", cmd)
        self.assertIn("--dir", cmd)
```

- [ ] **Step 2: Write failing tests for continue, fork, version, and export helpers**

```python
    def test_build_run_command_for_forked_session(self) -> None:
        cmd = build_run_command(prompt="fork", cwd="/tmp/project", session_id="ses_123", fork=True, title="Forked", opencode_bin="opencode")
        self.assertIn("--session", cmd)
        self.assertIn("--fork", cmd)
        self.assertIn("--title", cmd)
```

```python
    def test_read_opencode_version_returns_none_when_missing(self) -> None:
        from codex2opencode.opencode_cli import read_opencode_version
        self.assertIsNone(read_opencode_version("/missing/opencode"))
```

- [ ] **Step 3: Run the adapter tests to verify they fail**

Run: `PYTHONPATH=bridge python3 -m unittest tests.test_opencode_cli_mock -v`
Expected: FAIL with missing adapter module.

- [ ] **Step 4: Implement command builders and subprocess wrappers**

```python
def build_run_command(prompt: str, cwd: str, session_id: str | None, fork: bool, title: str | None, opencode_bin: str = "opencode") -> list[str]:
    command = [opencode_bin, "run", prompt, "--format", "json", "--dir", cwd]
    if session_id:
        command.extend(["--session", session_id])
    if fork:
        command.append("--fork")
    if title:
        command.extend(["--title", title])
    return command
```

```python
def build_export_command(session_id: str, opencode_bin: str = "opencode") -> list[str]:
    return [opencode_bin, "export", session_id]
```

```python
def build_delete_session_command(session_id: str, opencode_bin: str = "opencode") -> list[str]:
    return [opencode_bin, "session", "delete", session_id]
```

- [ ] **Step 5: Implement wrappers for `--version`, `debug paths`, and `debug config`**

```python
def read_opencode_version(opencode_bin: str = "opencode") -> str | None:
    ...

def read_debug_paths(opencode_bin: str = "opencode") -> str | None:
    ...

def read_debug_config(opencode_bin: str = "opencode") -> dict[str, object] | None:
    ...
```

- [ ] **Step 6: Re-run the adapter tests**

Run: `PYTHONPATH=bridge python3 -m unittest tests.test_opencode_cli_mock -v`
Expected: PASS

- [ ] **Step 7: Commit the adapter slice**

```bash
git add bridge/codex2opencode/opencode_cli.py tests/test_opencode_cli_mock.py
git commit -m "feat: add opencode cli adapter"
```

## Task 5: Implement ask Flow With Fake CLI Integration

**Files:**
- Modify: `bridge/codex2opencode/cli.py`
- Test: `tests/test_ask_flow_mock.py`
- Test: `tests/test_recovery.py`

- [ ] **Step 1: Write the failing ask integration test for fresh session creation**

```python
class AskFlowTest(unittest.TestCase):
    def test_ask_creates_thread_and_returns_success(self) -> None:
        from codex2opencode.cli import main
        from codex2opencode.threading import make_thread_key
```

Use a fake `opencode` script that:

```python
sys.stdout.write('{"type":"step_start","sessionID":"ses_new","part":{"type":"step-start"}}\\n')
sys.stdout.write('{"type":"text","sessionID":"ses_new","part":{"type":"text","text":"echo:hello"}}\\n')
```

and a fake export result:

```json
{"info":{"id":"ses_new","title":"hello","version":"1.3.3"},"messages":[]}
```

- [ ] **Step 2: Write failing tests for resume, `--new`, fork, duration recording, and cwd propagation**

```python
    def test_second_ask_resumes_existing_session(self) -> None: ...
    def test_new_flag_forces_fresh_session(self) -> None: ...
    def test_fork_rewrites_thread_to_new_session(self) -> None: ...
    def test_ask_records_nonzero_duration_in_run_artifact(self) -> None: ...
    def test_workspace_is_used_as_opencode_working_directory(self) -> None: ...
```

- [ ] **Step 3: Write failing recovery tests for corrupted state replacement and orphaned sessions**

```python
class RecoveryTest(unittest.TestCase):
    def test_corrupted_thread_state_is_replaced_on_next_ask(self) -> None: ...

    def test_missing_export_after_run_raises_session_error(self) -> None: ...
```

- [ ] **Step 4: Run the integration tests to verify they fail**

Run: `PYTHONPATH=bridge python3 -m unittest tests.test_ask_flow_mock tests.test_recovery -v`
Expected: FAIL because `ask` flow is still stubbed.

- [ ] **Step 5: Implement parser-backed `ask` in `cli.py`**

```python
def _handle_ask(args: argparse.Namespace) -> int:
    workspace_root, thread_key = _thread_key(args.workspace, args.thread)
    state_path = thread_file_path(thread_key)
    lock_path = thread_lock_path(thread_key)
    opencode_bin = os.environ.get("CODEX2OPENCODE_OPENCODE_BIN", "opencode")

    with acquire_thread_lock(lock_path):
        prior_state = None if args.new else _read_optional_thread_state(state_path)
        session_id = None if args.new else (prior_state.opencode_session_id if prior_state else None)
        if args.fork and not session_id:
            raise InvalidArgumentsError("--fork requires an existing thread session")

        completed = run_opencode_command(
            build_run_command(
                prompt=args.prompt,
                cwd=workspace_root,
                session_id=session_id,
                fork=args.fork,
                title=args.title,
                opencode_bin=opencode_bin,
            ),
            timeout_seconds=args.timeout,
        )
        summary = parse_event_lines(completed.stdout.splitlines(keepends=True))
        if summary.session_id is None:
            raise EventStreamError("Opencode stream did not include a sessionID")

        export_payload = export_session(summary.session_id, opencode_bin=opencode_bin)
        state = ThreadState(...)
        save_thread_state(state_path, state)
        save_run_record(...)
        sys.stdout.write(summary.text_output)
        return EXIT_OK
```

- [ ] **Step 6: Re-run the integration tests**

Run: `PYTHONPATH=bridge python3 -m unittest tests.test_ask_flow_mock tests.test_recovery -v`
Expected: PASS

- [ ] **Step 7: Commit the ask-flow slice**

```bash
git add bridge/codex2opencode/cli.py tests/test_ask_flow_mock.py tests/test_recovery.py
git commit -m "feat: implement ask flow with session verification"
```

## Task 6: Implement status, forget, gc, and doctor

**Files:**
- Modify: `bridge/codex2opencode/cli.py`
- Test: `tests/test_admin_commands.py`
- Test: `tests/test_concurrency.py`

- [ ] **Step 1: Write failing tests for `status`, `doctor`, `forget`, and `gc`**

```python
class AdminCommandsTest(unittest.TestCase):
    def test_doctor_reports_ok_when_opencode_is_available(self) -> None: ...
    def test_doctor_returns_nonzero_when_opencode_is_unavailable(self) -> None: ...
    def test_doctor_reports_orphaned_thread_state(self) -> None: ...
    def test_status_command_on_missing_thread_returns_nonzero(self) -> None: ...
    def test_forget_command_removes_thread_file_and_deletes_session(self) -> None: ...
    def test_gc_removes_old_thread_files(self) -> None: ...
    def test_gc_skips_locked_threads(self) -> None: ...
```

- [ ] **Step 2: Write failing concurrency test for same-thread lock contention**

```python
class ConcurrencyTest(unittest.TestCase):
    def test_same_thread_lock_contention(self) -> None:
        from codex2opencode.cli import main
```

Use a slow fake `opencode` script that sleeps before emitting JSONL.

- [ ] **Step 3: Run the admin and concurrency tests to verify they fail**

Run: `PYTHONPATH=bridge python3 -m unittest tests.test_admin_commands tests.test_concurrency -v`
Expected: FAIL with missing handlers and doctor payload fields.

- [ ] **Step 4: Implement `status`**

```python
def _handle_status(args: argparse.Namespace) -> int:
    _, thread_key = _thread_key(args.workspace, args.thread)
    state = load_thread_state(thread_file_path(thread_key))
    sys.stdout.write(json.dumps(state.to_dict(), indent=2, sort_keys=True) + "\n")
    return EXIT_OK
```

- [ ] **Step 5: Implement `forget`, `gc`, and `doctor`**

```python
def _handle_forget(args: argparse.Namespace) -> int:
    state = _read_optional_thread_state(state_path)
    if state and state.opencode_session_id:
        delete_session(...)
    state_path.unlink(missing_ok=True)
    lock_path.unlink(missing_ok=True)
```

```python
def _handle_doctor(args: argparse.Namespace) -> int:
    payload = {
        "ok": ...,
        "bridge_version": __version__,
        "workspace_root": workspace_root,
        "bridge_root": {...},
        "opencode": {...},
        "opencode_debug": {...},
        "thread_state": {...},
    }
```

- [ ] **Step 6: Re-run the admin and concurrency tests**

Run: `PYTHONPATH=bridge python3 -m unittest tests.test_admin_commands tests.test_concurrency -v`
Expected: PASS

- [ ] **Step 7: Commit the admin-command slice**

```bash
git add bridge/codex2opencode/cli.py tests/test_admin_commands.py tests/test_concurrency.py
git commit -m "feat: add admin commands and diagnostics"
```

## Task 7: Write Docs And Thin Skill

**Files:**
- Create: `skills/codex-to-opencode/SKILL.md`
- Create: `README.md`
- Create: `CONTRIBUTING.md`
- Create: `AGENTS.md`
- Create: `ARCHITECTURE.md`
- Create: `DEVELOPMENT.md`
- Test: `tests/test_skill_docs.py`

- [ ] **Step 1: Write the failing skill-doc presence test**

```python
class SkillDocsTest(unittest.TestCase):
    def test_skill_file_exists(self) -> None:
        self.assertTrue(Path("skills/codex-to-opencode/SKILL.md").exists())
```

- [ ] **Step 2: Run the docs smoke test to verify it fails**

Run: `PYTHONPATH=bridge python3 -m unittest tests.test_skill_docs -v`
Expected: FAIL because the skill file does not exist.

- [ ] **Step 3: Write the thin skill**

```markdown
## Rules
- Keep this skill thin.
- Do not parse Opencode JSONL in the skill.
- Do not manage session files in the skill.
- Let `codex2opencode` own state, locking, timeouts, and error translation.
```

Commands to document:

```bash
codex2opencode ask --prompt "<USER_PROMPT>" --workspace "$PWD"
codex2opencode ask --prompt "<USER_PROMPT>" --workspace "$PWD" --thread "<THREAD_NAME>"
codex2opencode ask --prompt "<USER_PROMPT>" --workspace "$PWD" --new
codex2opencode ask --prompt "<USER_PROMPT>" --workspace "$PWD" --fork
codex2opencode status --workspace "$PWD"
codex2opencode forget --workspace "$PWD"
codex2opencode gc --max-age-days 7
codex2opencode doctor --workspace "$PWD"
```

- [ ] **Step 4: Write the five top-level docs**

Key inclusions:

- README: install, usage, threading, `--fork`, `--title`, doctor, troubleshooting, trigger guidance, fresh-session warning
- CONTRIBUTING: tests, real smoke gating, `.venv-release`, Trusted Publishing, fork checklist
- AGENTS: invariants, repo map, commands, no skill hot-reload assumption
- ARCHITECTURE: main flow, stream parser, state, error model, doctor behavior
- DEVELOPMENT: setup, test matrix, real Opencode smokes, packaging commands

- [ ] **Step 5: Re-run the docs smoke test**

Run: `PYTHONPATH=bridge python3 -m unittest tests.test_skill_docs -v`
Expected: PASS

- [ ] **Step 6: Commit the docs slice**

```bash
git add skills/codex-to-opencode/SKILL.md README.md CONTRIBUTING.md AGENTS.md ARCHITECTURE.md DEVELOPMENT.md tests/test_skill_docs.py
git commit -m "docs: add codex2opencode docs and skill"
```

## Task 8: Add Real Smoke Tests, CI, Release Workflow, And Final Verification

**Files:**
- Create: `tests/test_real_opencode_cli.py`
- Create: `.github/workflows/test.yml`
- Create: `.github/workflows/release.yml`

- [ ] **Step 1: Write the failing opt-in real smoke tests**

```python
@skipUnless(shutil.which("opencode"), "opencode CLI missing")
class RealOpencodeCliTest(unittest.TestCase):
    def test_real_opencode_roundtrip_smoke(self) -> None:
        if os.environ.get("CODEX2OPENCODE_RUN_REAL") != "1":
            self.skipTest("set CODEX2OPENCODE_RUN_REAL=1 to enable real Opencode integration")
```

Required real tests:

- fresh ask smoke
- resume smoke
- fork smoke

- [ ] **Step 2: Write the GitHub Actions workflows**

`test.yml` should:

- run on push to `main` and pull requests
- run unit tests on Python 3.11, 3.12, and 3.13
- run packaging build and `twine check`

`release.yml` should:

- run on `v*` tag pushes
- build sdist and wheel
- upload artifacts
- publish to PyPI with Trusted Publishing

- [ ] **Step 3: Run the full local unit suite**

Run: `PYTHONPATH=bridge python3 -m unittest discover -s tests -p 'test_*.py' -v`
Expected: PASS except real tests skipped unless enabled.

- [ ] **Step 4: Run packaging verification**

Run: `python3 -m venv .venv-release`
Run: `. .venv-release/bin/activate`
Run: `python3 -m pip install build twine`
Run: `.venv-release/bin/python -m build`
Run: `.venv-release/bin/python -m twine check dist/*`
Expected: PASS

- [ ] **Step 5: Run direct CLI smoke commands**

Run: `PYTHONPATH=bridge python3 -m codex2opencode ask --prompt "Reply with ok only" --workspace "$PWD" --new`
Expected: PASS with a short text response.

Run: `PYTHONPATH=bridge python3 -m codex2opencode doctor --workspace "$PWD"`
Expected: PASS with JSON output.

- [ ] **Step 6: Run opt-in real integration tests if local auth/config is available**

Run: `PYTHONPATH=bridge CODEX2OPENCODE_RUN_REAL=1 python3 -m unittest tests.test_real_opencode_cli -v`
Expected: PASS when local Opencode auth and config are valid.

- [ ] **Step 7: Run a fresh-session skill smoke**

Run: `codex exec -C "$PWD" --dangerously-bypass-approvals-and-sandbox "Use the codex-to-opencode skill. Ask Opencode: reply with ok only."`
Expected: PASS in a fresh session created after skill installation.

Fallback if `codex exec` is unavailable:

- start a fresh Codex session manually after installing the skill
- issue an explicit trigger such as `Use the codex-to-opencode skill. Ask Opencode: reply with ok only.`
- confirm the reply routes through the bridge rather than failing skill discovery

- [ ] **Step 8: Request a code review before any release tag**

Use: `@superpowers:requesting-code-review`

Focus review on:

- JSONL event parsing correctness
- session verification and orphan handling
- fork semantics
- doctor payload quality
- doc and release completeness

- [ ] **Step 9: Commit CI and release assets**

```bash
git add tests/test_real_opencode_cli.py .github/workflows/test.yml .github/workflows/release.yml
git commit -m "ci: add test and release workflows"
```

- [ ] **Step 10: Prepare release handoff**

Use: `@superpowers:verification-before-completion`

Confirm:

- unit suite passing
- packaging passing
- direct CLI smoke passing
- real smokes run or explicitly skipped with reason
- docs present
- release workflow ready

## Execution Notes

- Follow TDD strictly. Do not implement runtime files before the relevant failing tests exist.
- Keep the bridge stdlib-only.
- Preserve the narrow v1 public surface: no `history`, no `--model`, no `--agent`.
- Treat Opencode `sessionID` as opaque.
- Keep the skill thin even if it is tempting to move branch logic into `SKILL.md`.
- Do not depend on Opencode internal storage files or databases.
- Update docs in the same slice when user-visible behavior changes.

## Recommended Execution Order

1. Task 1
2. Task 2
3. Task 3
4. Task 4
5. Task 5
6. Task 6
7. Task 7
8. Task 8
