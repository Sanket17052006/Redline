"""App data directory helpers, including one-time legacy migration."""

import os
import shutil
from pathlib import Path


def migrate_legacy_app_data(new_dir: Path, legacy_dir: Path) -> bool:
    """Copy legacy app data into ``new_dir`` once; return True if data moved.

    Runs only when the new location is empty, so a normal upgrade from the
    earlier app identifier keeps existing config, history, and sessions
    instead of silently stranding them.

    The copy goes to a sibling staging directory and is moved into place with
    an atomic ``os.replace``, so an interrupted or failed copy leaves the
    destination untouched and a later retry still works from the intact legacy
    source. The legacy directory is deliberately left in place.
    """
    if not legacy_dir.is_dir():
        return False
    if legacy_dir.resolve() == new_dir.resolve():
        return False
    if new_dir.exists():
        if any(new_dir.iterdir()):
            return False
        new_dir.rmdir()
    staging = new_dir.with_name(f".{new_dir.name}.migrating-{os.getpid()}")
    for stale in new_dir.parent.glob(f".{new_dir.name}.migrating-*"):
        shutil.rmtree(stale, ignore_errors=True)
    try:
        shutil.copytree(legacy_dir, staging, dirs_exist_ok=True)
        os.replace(staging, new_dir)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return True