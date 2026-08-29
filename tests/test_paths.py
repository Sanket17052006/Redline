"""Tests for one-time legacy app-data migration (rebrand redline <-> pr-context-agent)."""

import json

from pr_context.session.history import SessionManager
from pr_context.utils.config import ConfigManager
from pr_context.utils.history import HistoryManager
from pr_context.utils.paths import migrate_legacy_app_data


class TestMigrateLegacyAppData:
    def test_copies_and_returns_true_once(self, tmp_path):
        legacy = tmp_path / "legacy"
        new = tmp_path / "new"
        legacy.mkdir()
        (legacy / "config.json").write_text('{"repo": "x"}')

        assert migrate_legacy_app_data(new, legacy) is True
        assert (new / "config.json").read_text() == '{"repo": "x"}'
        assert legacy.exists()
        assert migrate_legacy_app_data(new, legacy) is False

    def test_overwrites_stale_staging(self, tmp_path):
        legacy = tmp_path / "legacy"
        new = tmp_path / "new"
        legacy.mkdir()
        (legacy / "config.json").write_text('{"repo": "x"}')
        (tmp_path / ".new.migrating-999").mkdir()
        (tmp_path / ".new.migrating-999" / "junk").write_text("junk")

        assert migrate_legacy_app_data(new, legacy) is True
        assert (new / "config.json").read_text() == '{"repo": "x"}'
        assert not (tmp_path / ".new.migrating-999").exists()

    def test_skips_when_new_dir_has_data(self, tmp_path):
        legacy = tmp_path / "legacy"
        new = tmp_path / "new"
        legacy.mkdir()
        new.mkdir()
        (legacy / "config.json").write_text("{}")
        (new / "config.json").write_text('{"repo": "keep"}')

        assert migrate_legacy_app_data(new, legacy) is False
        assert (new / "config.json").read_text() == '{"repo": "keep"}'

    def test_noop_when_dirs_are_identical(self, tmp_path):
        assert migrate_legacy_app_data(tmp_path, tmp_path) is False

    def test_noop_when_legacy_missing(self, tmp_path):
        assert migrate_legacy_app_data(tmp_path / "new", tmp_path / "ghost") is False


class TestConfigManagerMigration:
    def test_loads_legacy_config(self, tmp_path, monkeypatch):
        legacy = tmp_path / "config-legacy"
        new = tmp_path / "config-redline"
        legacy.mkdir()
        (legacy / "config.json").write_text(json.dumps({"repo": "acme/demo"}))

        def fake_user_config_dir(appname, *a, **k):
            if appname == "pr-context-agent":
                return str(legacy)
            return str(new)

        monkeypatch.setattr("platformdirs.user_config_dir", fake_user_config_dir)

        mgr = ConfigManager()
        assert mgr.get("repo") == "acme/demo"
        assert (new / "config.json").exists()


class TestSessionManagerMigration:
    def test_loads_legacy_session(self, tmp_path, monkeypatch):
        legacy_data = tmp_path / "data-legacy"
        new_data = tmp_path / "data-redline"
        legacy_sessions = legacy_data / "sessions"
        legacy_sessions.mkdir(parents=True)
        (legacy_sessions / "sess-1.json").write_text(
            json.dumps(
                {
                    "session_id": "sess-1",
                    "created": "2026-08-01",
                    "updated": "2026-08-01",
                    "messages": [{"role": "user", "content": "hi"}],
                }
            )
        )

        def fake_user_data_dir(appname, *a, **k):
            if appname == "pr-context-agent":
                return str(legacy_data)
            return str(new_data)

        monkeypatch.setattr("platformdirs.user_data_dir", fake_user_data_dir)

        mgr = SessionManager()
        assert mgr.exists("sess-1")
        assert (new_data / "sessions" / "sess-1.json").exists()


class TestHistoryManagerMigration:
    def test_loads_legacy_history(self, tmp_path, monkeypatch):
        legacy = tmp_path / "config-legacy"
        new = tmp_path / "config-redline"
        legacy.mkdir()
        (legacy / "history.json").write_text(json.dumps([{"pr_url": "x"}]))

        def fake_user_config_dir(appname, *a, **k):
            if appname == "pr-context-agent":
                return str(legacy)
            return str(new)

        monkeypatch.setattr("platformdirs.user_config_dir", fake_user_config_dir)

        mgr = HistoryManager()
        assert mgr.count() == 1
        assert (new / "history.json").exists()