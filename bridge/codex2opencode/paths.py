from __future__ import annotations

import os
from pathlib import Path


def bridge_root() -> Path:
    override = os.environ.get("CODEX2OPENCODE_HOME")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".codex" / "codex2opencode"


def threads_dir() -> Path:
    return bridge_root() / "threads"


def runs_dir() -> Path:
    return bridge_root() / "runs"


def logs_dir() -> Path:
    return bridge_root() / "logs"


def thread_file_path(thread_key: str) -> Path:
    return threads_dir() / f"{thread_key}.json"


def lock_file_path(thread_key: str) -> Path:
    return threads_dir() / f"{thread_key}.lock"
