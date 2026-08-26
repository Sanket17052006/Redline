"""Tests for the analyzers."""

from unittest.mock import Mock, patch

from pr_context.analyzers.blast_radius import BlastRadiusAnalyzer
from pr_context.analyzers.code_quality import CodeQualityAnalyzer
from pr_context.analyzers.github import GitHubAnalyzer
from pr_context.analyzers.historical import HistoricalAnalyzer


class TestCodeQualityAnalyzer:
    def test_detects_complexity_smells_bugs(self, sample_files):
        result = CodeQualityAnalyzer().analyze(sample_files)
        assert result["complexity"] >= 0
        assert result["code_smells"] >= 1  # console.log + var
        assert result["potential_bugs"] >= 2  # loose == + null/eval
        assert result["score"] <= 100
        assert any("console" in issue.lower() for issue in result["issues"])

    def test_empty_files(self):
        result = CodeQualityAnalyzer().analyze([])
        assert result == {
            "complexity": 0,
            "code_smells": 0,
            "potential_bugs": 0,
            "issues": [],
            "score": 100,
        }

    def test_ignores_lines_without_patch(self):
        files = [{"filename": "x.py", "patch": None}]
        result = CodeQualityAnalyzer().analyze(files)
        assert result["score"] == 100


class TestBlastRadiusAnalyzer:
    def test_detects_dependencies(self, sample_patch):
        files = [{"filename": "src/app.py", "patch": sample_patch}]
        result = BlastRadiusAnalyzer().analyze(files)
        assert result["affected_files"] >= 1  # relative './local' resolved
        assert result["direct_dependencies"] >= 1  # os
        assert result["transitive_dependencies"] >= 1  # external_lib_helper
        assert "os" in result["packages"]

    def test_resolves_relative_paths(self):
        files = [{"filename": "src/pkg/app.py", "patch": "+from '../other' import mod\n"}]
        result = BlastRadiusAnalyzer().analyze(files)
        assert result["affected_files"] == 1  # only the local import resolves


class TestGitHubAnalyzer:
    def test_fetch_pr_builds_file_list(self):
        pr_json = {
            "title": "Add feature",
            "body": "desc",
            "state": "open",
            "user": {"login": "sanket"},
        }
        files_json = [
            {
                "filename": "a.py",
                "status": "modified",
                "additions": 1,
                "deletions": 0,
                "patch": "+x=1",
            }
        ]
        mock_client = Mock()
        mock_response_pr = Mock()
        mock_response_pr.json.return_value = pr_json
        mock_response_files = Mock()
        mock_response_files.json.return_value = files_json
        mock_client.get.side_effect = [mock_response_pr, mock_response_files]

        with patch("httpx.Client") as mock_cls:
            mock_cls.return_value.__enter__.return_value = mock_client
            analyzer = GitHubAnalyzer(token="ghp_test")
            data = analyzer.fetch_pr("acme", "demo", 42)

        assert data["title"] == "Add feature"
        assert data["author"] == "sanket"
        assert data["files"] == [
            {
                "filename": "a.py",
                "status": "modified",
                "additions": 1,
                "deletions": 0,
                "patch": "+x=1",
            }
        ]
        assert (
            str(mock_client.get.call_args_list[0].args[0])
            == "https://api.github.com/repos/acme/demo/pulls/42"
        )

    def test_fetch_pr_sets_auth_header(self):
        mock_client = Mock()
        mock_pr = Mock()
        mock_pr.json.return_value = {
            "title": "t", "user": {"login": "u"}, "state": "open",
        }
        mock_files = Mock()
        mock_files.json.return_value = []
        mock_client.get.side_effect = [mock_pr, mock_files]
        with patch("httpx.Client") as mock_cls:
            mock_cls.return_value.__enter__.return_value = mock_client
            analyzer = GitHubAnalyzer(token="ghp_secret")
            analyzer.fetch_pr("acme", "demo", 42)

        assert analyzer.headers["Authorization"] == "token ghp_secret"
        call_headers = mock_client.get.call_args.kwargs["headers"]
        assert call_headers["Authorization"] == "token ghp_secret"


class TestHistoricalAnalyzer:
    def test_analyze_with_commits(self):
        commits = [
            {
                "sha": "1",
                "message": "fix: handle null edge case",
                "author": "sanket",
                "date": "2026-08-01T00:00:00Z",
            },
            {
                "sha": "2",
                "message": "add feature",
                "author": "sanket",
                "date": "2026-08-05T00:00:00Z",
            },
        ]
        analyzer = HistoricalAnalyzer(token="ghp_test")
        with patch.object(analyzer, "_get_file_commits", return_value=commits):
            result = analyzer.analyze("acme", "demo", [{"filename": "a.py"}])

        assert result["past_bugs"] == 1
        assert result["main_contributors"] == ["sanket"]
        assert result["last_changed"] != "Never"

    def test_analyze_skips_failed_files(self):
        analyzer = HistoricalAnalyzer(token="ghp_test")
        with patch.object(analyzer, "_get_file_commits", side_effect=RuntimeError("boom")):
            result = analyzer.analyze("acme", "demo", [{"filename": "a.py"}])
        assert result["change_frequency"] == 0
        assert result["main_contributors"] == []