"""Tests for tool definitions and execution."""

import json
from unittest.mock import patch

import pytest

from pr_context.llm.tools import TOOLS, execute_tool, parse_pr_url

VALID_URL = "https://github.com/acme/demo/pull/42"

FAKE_PR = {
    "title": "Fix memory leak",
    "body": "",
    "author": "sanket",
    "state": "open",
    "files": [
        {
            "filename": "src/a.py",
            "status": "modified",
            "additions": 10,
            "deletions": 2,
            "patch": "+def f():\n+  if x:\n+    console.log('hi')\n",
        }
    ],
}

FAKE_CODE = {
    "complexity": 3,
    "code_smells": 1,
    "potential_bugs": 0,
    "issues": ["src/a.py: Console statement left in code"],
    "score": 88,
}

FAKE_BLAST = {
    "affected_files": 2,
    "direct_dependencies": 1,
    "transitive_dependencies": 0,
    "packages": [],
}

FAKE_HIST = {
    "change_frequency": 2,
    "last_changed": "Today",
    "past_bugs": 0,
    "main_contributors": ["sanket"],
}


class TestParsePrUrl:
    def test_valid(self):
        assert parse_pr_url(VALID_URL) == ("acme", "demo", 42)

    @pytest.mark.parametrize("url", [
        "not-a-url",
        "https://github.com/acme/demo/issues/42",
        "https://github.com/acme/demo/pull/abc",
        "https://gitlab.com/acme/demo/pull/1",
    ])
    def test_invalid(self, url):
        assert parse_pr_url(url) is None


class TestToolsDefinition:
    def test_all_tools_have_required_fields(self):
        names = {t["name"] for t in TOOLS}
        assert names == {
            "analyze_pr",
            "get_code_quality",
            "get_blast_radius",
            "get_historical",
            "generate_report",
        }
        for tool in TOOLS:
            assert "description" in tool
            assert "input_schema" in tool
            assert tool["input_schema"]["type"] == "object"
            assert "pr_url" in tool["input_schema"]["properties"]


@pytest.fixture
def tool_mocks():
    """Patch every analyzer the tools layer imports, keyed by short name."""
    with patch("pr_context.analyzers.github.GitHubAnalyzer") as gh, \
         patch("pr_context.analyzers.code_quality.CodeQualityAnalyzer") as cq, \
         patch("pr_context.analyzers.blast_radius.BlastRadiusAnalyzer") as br, \
         patch("pr_context.analyzers.historical.HistoricalAnalyzer") as hist:
        gh.return_value.fetch_pr.return_value = FAKE_PR
        cq.return_value.analyze.return_value = FAKE_CODE
        br.return_value.analyze.return_value = FAKE_BLAST
        hist.return_value.analyze.return_value = FAKE_HIST
        yield {"gh": gh, "cq": cq, "br": br, "hist": hist}


class TestExecuteTool:
    def test_invalid_url_returns_error(self, tool_mocks):
        result = execute_tool("analyze_pr", {"pr_url": "bad-url"}, token="t")
        assert '"error"' in result

    def test_unknown_tool(self, tool_mocks):
        result = execute_tool("nope", {"pr_url": VALID_URL}, token="t")
        assert "Unknown tool" in result

    def test_analyze_pr_full(self, tool_mocks):
        result = json.loads(execute_tool("analyze_pr", {"pr_url": VALID_URL}, token="t"))
        assert result["pr_title"] == FAKE_PR["title"]
        assert result["pr_author"] == "sanket"
        assert result["quality_score"] == 88
        assert result["files_analyzed"] == 1
        assert "risk_level" in result
        assert "recommendations" in result

    def test_get_code_quality(self, tool_mocks):
        result = json.loads(execute_tool("get_code_quality", {"pr_url": VALID_URL}, token="t"))
        assert result["score"] == 88
        assert result["pr_title"] == FAKE_PR["title"]

    def test_get_blast_radius(self, tool_mocks):
        result = json.loads(execute_tool("get_blast_radius", {"pr_url": VALID_URL}, token="t"))
        assert result["affected_files"] == 2

    def test_get_historical(self, tool_mocks):
        result = json.loads(execute_tool("get_historical", {"pr_url": VALID_URL}, token="t"))
        assert result["change_frequency"] == 2

    def test_generate_report_markdown(self, tool_mocks, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        result = json.loads(
            execute_tool("generate_report", {"pr_url": VALID_URL, "format": "markdown"}, token="t")
        )
        assert result["status"] == "success"
        assert result["file"] == "report.md"
        assert (tmp_path / "report.md").exists()

    def test_generate_report_html_json(self, tool_mocks, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        for fmt, filename in [("html", "report.html"), ("json", "report.json")]:
            result = json.loads(
                execute_tool("generate_report", {"pr_url": VALID_URL, "format": fmt}, token="t")
            )
            assert result["file"] == filename
            assert (tmp_path / filename).exists()

    def test_fetch_failure_returns_error(self, tool_mocks):
        tool_mocks["gh"].return_value.fetch_pr.side_effect = RuntimeError("boom")
        result = execute_tool("analyze_pr", {"pr_url": VALID_URL}, token="t")
        assert '"error"' in result