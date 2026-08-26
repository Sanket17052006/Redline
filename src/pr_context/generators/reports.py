"""Report generator for markdown, HTML, and JSON."""

import json
from pathlib import Path

from rich.console import Console

console = Console()


class ReportGenerator:
    """Generate reports in various formats."""

    def generate_markdown(self, results: dict, output_path: str) -> None:
        """Generate markdown report."""
        risk = results.get("risk_level", "low")
        quality = results.get("quality_score", 0)

        markdown = f"""# PR Analysis Report

## Summary

| Metric | Value |
|--------|-------|
| **PR** | [{results.get('pr_title', 'Unknown')}]({results.get('pr_url', '#')}) |
| **Author** | {results.get('pr_author', 'Unknown')} |
| **Risk Level** | {risk.upper()} |
| **Quality Score** | {quality}/100 |
| **Files Analyzed** | {results.get('files_analyzed', 0)} |
| **Analysis Time** | {results.get('analysis_time', 0)}s |

## Code Quality

| Metric | Value |
|--------|-------|
| Complexity | {results.get('code_quality', {}).get('complexity', 0)}/10 |
| Code Smells | {results.get('code_quality', {}).get('code_smells', 0)} |
| Potential Bugs | {results.get('code_quality', {}).get('potential_bugs', 0)} |

### Issues
"""
        for issue in results.get("code_quality", {}).get("issues", []):
            markdown += f"- {issue}\n"

        markdown += f"""
## Blast Radius

| Metric | Value |
|--------|-------|
| Affected Files | {results.get('blast_radius', {}).get('affected_files', 0)} |
| Direct Dependencies | {results.get('blast_radius', {}).get('direct_dependencies', 0)} |
| Transitive Dependencies | {results.get('blast_radius', {}).get('transitive_dependencies', 0)} |

### Affected Packages
"""
        for pkg in results.get("blast_radius", {}).get("packages", []):
            markdown += f"- {pkg}\n"

        markdown += f"""
## Historical Patterns

| Metric | Value |
|--------|-------|
| Change Frequency | {results.get('historical', {}).get('change_frequency', 0)}x in 30 days |
| Last Changed | {results.get('historical', {}).get('last_changed', 'N/A')} |
| Past Bugs | {results.get('historical', {}).get('past_bugs', 0)} |

### Main Contributors
"""
        for contrib in results.get("historical", {}).get("main_contributors", []):
            markdown += f"- {contrib}\n"

        markdown += """
## Recommendations
"""
        for rec in results.get("recommendations", []):
            markdown += f"- {rec}\n"

        Path(output_path).write_text(markdown)

    def generate_html(self, results: dict, output_path: str) -> None:
        """Generate HTML report."""
        risk = results.get("risk_level", "low")
        quality = results.get("quality_score", 0)

        css = """
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            margin: 40px;
            background: #f5f5f5;
        }
        .container {
            max-width: 800px;
            margin: 0 auto;
            background: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        h1 { color: #333; border-bottom: 2px solid #007bff; padding-bottom: 10px; }
        h2 { color: #555; margin-top: 30px; }
        table { width: 100%; border-collapse: collapse; margin: 20px 0; }
        th, td { padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }
        th { background: #f8f9fa; font-weight: 600; }
        .risk-low {{ color: #28a745; }}
        .risk-medium {{ color: #ffc107; }}
        .risk-high {{ color: #dc3545; }}
        .recommendations {
            background: #e7f3ff;
            padding: 15px;
            border-radius: 5px;
            margin-top: 20px;
        }
        .recommendations h3 { margin-top: 0; color: #0056b3; }
        ul { padding-left: 20px; }
        li { margin: 5px 0; }
        """

        pr_url = results.get("pr_url", "#")
        pr_title = results.get("pr_title", "Unknown")
        pr_author = results.get("pr_author", "Unknown")
        files_analyzed = results.get("files_analyzed", 0)

        code_quality = results.get("code_quality", {})
        blast_radius = results.get("blast_radius", {})
        historical = results.get("historical", {})

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PR Analysis Report</title>
    <style>{css}</style>
</head>
<body>
    <div class="container">
        <h1>PR Analysis Report</h1>

        <h2>Summary</h2>
        <table>
            <tr><th>PR</th><td><a href="{pr_url}">{pr_title}</a></td></tr>
            <tr><th>Author</th><td>{pr_author}</td></tr>
            <tr><th>Risk Level</th><td class="risk-{risk}">{risk.upper()}</td></tr>
            <tr><th>Quality Score</th><td>{quality}/100</td></tr>
            <tr><th>Files Analyzed</th><td>{files_analyzed}</td></tr>
        </table>

        <h2>Code Quality</h2>
        <table>
            <tr><th>Complexity</th><td>{code_quality.get('complexity', 0)}/10</td></tr>
            <tr><th>Code Smells</th><td>{code_quality.get('code_smells', 0)}</td></tr>
            <tr><th>Potential Bugs</th><td>{code_quality.get('potential_bugs', 0)}</td></tr>
        </table>

        <h2>Blast Radius</h2>
        <table>
            <tr><th>Affected Files</th><td>{blast_radius.get('affected_files', 0)}</td></tr>
            <tr><th>Direct Dependencies</th>
                <td>{blast_radius.get('direct_dependencies', 0)}</td></tr>
            <tr><th>Transitive Dependencies</th>
                <td>{blast_radius.get('transitive_dependencies', 0)}</td></tr>
        </table>

        <h2>Historical Patterns</h2>
        <table>
            <tr><th>Change Frequency</th>
                <td>{historical.get('change_frequency', 0)}x in 30 days</td></tr>
            <tr><th>Last Changed</th><td>{historical.get('last_changed', 'N/A')}</td></tr>
            <tr><th>Past Bugs</th><td>{historical.get('past_bugs', 0)}</td></tr>
        </table>

        <div class="recommendations">
            <h3>Recommendations</h3>
            <ul>
"""
        for rec in results.get("recommendations", []):
            html += f"                <li>{rec}</li>\n"

        html += """            </ul>
        </div>
    </div>
</body>
</html>"""

        Path(output_path).write_text(html)

    def generate_json(self, results: dict, output_path: str) -> None:
        """Generate JSON report."""
        Path(output_path).write_text(json.dumps(results, indent=2))
