"""History manager."""

import json
from datetime import datetime
from pathlib import Path

import platformdirs

from .paths import migrate_legacy_app_data


class HistoryManager:
    """Manage analysis history."""

    def __init__(self):
        self.config_dir = Path(platformdirs.user_config_dir("redline"))
        self.history_file = self.config_dir / "history.json"
        self._ensure_dir()
        migrate_legacy_app_data(
            self.config_dir,
            Path(platformdirs.user_config_dir("pr-context-agent")),
        )

    def _ensure_dir(self):
        """Ensure config directory exists."""
        self.config_dir.mkdir(parents=True, exist_ok=True)

    def add(self, item: dict):
        """Add item to history."""
        history = self._load()
        item["timestamp"] = datetime.now().isoformat()
        history.insert(0, item)  # Add to beginning
        # Keep only last 100 items
        if len(history) > 100:
            history = history[:100]
        self._save(history)

    def get(self, limit: int = 10) -> list[dict]:
        """Get history items."""
        history = self._load()
        return history[:limit]

    def count(self) -> int:
        """Get history count."""
        return len(self._load())

    def _load(self) -> list[dict]:
        """Load history from file."""
        if not self.history_file.exists():
            return []
        return json.loads(self.history_file.read_text())

    def _save(self, history: list[dict]):
        """Save history to file."""
        self.history_file.write_text(json.dumps(history, indent=2))
