"""Tests for the MCP server that exposes the analyzers to agent harnesses."""

import asyncio
import json
import os
from unittest.mock import patch

import pytest

import pr_context.mcp_server as mcp_server
from pr_context.llm.tools import execute_tool
from pr_context.mcp_server import READ_ONLY, WRITE, mcp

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

FAKE_CODE = {"complexity": 3, "code_smells": 1, "potential_bugs": 0, "issues": [], "score": 88}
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


@pytest.fixture
def mock_analyzers():
    """Patch the analyzers the tools layer imports, keyed by short name."""
    with patch("pr_context.analyzers.github.GitHubAnalyzer") as gh, \
            patch("pr_context.analyzers.code_quality.CodeQualityAnalyzer") as cq, \
            patch("pr_context.analyzers.blast_radius.BlastRadiusAnalyzer") as br, \
            patch("pr_context.analyzers.historical.HistoricalAnalyzer") as hist:
        gh.return_value.fetch_pr.return_value = FAKE_PR
        cq.return_value.analyze.return_value = FAKE_CODE
        br.return_value.analyze.return_value = FAKE_BLAST
        hist.return_value.analyze.return_value = FAKE_HIST
        yield {"gh": gh, "cq": cq, "br": br, "hist": hist}


def tool_names() -> list[str]:
    """Collect the names of all registered MCP tools."""
    return asyncio.run(mcp.list_tools())


class TestMcpServer:
    def test_exposes_expected_tools(self):
        names = {t.name for t in tool_names()}
        assert names == {
            "analyze_pr",
            "get_code_quality",
            "get_blast_radius",
            "get_historical",
            "generate_report",
        }

    def test_every_tool_describes_pr_url(self):
        tools = {t.name: t for t in tool_names()}
        for name, tool in tools.items():
            assert tool.description, f"{name} missing description"
            props = tool.inputSchema.get("properties", {})
            assert "pr_url" in props, f"{name} missing pr_url argument"

    def test_report_tool_annotated_for_approval(self):
        tools = {t.name: t for t in tool_names()}
        report_tool = tools["generate_report"]
        assert report_tool.annotations.destructiveHint is True
        assert report_tool.annotations.readOnlyHint is False
        output_dir = report_tool.inputSchema["properties"]["output_dir"]
        assert output_dir["type"] == "string"

    def test_read_only_tools_annotated_safe(self):
        tools = {t.name: t for t in tool_names()}
        for name in ("analyze_pr", "get_code_quality", "get_blast_radius", "get_historical"):
            assert tools[name].annotations.readOnlyHint is True
            assert tools[name].annotations.destructiveHint is False

    @patch.dict(os.environ, {"GITHUB_TOKEN": "env-token"}, clear=True)
    @patch("pr_context.mcp_server.execute_tool")
    def test_tools_delegate_to_bundled_analyzers(self, mock_execute):
        mock_execute.return_value = '{"ok": true}'
        for call in (
            mcp_server.analyze_pr(VALID_URL),
            mcp_server.get_code_quality(VALID_URL),
            mcp_server.get_blast_radius(VALID_URL),
            mcp_server.get_historical(VALID_URL),
        ):
            assert call == '{"ok": true}'

        names = [c.args[0] for c in mock_execute.call_args_list]
        assert names == ["analyze_pr", "get_code_quality", "get_blast_radius", "get_historical"]
        for call in mock_execute.call_args_list:
            assert call.kwargs["token"] == "env-token"

    @patch("pr_context.mcp_server.execute_tool")
    def test_generate_report_forwards_format_and_output_dir(self, mock_execute):
        mock_execute.return_value = '{"status": "success"}'
        result = mcp_server.generate_report(VALID_URL, format="html", output_dir="reports")
        assert result == '{"status": "success"}'
        mock_execute.assert_called_once_with(
            "generate_report",
            {"pr_url": VALID_URL, "format": "html", "output_dir": "reports"},
            token=None,
        )

    def test_annotation_constants(self):
        assert READ_ONLY.destructiveHint is False
        assert READ_ONLY.readOnlyHint is True
        assert WRITE.destructiveHint is True

    def test_default_settings(self):
        assert mcp_server.DEFAULT_HOST == "127.0.0.1"
        assert mcp_server.DEFAULT_PORT == 8000
        assert mcp.settings.streamable_http_path == "/mcp"


class TestGenerateReportPathing:
    def test_rejects_unsafe_output_dirs(self, mock_analyzers, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        for unsafe in ("/etc", "/tmp/x", "../escape", "a/../../b"):
            with pytest.raises(ValueError):
                execute_tool(
                    "generate_report", {"pr_url": VALID_URL, "output_dir": unsafe}, token="t"
                )

    def test_creates_output_dir(self, mock_analyzers, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        result = json.loads(
            execute_tool(
                "generate_report", {"pr_url": VALID_URL, "output_dir": "reports"}, token="t"
            )
        )
        assert result["status"] == "success"
        assert result["file"] == "reports/report.md"
        assert (tmp_path / "reports" / "report.md").exists()

    def test_default_output_dir_reports_relative_path(self, mock_analyzers, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        result = json.loads(
            execute_tool("generate_report", {"pr_url": VALID_URL}, token="t")
        )
        assert result["file"] == "report.md"
        assert (tmp_path / "report.md").exists()

    def test_rejects_symlink_escaping_output_dir(self, mock_analyzers, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        outside = tmp_path.parent / "prcontext-symlink-origin"
        outside.mkdir(exist_ok=True)
        (tmp_path / "escape").symlink_to(outside, target_is_directory=True)
        with pytest.raises(ValueError):
            execute_tool(
                "generate_report",
                {"pr_url": VALID_URL, "output_dir": "escape"},
                token="t",
            )

    def test_validates_before_creating_through_symlinked_ancestor(
        self, mock_analyzers, tmp_path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        outside = tmp_path.parent / "prcontext-symlink-origin"
        outside.mkdir(exist_ok=True)
        (tmp_path / "escape").symlink_to(outside, target_is_directory=True)
        with pytest.raises(ValueError):
            execute_tool(
                "generate_report",
                {"pr_url": VALID_URL, "output_dir": "escape/created-later"},
                token="t",
            )
        assert not (outside / "created-later").exists()

    def test_rejects_unsupported_report_format(self, mock_analyzers, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        result = json.loads(
            execute_tool(
                "generate_report",
                {"pr_url": VALID_URL, "format": "pdf"},
                token="t",
            )
        )
        assert result == {"error": "Unsupported format: pdf"}
        assert not (tmp_path / "report.json").exists()


class TestServe:
    def test_refuses_public_interface_with_token(self, monkeypatch):
        monkeypatch.setenv("GITHUB_TOKEN", "secret")
        monkeypatch.setattr(mcp_server.mcp, "run", lambda **kw: None)
        with pytest.raises(SystemExit):
            mcp_server.serve(host="0.0.0.0")

    def test_allows_public_interface_without_token(self, monkeypatch):
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        calls = []
        monkeypatch.setattr(mcp_server.mcp, "run", lambda **kw: calls.append(kw))
        mcp_server.serve(host="0.0.0.0")
        assert calls == [{"transport": "streamable-http"}]

    def test_loopback_allowed_even_with_token(self, monkeypatch):
        monkeypatch.setenv("GITHUB_TOKEN", "secret")
        calls = []
        monkeypatch.setattr(mcp_server.mcp, "run", lambda **kw: calls.append(kw))
        mcp_server.serve(host="127.0.0.1")
        assert calls == [{"transport": "streamable-http"}]

    def test_no_success_log_when_bind_refused(self, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "secret")
        monkeypatch.setattr(mcp_server.mcp, "run", lambda **kw: None)
        with pytest.raises(SystemExit):
            mcp_server.serve(host="0.0.0.0")
        assert "Starting Redline" not in capsys.readouterr().out

    def test_start_message_fires_after_guard(self, monkeypatch, capsys):
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        monkeypatch.setattr(mcp_server.mcp, "run", lambda **kw: None)
        mcp_server.serve(host="127.0.0.1", port=8123)
        out = capsys.readouterr().out
        assert "Starting Redline MCP server on http://127.0.0.1:8123/mcp" in out