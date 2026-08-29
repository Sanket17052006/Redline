"""App data directory helpers, including one-time legacy migration."""

import shutil
from pathlib import Path


def migrate_legacy_app_data(new_dir: Path, legacy_dir: Path) -> bool:
    """Copy legacy app data into ``new_dir`` once; return True if data moved.

    Runs only when the new location is empty, so a normal upgrade from the
    earlier app identifier keeps existing config, history, and sessions
    instead of silently stranding them. Leaving the legacy directory in place
    keeps the migration safe to repeat.
    """
    if not legacy_dir.is_dir():
        return False
    if legacy_dir.resolve() == new_dir.resolve():
        return False
    if new_dir.is_dir() and any(new_dir.iterdir()):
        return False
    new_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(legacy_dir, new_dir, dirs_exist_ok=True)
    return True