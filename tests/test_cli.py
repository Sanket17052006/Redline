"""Tests for the CLI commands and shared helpers."""

from unittest.mock import patch

import pytest
from click.testing import CliRunner

from pr_context.cli import (
    calculate_risk_score,
    cli,
    generate_recommendations,
    get_risk_level,
    parse_pr_url,
)


class TestParsePrUrl:
    def test_valid(self):
        assert parse_pr_url("https://github.com/acme/demo/pull/42") == ("acme", "demo", 42)

    @pytest.mark.parametrize("url", ["", "not-a-url", "https://gitlab.com/a/b/pull/1",
                                     "https://github.com/a/b/issues/1"])
    def test_invalid(self, url):
        assert parse_pr_url(url) is None


class TestRiskHelpers:
    def test_get_risk_level(self):
        assert get_risk_level(10) == "low"
        assert get_risk_level(30) == "medium"
        assert get_risk_level(60) == "high"

    def test_calculate_risk_score_clamps(self):
        low = calculate_risk_score(
            {"complexity": 1, "code_smells": 0, "potential_bugs": 0},
            {"direct_dependencies": 1, "transitive_dependencies": 0, "affected_files": 1},
            {"change_frequency": 0, "past_bugs": 0},
        )
        assert 0 <= low <= 100
        assert get_risk_level(low) == "low"

        high = calculate_risk_score(
            {"complexity": 10, "code_smells": 20, "potential_bugs": 20},
            {"direct_dependencies": 30, "transitive_dependencies": 40, "affected_files": 50},
            {"change_frequency": 20, "past_bugs": 20},
        )
        assert high == 100
        assert get_risk_level(high) == "high"

    def test_generate_recommendations(self):
        recs = generate_recommendations(
            {"complexity": 9, "code_smells": 8, "potential_bugs": 1},
            {"direct_dependencies": 15},
            {"change_frequency": 12, "past_bugs": 4},
        )
        assert len(recs) >= 4

    def test_generate_recommendations_all_clear(self):
        recs = generate_recommendations(
            {"complexity": 1, "code_smells": 0, "potential_bugs": 0},
            {"direct_dependencies": 1},
            {"change_frequency": 1, "past_bugs": 0},
        )
        assert recs == ["Looks good! No major concerns identified."]


class TestCliCommands:
    def test_group_lists_subcommands(self):
        result = CliRunner().invoke(cli, ["--help"])
        assert result.exit_code == 0
        for command in ["analyze", "chat", "config", "history"]:
            assert command in result.output

    def test_config_set_get_list(self):
        runner = CliRunner()
        assert runner.invoke(cli, ["config", "set", "foo", "bar"]).exit_code == 0
        result = runner.invoke(cli, ["config", "get", "foo"])
        assert "foo = bar" in result.output
        result = runner.invoke(cli, ["config", "list"])
        assert "foo" in result.output

    def test_config_get_missing_key(self):
        result = CliRunner().invoke(cli, ["config", "get", "nope"])
        assert "'nope' not found" in result.output

    def test_history_list_empty(self):
        result = CliRunner().invoke(cli, ["history", "list"])
        assert "No history found" in result.output

    def test_chat_missing_api_key(self):
        result = CliRunner().invoke(
            cli, ["chat"], env={}, catch_exceptions=False
        )
        assert result.exit_code == 1
        assert "Anthropic API key required" in result.output

    def test_chat_list_sessions_empty(self, tmp_path, monkeypatch):
        result = CliRunner().invoke(cli, ["chat", "--list-sessions"])
        assert result.exit_code == 0
        assert "No saved sessions yet" in result.output

    def test_analyze_public_without_token(self):
        with patch("pr_context.cli.GitHubAnalyzer") as gh, \
             patch("pr_context.cli.CodeQualityAnalyzer") as cq, \
             patch("pr_context.cli.BlastRadiusAnalyzer") as br, \
             patch("pr_context.cli.HistoricalAnalyzer") as hist:
            gh.return_value.fetch_pr.return_value = {
                "title": "Demo PR", "author": "sanket", "files": [{"filename": "a.py"}],
            }
            cq.return_value.analyze.return_value = {
                "complexity": 0, "code_smells": 0, "potential_bugs": 0, "issues": [], "score": 90,
            }
            br.return_value.analyze.return_value = {
                "affected_files": 1, "direct_dependencies": 0,
                "transitive_dependencies": 0, "packages": [],
            }
            hist.return_value.analyze.return_value = {
                "change_frequency": 0, "last_changed": "N/A",
                "past_bugs": 0, "main_contributors": [],
            }
            result = CliRunner().invoke(
                cli,
                [
                    "analyze",
                    "https://github.com/acme/demo/pull/42",
                    "--no-interactive",
                ],
                catch_exceptions=False,
            )

        assert result.exit_code == 0
        assert "No GitHub token provided" in result.output
        assert "Demo PR" in result.output

    def test_analyze_invalid_url(self):
        result = CliRunner().invoke(cli, ["analyze", "not-a-url", "--no-interactive"])
        assert result.exit_code == 1
        assert "Invalid PR URL" in result.output

    def test_analyze_records_history(self):
        from pr_context.utils.history import HistoryManager

        with patch("pr_context.cli.GitHubAnalyzer") as gh, \
             patch("pr_context.cli.CodeQualityAnalyzer") as cq, \
             patch("pr_context.cli.BlastRadiusAnalyzer") as br, \
             patch("pr_context.cli.HistoricalAnalyzer") as hist:
            gh.return_value.fetch_pr.return_value = {
                "title": "Demo PR", "author": "sanket", "files": [{"filename": "a.py"}],
            }
            cq.return_value.analyze.return_value = {
                "complexity": 0, "code_smells": 0, "potential_bugs": 0, "issues": [], "score": 90,
            }
            br.return_value.analyze.return_value = {
                "affected_files": 1, "direct_dependencies": 0,
                "transitive_dependencies": 0, "packages": [],
            }
            hist.return_value.analyze.return_value = {
                "change_frequency": 0, "last_changed": "N/A",
                "past_bugs": 0, "main_contributors": [],
            }
            result = CliRunner().invoke(
                cli,
                ["analyze", "https://github.com/acme/demo/pull/42", "--no-interactive"],
                catch_exceptions=False,
            )

        assert result.exit_code == 0
        assert HistoryManager().count() == 1
        assert HistoryManager().get(1)[0]["pr_url"] == "https://github.com/acme/demo/pull/42"