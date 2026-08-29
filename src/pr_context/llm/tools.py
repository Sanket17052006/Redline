"""Tool definitions for LLM to call."""

import json
import re
from pathlib import Path
from typing import Any

from rich.console import Console

console = Console()

TOOLS = [
    {
        "name": "analyze_pr",
        "description": "Analyze a GitHub PR for code quality, blast radius, and history.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pr_url": {
                    "type": "string",
                    "description": "Full GitHub PR URL",
                }
            },
            "required": ["pr_url"],
        },
    },
    {
        "name": "get_code_quality",
        "description": "Get code quality metrics: complexity, smells, bugs.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pr_url": {
                    "type": "string",
                    "description": "Full GitHub PR URL",
                }
            },
            "required": ["pr_url"],
        },
    },
    {
        "name": "get_blast_radius",
        "description": "Analyze blast radius of changes.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pr_url": {
                    "type": "string",
                    "description": "Full GitHub PR URL",
                }
            },
            "required": ["pr_url"],
        },
    },
    {
        "name": "get_historical",
        "description": "Get historical patterns - change frequency, past bugs, main contributors.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pr_url": {
                    "type": "string",
                    "description": "Full GitHub PR URL",
                }
            },
            "required": ["pr_url"],
        },
    },
    {
        "name": "generate_report",
        "description": (
            "Generate a report in markdown, HTML, or JSON format. Writes a file on "
            "disk, so some harnesses gate it behind human approval."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "pr_url": {
                    "type": "string",
                    "description": "Full GitHub PR URL",
                },
                "format": {
                    "type": "string",
                    "enum": ["markdown", "html", "json"],
                    "description": "Report format (default: markdown)",
                },
                "output_dir": {
                    "type": "string",
                    "description": (
                        "Directory to write the report into (default: current directory)"
                    ),
                },
            },
            "required": ["pr_url"],
        },
    },
]


def report_output_dir(output_dir: str) -> Path:
    """Resolve and validate a report output directory.

    Rejects absolute paths, ``..`` traversal, and paths that escape the current
    working directory (including via symlinks). The containment check runs
    before any directory is created, so a symlinked ancestor cannot cause files
    to be made outside the working tree.
    """
    path = Path(output_dir or ".")
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("output_dir must be a relative path without '..'")
    root = Path.cwd().resolve()
    candidate = root / path
    probe = candidate
    while not probe.exists() and probe != root:
        probe = probe.parent
    if not probe.resolve().is_relative_to(root):
        raise ValueError("output_dir must stay inside the working directory")
    candidate.mkdir(parents=True, exist_ok=True)
    if not candidate.resolve().is_relative_to(root):
        raise ValueError("output_dir must stay inside the working directory")
    return path


def parse_pr_url(pr_url: str) -> tuple[str, str, int] | None:
    """Parse GitHub PR URL and return (owner, repo, pull_number)."""
    pattern = r"^https://github\.com/([^/]+)/([^/]+)/pull/(\d+)$"
    match = re.match(pattern, pr_url)
    if not match:
        return None
    owner, repo, pull_number = match.groups()
    return owner, repo, int(pull_number)


def to_openai_tools(
    tools: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Convert Anthropic-style tool schemas to OpenAI/Groq function format.

    Anthropic uses ``{"name", "description", "input_schema"}``; OpenAI-compatible
    APIs (Groq, OpenRouter, GitHub Models) expect
    ``{"type": "function", "function": {"name", "description", "parameters"}}``
    where ``parameters`` is the JSON schema.
    """
    converted: list[dict[str, Any]] = []
    for tool in tools or TOOLS:
        converted.append(
            {
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool.get("description", ""),
                    "parameters": tool.get("input_schema", {"type": "object"}),
                },
            }
        )
    return converted


def execute_tool(
    tool_name: str, tool_input: dict, token: str | None = None
) -> str:
    """Execute a tool and return results as JSON string."""
    from ..analyzers.blast_radius import BlastRadiusAnalyzer
    from ..analyzers.code_quality import CodeQualityAnalyzer
    from ..analyzers.github import GitHubAnalyzer
    from ..analyzers.historical import HistoricalAnalyzer
    from ..cli import calculate_risk_score, generate_recommendations, get_risk_level
    from ..generators.reports import ReportGenerator

    pr_url = tool_input.get("pr_url", "")
    parsed = parse_pr_url(pr_url)

    if not parsed:
        return json.dumps({"error": "Invalid PR URL format. Expected: https://github.com/owner/repo/pull/123"})

    owner, repo, pull_number = parsed

    try:
        github = GitHubAnalyzer(token) if token else GitHubAnalyzer("")
        pr_data = github.fetch_pr(owner, repo, pull_number)
    except Exception as e:
        return json.dumps({"error": f"Failed to fetch PR: {e}"})

    if tool_name == "analyze_pr":
        code_analyzer = CodeQualityAnalyzer()
        code_results = code_analyzer.analyze(pr_data["files"])

        blast_analyzer = BlastRadiusAnalyzer()
        blast_results = blast_analyzer.analyze(pr_data["files"])

        hist_analyzer = HistoricalAnalyzer(token) if token else None
        hist_results = hist_analyzer.analyze(owner, repo, pr_data["files"]) if hist_analyzer else {
            "change_frequency": 0,
            "last_changed": "N/A",
            "past_bugs": 0,
            "main_contributors": [],
        }

        risk_score = calculate_risk_score(code_results, blast_results, hist_results)
        risk_level = get_risk_level(risk_score)
        recommendations = generate_recommendations(code_results, blast_results, hist_results)

        results = {
            "pr_url": pr_url,
            "pr_title": pr_data["title"],
            "pr_author": pr_data["author"],
            "risk_level": risk_level,
            "risk_score": risk_score,
            "quality_score": code_results["score"],
            "code_quality": code_results,
            "blast_radius": blast_results,
            "historical": hist_results,
            "recommendations": recommendations,
            "files_analyzed": len(pr_data["files"]),
        }

        return json.dumps(results, indent=2)

    elif tool_name == "get_code_quality":
        code_analyzer = CodeQualityAnalyzer()
        results = code_analyzer.analyze(pr_data["files"])
        results["pr_title"] = pr_data["title"]
        return json.dumps(results, indent=2)

    elif tool_name == "get_blast_radius":
        blast_analyzer = BlastRadiusAnalyzer()
        results = blast_analyzer.analyze(pr_data["files"])
        results["pr_title"] = pr_data["title"]
        return json.dumps(results, indent=2)

    elif tool_name == "get_historical":
        hist_analyzer = HistoricalAnalyzer(token) if token else None
        if hist_analyzer:
            results = hist_analyzer.analyze(owner, repo, pr_data["files"])
        else:
            results = {
                "change_frequency": 0,
                "last_changed": "N/A",
                "past_bugs": 0,
                "main_contributors": [],
                "note": "GitHub token required for historical analysis",
            }
        results["pr_title"] = pr_data["title"]
        return json.dumps(results, indent=2)

    elif tool_name == "generate_report":
        code_analyzer = CodeQualityAnalyzer()
        code_results = code_analyzer.analyze(pr_data["files"])

        blast_analyzer = BlastRadiusAnalyzer()
        blast_results = blast_analyzer.analyze(pr_data["files"])

        hist_analyzer = HistoricalAnalyzer(token) if token else None
        hist_results = hist_analyzer.analyze(owner, repo, pr_data["files"]) if hist_analyzer else {
            "change_frequency": 0,
            "last_changed": "N/A",
            "past_bugs": 0,
            "main_contributors": [],
        }

        risk_score = calculate_risk_score(code_results, blast_results, hist_results)
        risk_level = get_risk_level(risk_score)
        recommendations = generate_recommendations(code_results, blast_results, hist_results)

        results = {
            "pr_url": pr_url,
            "pr_title": pr_data["title"],
            "pr_author": pr_data["author"],
            "risk_level": risk_level,
            "risk_score": risk_score,
            "quality_score": code_results["score"],
            "code_quality": code_results,
            "blast_radius": blast_results,
            "historical": hist_results,
            "recommendations": recommendations,
            "files_analyzed": len(pr_data["files"]),
        }

        fmt = tool_input.get("format", "markdown")
        if fmt not in ("markdown", "html", "json"):
            return json.dumps({"error": f"Unsupported format: {fmt}"})
        report_gen = ReportGenerator()
        output_dir = report_output_dir(tool_input.get("output_dir", "."))
        report_names = {
            "markdown": "report.md",
            "html": "report.html",
            "json": "report.json",
        }
        report_name = report_names[fmt]
        if fmt == "markdown":
            report_gen.generate_markdown(results, str(output_dir / report_name))
        elif fmt == "html":
            report_gen.generate_html(results, str(output_dir / report_name))
        else:
            report_gen.generate_json(results, str(output_dir / report_name))
        rel_path = str(output_dir / report_name)
        return json.dumps(
            {"status": "success", "file": rel_path, "format": fmt}
        )

    return json.dumps({"error": f"Unknown tool: {tool_name}"})
