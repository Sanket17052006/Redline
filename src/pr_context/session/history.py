"""Session persistence for chat conversations."""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import platformdirs

from pr_context.utils.paths import migrate_legacy_app_data


class SessionManager:
    """Save, load, list, and delete chat sessions on disk."""

    def __init__(self) -> None:
        self.session_dir = Path(platformdirs.user_data_dir("redline")) / "sessions"
        legacy_session_dir = (
            Path(platformdirs.user_data_dir("pr-context-agent")) / "sessions"
        )
        self.session_dir.mkdir(parents=True, exist_ok=True)
        migrate_legacy_app_data(self.session_dir, legacy_session_dir)

    def _path(self, session_id: str) -> Path:
        safe = re.sub(r"[^\w\-]", "_", session_id)
        return self.session_dir / f"{safe}.json"

    def save(
        self,
        session_id: str,
        messages: list[dict[str, Any]],
        provider: str | None = None,
    ) -> None:
        """Persist a session. Preserves the original creation time."""
        path = self._path(session_id)
        created = datetime.now().isoformat(timespec="microseconds")
        if path.exists():
            try:
                created = json.loads(path.read_text()).get("created", created)
            except json.JSONDecodeError:
                pass

        data = {
            "session_id": session_id,
            "provider": provider,
            "created": created,
            "updated": datetime.now().isoformat(timespec="microseconds"),
            "message_count": len(messages),
            "messages": messages,
        }
        path.write_text(json.dumps(data, indent=2, default=str))

    def load(self, session_id: str) -> list[dict[str, Any]] | None:
        """Load a session's messages, or None if it does not exist."""
        meta = self.load_meta(session_id)
        return None if meta is None else meta.get("messages", [])

    def load_meta(self, session_id: str) -> dict[str, Any] | None:
        """Load a session's full JSON record, or None if it does not exist."""
        path = self._path(session_id)
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text())
        except json.JSONDecodeError:
            return None

    def list_sessions(self) -> list[dict[str, Any]]:
        """Return metadata for all saved sessions, newest first."""
        sessions: list[dict[str, Any]] = []
        for path in sorted(self.session_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text())
            except json.JSONDecodeError:
                continue
            messages = data.get("messages", [])
            last_prompt = ""
            for message in reversed(messages):
                if message.get("role") == "user":
                    content = message.get("content", "")
                    if isinstance(content, str):
                        last_prompt = content
                        break
            sessions.append(
                {
                    "session_id": data.get("session_id", path.stem),
                    "created": data.get("created", ""),
                    "updated": data.get("updated", ""),
                    "message_count": data.get("message_count", len(messages)),
                    "last_prompt": (last_prompt[:60] + "…")
                        if len(last_prompt) > 60 else last_prompt,
                }
            )
        sessions.sort(key=lambda s: s.get("updated", ""), reverse=True)
        return sessions

    def exists(self, session_id: str) -> bool:
        """Return True if the session exists on disk."""
        return self._path(session_id).exists()

    def delete(self, session_id: str) -> bool:
        """Delete a session. Returns True if a file was removed."""
        path = self._path(session_id)
        if path.exists():
            path.unlink()
            return True
        return False

    def clear(self) -> int:
        """Delete all sessions. Returns the number of files removed."""
        removed = 0
        for path in self.session_dir.glob("*.json"):
            path.unlink()
            removed += 1
        return removed