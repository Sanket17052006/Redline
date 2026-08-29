"""MCP server exposing Redline's PR analyzers to agent harnesses.

This is how TrueForge (or any MCP client) reaches the PR analyzers: start the
server, register it as a remote MCP connector in the harness, and the harness's
agent loop drives these tools instead of the bundled CLI.

Run directly:  ``python -m pr_context.mcp_server``
Or via the CLI: ``redline mcp-server``
"""

from __future__ import annotations

import os
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from rich.console import Console

from .llm.tools import execute_tool

SERVER_NAME = "redline"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000

READ_ONLY = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=False, openWorldHint=True
)
WRITE = ToolAnnotations(
    readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=True
)

mcp = FastMCP(
    SERVER_NAME,
    instructions=(
        "Redline: analyze GitHub pull requests. Each tool takes a full PR "
        "URL (https://github.com/owner/repo/pull/N). Analysis covers code quality, "
        "blast radius, and historical change patterns, and returns a JSON string. "
        "Generate a report to write Markdown/HTML/JSON to disk. Set the GITHUB_TOKEN "
        "environment variable on the server for private repos and historical analysis. "
        "The server is unauthenticated and prefers the loopback interface, so it must "
        "not be exposed on a public/remote interface while it holds GITHUB_TOKEN."
    ),
    host=DEFAULT_HOST,
    port=DEFAULT_PORT,
)


def _invoke(tool_name: str, **kwargs: Any) -> str:
    """Run a bundled tool, falling back to the server's GITHUB_TOKEN."""
    return execute_tool(tool_name, kwargs, token=os.environ.get("GITHUB_TOKEN"))


@mcp.tool(annotations=READ_ONLY)
def analyze_pr(pr_url: str) -> str:
    """Analyze a GitHub PR: code quality, blast radius, historical patterns, and risk score."""
    return _invoke("analyze_pr", pr_url=pr_url)


@mcp.tool(annotations=READ_ONLY)
def get_code_quality(pr_url: str) -> str:
    """Get code quality metrics for a PR: complexity, code smells, and potential bugs."""
    return _invoke("get_code_quality", pr_url=pr_url)


@mcp.tool(annotations=READ_ONLY)
def get_blast_radius(pr_url: str) -> str:
    """Map the blast radius of a PR: affected files, dependencies, and packages."""
    return _invoke("get_blast_radius", pr_url=pr_url)


@mcp.tool(annotations=READ_ONLY)
def get_historical(pr_url: str) -> str:
    """Get historical patterns for a PR's files: change frequency, past bugs, contributors."""
    return _invoke("get_historical", pr_url=pr_url)


@mcp.tool(annotations=WRITE)
def generate_report(pr_url: str, format: str = "markdown", output_dir: str = ".") -> str:
    """Write an analysis report (markdown/html/json) to disk. Gated behind human approval."""
    return _invoke(
        "generate_report", pr_url=pr_url, format=format, output_dir=output_dir
    )


def serve(
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    transport: Literal["stdio", "sse", "streamable-http"] = "streamable-http",
) -> None:
    """Run the MCP server over streamable HTTP (the transport TrueForge uses).

    Binds to loopback by default: the server is unauthenticated and every
    request may inherit the server's GITHUB_TOKEN, so it must not be exposed
    on a public interface while that token is set.
    """
    mcp.settings.host = host
    mcp.settings.port = port
    expose = host not in ("127.0.0.1", "localhost", "::1")
    if expose and os.environ.get("GITHUB_TOKEN"):
        raise SystemExit(
            "Refusing to bind the unauthenticated MCP server to a non-loopback "
            "interface while GITHUB_TOKEN is set. Run without the token or use a "
            "loopback host (default 127.0.0.1)."
        )
    Console().print(
        f"Starting Redline MCP server on http://{host}:{port}/mcp "
        "(streamable HTTP) - press Ctrl-C to stop."
    )
    mcp.run(transport=transport)


def main() -> None:
    """CLI entry point: MCP server with the loopback-safe defaults."""
    serve()


if __name__ == "__main__":
    main()