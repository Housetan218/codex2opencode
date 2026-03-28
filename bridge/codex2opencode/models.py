from __future__ import annotations

from dataclasses import dataclass, asdict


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

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "ThreadState":
        return cls(
            thread_key=str(data.get("thread_key", "")),
            workspace_root=str(data.get("workspace_root", "")),
            thread_name=data.get("thread_name"),
            opencode_session_id=data.get("opencode_session_id"),
            opencode_title=data.get("opencode_title"),
            created_at=str(data.get("created_at", "")),
            last_used_at=str(data.get("last_used_at", "")),
            last_status=str(data.get("last_status", "")),
            last_run_mode=data.get("last_run_mode"),
            bridge_version=str(data.get("bridge_version", "")),
            opencode_version=data.get("opencode_version"),
            last_error=data.get("last_error"),
            message_count=int(data.get("message_count", 0)),
            last_exported_at=data.get("last_exported_at"),
        )
