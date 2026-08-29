"""Configuration manager."""

import json
from pathlib import Path

import platformdirs

from .paths import migrate_legacy_app_data


class ConfigManager:
    """Manage configuration files."""

    def __init__(self):
        self.config_dir = Path(platformdirs.user_config_dir("redline"))
        self.config_file = self.config_dir / "config.json"
        self._ensure_dir()
        migrate_legacy_app_data(
            self.config_dir,
            Path(platformdirs.user_config_dir("pr-context-agent")),
        )

    def _ensure_dir(self):
        """Ensure config directory exists."""
        self.config_dir.mkdir(parents=True, exist_ok=True)

    def get(self, key: str) -> str | None:
        """Get config value."""
        config = self._load()
        return config.get(key)

    def set(self, key: str, value: str):
        """Set config value."""
        config = self._load()
        config[key] = value
        self._save(config)

    def list_all(self) -> dict:
        """List all config values."""
        return self._load()

    def _load(self) -> dict:
        """Load config from file."""
        if not self.config_file.exists():
            return {}
        return json.loads(self.config_file.read_text())

    def _save(self, config: dict):
        """Save config to file."""
        self.config_file.write_text(json.dumps(config, indent=2))
