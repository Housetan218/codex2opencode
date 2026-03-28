from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

from .errors import (
    EXIT_OK,
    BridgeError,
    InvalidArgsError,
    SessionError,
    StreamError,
    TimeoutError,
)
from .event_stream import parse_event_lines
from .locking import acquire_thread_lock
from .logging_utils import append_bridge_log, utc_now_iso
from .models import ThreadState
from .opencode_cli import (
    build_export_command,
    build_run_command,
    read_opencode_version,
)
from .paths import lock_file_path, runs_dir, thread_file_path
from .state import load_thread_state, save_thread_state
from .threading import make_thread_key, resolve_workspace_root
from .version import __version__


DEFAULT_TIMEOUT_SECONDS = 300


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="codex2opencode")
    subparsers = parser.add_subparsers(dest="command", required=True)

    ask = subparsers.add_parser("ask")
    ask.add_argument("--prompt", required=True)
    ask.add_argument("--workspace")
    ask.add_argument("--thread")
    ask.add_argument("--new", action="store_true")
    ask.add_argument("--fork", action="store_true")
    ask.add_argument("--title")
    ask.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS)

    return parser


def _resolve_thread(workspace: str | None, thread_name: str | None) -> tuple[str, str]:
    workspace_root = resolve_workspace_root(workspace or ".")
    return workspace_root, make_thread_key(workspace_root, thread_name)


def _read_optional_thread_state(path: Path) -> ThreadState | None:
    if not path.exists():
        return None
    try:
        return load_thread_state(path)
    except BridgeError:
        path.unlink(missing_ok=True)
        return None


def _write_run_record(
    thread_key: str,
    prompt: str,
    started_at: str,
    duration_ms: int,
    run_mode: str,
    summary_session_id: str | None,
    export_verified: bool,
    text_output: str,
    stderr_text: str,
    event_counts: dict[str, int],
) -> None:
    record = {
        "run_id": uuid.uuid4().hex,
        "thread_key": thread_key,
        "started_at": started_at,
        "ended_at": utc_now_iso(),
        "duration_ms": duration_ms,
        "run_mode": run_mode,
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "session_id": summary_session_id,
        "export_verified": export_verified,
        "stdout_preview": text_output[:200],
        "stderr_preview": stderr_text[:200],
        "event_counts": event_counts,
    }
    run_dir = runs_dir() / thread_key
    run_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{record['ended_at'].replace(':', '-')}-{record['run_id']}.json"
    path = run_dir / filename
    temp_path = path.with_suffix(".tmp")
    temp_path.write_text(json.dumps(record, indent=2, sort_keys=True), encoding="utf-8")
    temp_path.replace(path)


def _run_opencode(command: list[str], timeout_seconds: int, cwd: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            cwd=cwd,
        )
    except FileNotFoundError as exc:
        raise BridgeError(f"Opencode CLI not found: {command[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError(f"Opencode timed out after {timeout_seconds}s") from exc


def _export_session(session_id: str, opencode_bin: str) -> dict[str, object]:
    completed = _run_opencode(build_export_command(session_id, opencode_bin), timeout_seconds=20, cwd=".")
    if completed.returncode != 0:
        message = completed.stderr.strip() or completed.stdout.strip() or f"Session export failed: {session_id}"
        raise SessionError(message)
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise SessionError("Opencode export returned malformed JSON") from exc
    if not isinstance(payload, dict):
        raise SessionError("Opencode export returned invalid payload")
    return payload


def _build_thread_state(
    thread_key: str,
    workspace_root: str,
    thread_name: str | None,
    summary_session_id: str,
    prior_state: ThreadState | None,
    run_mode: str,
    title_override: str | None,
    export_payload: dict[str, object],
    opencode_bin: str,
) -> ThreadState:
    now = utc_now_iso()
    info = export_payload.get("info")
    info_dict = info if isinstance(info, dict) else {}
    messages = export_payload.get("messages")
    message_count = len(messages) if isinstance(messages, list) else 0
    exported_title = info_dict.get("title") if isinstance(info_dict.get("title"), str) else None
    exported_version = info_dict.get("version") if isinstance(info_dict.get("version"), str) else None
    opencode_version = read_opencode_version(opencode_bin) or exported_version

    created_at = now if prior_state is None or run_mode in {"new", "fork"} else prior_state.created_at
    return ThreadState(
        thread_key=thread_key,
        workspace_root=workspace_root,
        thread_name=thread_name,
        opencode_session_id=summary_session_id,
        opencode_title=title_override or exported_title,
        created_at=created_at,
        last_used_at=now,
        last_status="ok",
        last_run_mode=run_mode,
        bridge_version=__version__,
        opencode_version=opencode_version,
        last_error=None,
        message_count=message_count,
        last_exported_at=now,
    )


def _handle_ask(args: argparse.Namespace) -> int:
    if args.new and args.fork:
        raise InvalidArgsError("--new and --fork cannot be combined")

    workspace_root, thread_key = _resolve_thread(args.workspace, args.thread)
    state_path = thread_file_path(thread_key)
    lock_path = lock_file_path(thread_key)
    opencode_bin = os.environ.get("CODEX2OPENCODE_OPENCODE_BIN", "opencode")
    started_at = utc_now_iso()
    monotonic_start = time.monotonic()

    with acquire_thread_lock(lock_path):
        prior_state = None if args.new else _read_optional_thread_state(state_path)
        session_id = None if args.new else (prior_state.opencode_session_id if prior_state else None)
        if args.fork and not session_id:
            raise InvalidArgsError("--fork requires an existing thread session")

        run_mode = "fork" if args.fork else ("new" if args.new or session_id is None else "resume")
        command = build_run_command(
            prompt=args.prompt,
            cwd=workspace_root,
            session_id=session_id,
            fork=args.fork,
            title=args.title,
            opencode_bin=opencode_bin,
        )
        completed = _run_opencode(command, timeout_seconds=args.timeout, cwd=workspace_root)
        if completed.returncode != 0:
            message = completed.stderr.strip() or completed.stdout.strip() or "Opencode run failed"
            raise BridgeError(message)

        summary = parse_event_lines(completed.stdout.splitlines(keepends=True))
        if summary.session_id is None:
            raise StreamError("Opencode stream did not include a sessionID")

        export_payload = _export_session(summary.session_id, opencode_bin)
        state = _build_thread_state(
            thread_key=thread_key,
            workspace_root=workspace_root,
            thread_name=args.thread,
            summary_session_id=summary.session_id,
            prior_state=prior_state,
            run_mode=run_mode,
            title_override=args.title,
            export_payload=export_payload,
            opencode_bin=opencode_bin,
        )
        save_thread_state(state_path, state)
        _write_run_record(
            thread_key=thread_key,
            prompt=args.prompt,
            started_at=started_at,
            duration_ms=max(1, int((time.monotonic() - monotonic_start) * 1000)),
            run_mode=run_mode,
            summary_session_id=summary.session_id,
            export_verified=True,
            text_output=summary.text_output,
            stderr_text=completed.stderr,
            event_counts=summary.event_counts,
        )
        append_bridge_log(
            {
                "action": "ask",
                "thread_key": thread_key,
                "run_mode": run_mode,
                "session_id": summary.session_id,
                "outcome": "success",
            }
        )
        sys.stdout.write(summary.text_output)
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        if args.command == "ask":
            return _handle_ask(args)
        raise InvalidArgsError(f"Unknown command: {args.command}")
    except BridgeError as exc:
        append_bridge_log({"action": "error", "outcome": type(exc).__name__, "message": str(exc)})
        sys.stderr.write(f"{exc}\n")
        return exc.exit_code
