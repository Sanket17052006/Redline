"""Main CLI entry point with rich TUI."""

import re
import time

import click
import questionary
from rich.console import Console
from rich.table import Table

from .analyzers.blast_radius import BlastRadiusAnalyzer
from .analyzers.code_quality import CodeQualityAnalyzer
from .analyzers.github import GitHubAnalyzer
from .analyzers.historical import HistoricalAnalyzer
from .generators.diagrams import DiagramGenerator
from .generators.reports import ReportGenerator
from .utils.config import ConfigManager

console = Console()

BANNER = """[bold blue]
╔══════════════════════════════════════════════════════════════════════╗
║                                                                      ║
║   ██████╗ ██████╗  ██████╗ ██╗   ██╗████████╗                      ║
║   ██╔══██╗██╔══██╗██╔═══██╗██║   ██║╚══██╔══╝                      ║
║   ██████╔╝██████╔╝██║   ██║██║   ██║   ██║                         ║
║   ██╔═══╝ ██╔══██╗██║   ██║██║   ██║   ██║                         ║
║   ██║     ██║  ██║╚██████╔╝╚██████╔╝   ██║                         ║
║   ╚═╝     ╚═╝  ╚═╝ ╚═════╝  ╚═════╝    ╚═╝                         ║
║                                                                      ║
║   Context Agent - Interactive PR Analysis                            ║
║                                                                      ║
╚══════════════════════════════════════════════════════════════════════╝[/bold blue]"""

ANALYSIS_OPTIONS = [
    {"name": "📊  All Analytics (Complete Report)", "value": "all"},
    {"name": "🔍  Code Quality Analysis", "value": "code_quality"},
    {"name": "💥  Blast Radius Map", "value": "blast_radius"},
    {"name": "📈  Historical Patterns", "value": "historical"},
    {"name": "🔄  Flow Diagram", "value": "flow_diagram"},
    {"name": "🏗️   Structure Diagram", "value": "structure_diagram"},
    {"name": "❓  How/What/Why Analysis", "value": "hww_analysis"},
    {"name": "📝  Generate Markdown Report", "value": "markdown"},
    {"name": "🌐  Generate HTML Report", "value": "html"},
    {"name": "📋  Generate JSON Report", "value": "json"},
    {"name": "🚫  None (Exit)", "value": "none"},
]


def parse_pr_url(pr_url: str) -> tuple[str, str, int] | None:
    """Parse GitHub PR URL and return (owner, repo, pull_number)."""
    pattern = r"^https://github\.com/([^/]+)/([^/]+)/pull/(\d+)$"
    match = re.match(pattern, pr_url)
    if not match:
        return None
    owner, repo, pull_number = match.groups()
    return owner, repo, int(pull_number)


def show_analysis_results(results: dict) -> None:
    """Display analysis results in rich format."""
    # Risk level with color
    risk_colors = {"low": "green", "medium": "yellow", "high": "red"}
    risk_color = risk_colors.get(results.get("risk_level", "low"), "white")

    # Summary table
    table = Table(title="📊 Analysis Summary", show_header=True, header_style="bold cyan")
    table.add_column("Metric", style="dim")
    table.add_column("Value", style="bold")

    table.add_row(
        "Risk Level",
        f"[{risk_color}]{results.get('risk_level', 'N/A').upper()}[/{risk_color}]"
    )
    table.add_row("Quality Score", f"{results.get('quality_score', 0)}/100")
    table.add_row(
        "Blast Radius",
        f"{results.get('blast_radius', {}).get('affected_files', 0)} files"
    )
    table.add_row(
        "Change Frequency",
        f"{results.get('historical', {}).get('change_frequency', 0)}x in 30 days"
    )
    table.add_row("Analysis Time", f"{results.get('analysis_time', 0)}s")

    console.print(table)
    console.print()


def show_interactive_menu(results: dict, config: ConfigManager) -> dict | None:
    """Show interactive menu and return user selections."""
    console.print()
    console.print("[bold cyan]═══ What would you like to generate? ═══[/bold cyan]")
    console.print("[dim]Select multiple options using Space, Enter to confirm[/dim]")
    console.print()

    selections = questionary.checkbox(
        "Choose outputs:",
        choices=[option["name"] for option in ANALYSIS_OPTIONS],
    ).ask()

    if not selections or "🚫  None (Exit)" in selections:
        return None

    # Map display names to values
    selected_values = []
    for selection in selections:
        for option in ANALYSIS_OPTIONS:
            if option["name"] == selection:
                selected_values.append(option["value"])
                break

    return {"selections": selected_values}


def generate_selected_outputs(selections: list[str], results: dict, config: ConfigManager) -> None:
    """Generate outputs based on user selections."""
    diagram_gen = DiagramGenerator()
    report_gen = ReportGenerator()

    if "all" in selections:
        # Generate everything
        console.print("\n[bold green]Generating all outputs...[/bold green]\n")

        # Display all analytics
        show_analysis_results(results)

        # Generate diagrams
        console.print("[bold cyan]🔄 Flow Diagram:[/bold cyan]")
        console.print(diagram_gen.generate_flow_diagram(results))
        console.print()

        console.print("[bold cyan]🏗️  Structure Diagram:[/bold cyan]")
        console.print(diagram_gen.generate_structure_diagram(results))
        console.print()

        console.print("[bold cyan]❓ How/What/Why Analysis:[/bold cyan]")
        console.print(diagram_gen.generate_hww_analysis(results))
        console.print()

        # Generate reports
        report_gen.generate_markdown(results, "report.md")
        report_gen.generate_html(results, "report.html")
        report_gen.generate_json(results, "report.json")

        console.print(
            "[bold green]✓ Reports generated: report.md, report.html, report.json[/bold green]"
        )

    else:
        for selection in selections:
            if selection == "code_quality":
                console.print("[bold cyan]🔍 Code Quality Analysis:[/bold cyan]")
                code_quality = results.get("code_quality", {})
                table = Table(show_header=True, header_style="bold magenta")
                table.add_column("Metric", style="dim")
                table.add_column("Value")
                table.add_row("Complexity", str(code_quality.get("complexity", 0)))
                table.add_row("Code Smells", str(code_quality.get("code_smells", 0)))
                table.add_row("Potential Bugs", str(code_quality.get("potential_bugs", 0)))
                console.print(table)

            elif selection == "blast_radius":
                console.print("[bold cyan]💥 Blast Radius Map:[/bold cyan]")
                blast = results.get("blast_radius", {})
                table = Table(show_header=True, header_style="bold magenta")
                table.add_column("Metric", style="dim")
                table.add_column("Value")
                table.add_row("Direct Dependencies", str(blast.get("direct_dependencies", 0)))
                table.add_row(
                    "Transitive Dependencies",
                    str(blast.get("transitive_dependencies", 0))
                )
                table.add_row("Affected Files", str(blast.get("affected_files", 0)))
                if blast.get("packages"):
                    table.add_row("Affected Packages", ", ".join(blast["packages"][:5]))
                console.print(table)

            elif selection == "historical":
                console.print("[bold cyan]📈 Historical Patterns:[/bold cyan]")
                hist = results.get("historical", {})
                table = Table(show_header=True, header_style="bold magenta")
                table.add_column("Metric", style="dim")
                table.add_column("Value")
                table.add_row("Change Frequency", f"{hist.get('change_frequency', 0)}x in 30 days")
                table.add_row("Last Changed", hist.get("last_changed", "N/A"))
                table.add_row("Past Bugs", str(hist.get("past_bugs", 0)))
                if hist.get("main_contributors"):
                    table.add_row("Main Contributors", ", ".join(hist["main_contributors"][:3]))
                console.print(table)

            elif selection == "flow_diagram":
                console.print("[bold cyan]🔄 Flow Diagram:[/bold cyan]")
                console.print(diagram_gen.generate_flow_diagram(results))

            elif selection == "structure_diagram":
                console.print("[bold cyan]🏗️  Structure Diagram:[/bold cyan]")
                console.print(diagram_gen.generate_structure_diagram(results))

            elif selection == "hww_analysis":
                console.print("[bold cyan]❓ How/What/Why Analysis:[/bold cyan]")
                console.print(diagram_gen.generate_hww_analysis(results))

            elif selection == "markdown":
                report_gen.generate_markdown(results, "report.md")
                console.print("[bold green]✓ Generated: report.md[/bold green]")

            elif selection == "html":
                report_gen.generate_html(results, "report.html")
                console.print("[bold green]✓ Generated: report.html[/bold green]")

            elif selection == "json":
                report_gen.generate_json(results, "report.json")
                console.print("[bold green]✓ Generated: report.json[/bold green]")

            console.print()


def show_status_log(logs: list[str]) -> None:
    """Display status log like opencode."""
    console.print()
    console.print(
        "[bold cyan]═══════════════════════════════════════════════════════════════[/bold cyan]"
    )
    console.print("[bold cyan] STATUS LOG[/bold cyan]")
    console.print(
        "[bold cyan]═══════════════════════════════════════════════════════════════[/bold cyan]"
    )

    for log in logs:
        if "✓" in log:
            console.print(f"  [green]{log}[/green]")
        elif "✗" in log:
            console.print(f"  [red]{log}[/red]")
        elif "→" in log:
            console.print(f"  [blue]{log}[/blue]")
        elif "!" in log:
            console.print(f"  [yellow]{log}[/yellow]")
        else:
            console.print(f"  {log}")

    console.print()


def run_analysis(pr_url: str, token: str, config: ConfigManager,
                 no_interactive: bool = False) -> None:
    """Run the full analysis pipeline."""
    # Parse PR URL
    parsed = parse_pr_url(pr_url)
    if not parsed:
        console.print("[red]Error: Invalid PR URL format. Expected: https://github.com/owner/repo/pull/123[/red]")
        raise SystemExit(1)

    owner, repo, pull_number = parsed

    # Show banner
    console.print(BANNER)
    console.print()

    # Status log
    logs = []
    started = time.time()

    # Step 1: Connect to GitHub
    logs.append("→ Connecting to GitHub API...")
    show_status_log(logs)
    github = GitHubAnalyzer(token)

    # Step 2: Fetch PR data
    logs.append("→ Fetching PR data...")
    show_status_log(logs)
    pr_data = github.fetch_pr(owner, repo, pull_number)
    logs[-1] = f"✓ Fetched PR: {pr_data['title']}"
    show_status_log(logs)

    # Step 3: Analyze code quality
    logs.append("→ Analyzing code quality...")
    show_status_log(logs)
    code_analyzer = CodeQualityAnalyzer()
    code_results = code_analyzer.analyze(pr_data["files"])
    logs[-1] = f"✓ Code quality analyzed (Score: {code_results['score']}/100)"
    show_status_log(logs)

    # Step 4: Map blast radius
    logs.append("→ Mapping blast radius...")
    show_status_log(logs)
    blast_analyzer = BlastRadiusAnalyzer()
    blast_results = blast_analyzer.analyze(pr_data["files"])
    logs[-1] = f"✓ Blast radius mapped ({blast_results['affected_files']} files affected)"
    show_status_log(logs)

    # Step 5: Analyze historical patterns
    logs.append("→ Analyzing historical patterns...")
    show_status_log(logs)
    hist_analyzer = HistoricalAnalyzer(token)
    hist_results = hist_analyzer.analyze(owner, repo, pr_data["files"])
    logs[-1] = "✓ Historical patterns analyzed"
    show_status_log(logs)

    # Step 6: Calculate risk score
    logs.append("→ Calculating risk score...")
    show_status_log(logs)
    risk_score = calculate_risk_score(code_results, blast_results, hist_results)
    risk_level = get_risk_level(risk_score)
    logs[-1] = f"✓ Risk level: {risk_level.upper()} (Score: {risk_score}/100)"
    show_status_log(logs)

    # Step 7: Generate recommendations
    logs.append("→ Generating recommendations...")
    show_status_log(logs)
    recommendations = generate_recommendations(code_results, blast_results, hist_results)
    logs[-1] = f"✓ Generated {len(recommendations)} recommendations"
    show_status_log(logs)

    # Compile results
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
        "analysis_time": round(time.time() - started, 2),
        "files_analyzed": len(pr_data["files"]),
    }

    # Record in analysis history
    try:
        from .utils.history import HistoryManager

        HistoryManager().add(results)
    except Exception:
        pass

    # Final status
    logs.append("✓ Analysis complete!")
    show_status_log(logs)

    # Show results
    show_analysis_results(results)

    # Show interactive menu
    if no_interactive:
        return
    selections = show_interactive_menu(results, config)
    if selections:
        generate_selected_outputs(selections["selections"], results, config)


def calculate_risk_score(code_quality: dict, blast_radius: dict, historical: dict) -> int:
    """Calculate overall risk score."""
    risk = 0

    # Code quality factors
    risk += code_quality.get("complexity", 0) * 2
    risk += code_quality.get("code_smells", 0) * 3
    risk += code_quality.get("potential_bugs", 0) * 5

    # Blast radius factors
    risk += blast_radius.get("direct_dependencies", 0) * 2
    risk += blast_radius.get("transitive_dependencies", 0)
    risk += blast_radius.get("affected_files", 0) * 0.5

    # Historical factors
    risk += historical.get("change_frequency", 0) * 0.5
    risk += historical.get("past_bugs", 0) * 3

    return max(0, min(100, int(risk)))


def get_risk_level(score: int) -> str:
    """Get risk level from score."""
    if score >= 60:
        return "high"
    elif score >= 30:
        return "medium"
    return "low"


def generate_recommendations(code_quality: dict, blast_radius: dict, historical: dict) -> list[str]:
    """Generate recommendations based on analysis."""
    recommendations = []

    if code_quality.get("complexity", 0) > 7:
        recommendations.append("Consider refactoring complex code into smaller functions")

    if code_quality.get("code_smells", 0) > 5:
        recommendations.append("Address code smells before merging")

    if code_quality.get("potential_bugs", 0) > 0:
        recommendations.append("Review potential bugs identified in the analysis")

    if blast_radius.get("direct_dependencies", 0) > 10:
        recommendations.append("This change has a large blast radius - consider breaking it down")

    if historical.get("change_frequency", 0) > 10:
        recommendations.append("This file changes frequently - ensure tests are comprehensive")

    if historical.get("past_bugs", 0) > 3:
        recommendations.append("This file has a history of bugs - add extra review attention")

    if not recommendations:
        recommendations.append("Looks good! No major concerns identified.")

    return recommendations


@click.group()
@click.option("-t", "--token", envvar="GITHUB_TOKEN", help="GitHub token")
@click.pass_context
def cli(ctx: click.Context, token: str) -> None:
    """PR Context Agent - Interactive PR analysis with rich TUI."""
    ctx.ensure_object(dict)
    ctx.obj["token"] = token


@cli.command()
@click.argument("pr_url")
@click.option("--no-interactive", is_flag=True, help="Skip interactive menu")
@click.pass_context
def analyze(ctx: click.Context, pr_url: str, no_interactive: bool) -> None:
    """Analyze a GitHub PR."""
    token = ctx.obj.get("token")
    if not token:
        console.print(
            "[yellow]No GitHub token provided. Analyzing anonymously "
            "(public repos only, 60 requests/hour). Set GITHUB_TOKEN for "
            "private repos and higher rate limits.[/yellow]"
        )

    config = ConfigManager()
    run_analysis(pr_url, token, config, no_interactive=no_interactive)


@cli.group()
def config() -> None:
    """Manage configuration."""
    pass


@config.command("set")
@click.argument("key")
@click.argument("value")
def config_set(key: str, value: str) -> None:
    """Set a config value."""
    cfg = ConfigManager()
    cfg.set(key, value)
    console.print(f"[green]Set {key} = {value}[/green]")


@config.command("get")
@click.argument("key")
def config_get(key: str) -> None:
    """Get a config value."""
    cfg = ConfigManager()
    value = cfg.get(key)
    if value is None:
        console.print(f"[yellow]Key '{key}' not found[/yellow]")
    else:
        console.print(f"{key} = {value}")


@config.command("list")
def config_list() -> None:
    """List all config values."""
    cfg = ConfigManager()
    values = cfg.list_all()
    if not values:
        console.print("[yellow]No config values set[/yellow]")
        return

    table = Table(title="Configuration", show_header=True, header_style="bold cyan")
    table.add_column("Key", style="dim")
    table.add_column("Value")
    for key, value in values.items():
        table.add_row(key, value)
    console.print(table)


@cli.group()
def history() -> None:
    """Manage analysis history."""
    pass


@history.command("list")
@click.option("-n", "--limit", default=10, help="Number of items to show")
def history_list(limit: int) -> None:
    """List recent analysis history."""
    from .utils.history import HistoryManager

    mgr = HistoryManager()
    items = mgr.get(limit)
    if not items:
        console.print("[yellow]No history found[/yellow]")
        return

    table = Table(title="Analysis History", show_header=True, header_style="bold cyan")
    table.add_column("Time", style="dim")
    table.add_column("PR")
    table.add_column("Risk")
    table.add_column("Score")

    for item in items:
        table.add_row(
            item.get("timestamp", "N/A"),
            item.get("pr_url", "N/A"),
            item.get("risk_level", "N/A"),
            str(item.get("quality_score", "N/A")),
        )
    console.print(table)


@history.command("clear")
def history_clear() -> None:
    """Clear analysis history."""
    from .utils.history import HistoryManager

    mgr = HistoryManager()
    mgr._save([])
    console.print("[green]History cleared[/green]")


@cli.command()
@click.option(
    "--provider",
    default="anthropic",
    show_default=True,
    type=click.Choice(["anthropic", "groq"], case_sensitive=False),
    help="LLM provider to use",
)
@click.option("--model", default=None, help="LLM model to use (provider default if omitted)")
@click.option("--session", default=None, help="Resume a previous session ID")
@click.option("--list-sessions", is_flag=True, help="List saved sessions and exit")
@click.option("-t", "--token", envvar="GITHUB_TOKEN", help="GitHub token (optional)")
@click.option("--api-key", envvar="ANTHROPIC_API_KEY", help="Anthropic API key")
@click.option("--groq-api-key", envvar="GROQ_API_KEY", help="Groq API key")
@click.option(
    "--workspace-id",
    envvar="ANTHROPIC_WORKSPACE_ID",
    default=None,
    help="Anthropic workspace ID (required for identity-linked API keys)",
)
def chat(provider: str, model: str | None, session: str | None,
         list_sessions: bool, token: str | None, api_key: str | None,
         groq_api_key: str | None, workspace_id: str | None) -> None:
    """Start an interactive chat session."""
    import os

    from .session.history import SessionManager

    if list_sessions:
        sessions = SessionManager().list_sessions()
        if not sessions:
            console.print(
                "[yellow]No saved sessions yet. Run `pr-context chat` to start one.[/yellow]"
            )
            return

        table = Table(title="Saved Sessions", show_header=True, header_style="bold cyan")
        table.add_column("Session ID", style="dim")
        table.add_column("Created")
        table.add_column("Updated")
        table.add_column("Messages")
        table.add_column("Last Prompt")
        for s in sessions:
            table.add_row(
                s["session_id"],
                s.get("created", ""),
                s.get("updated", ""),
                str(s.get("message_count", 0)),
                s.get("last_prompt", ""),
            )
        console.print(table)
        console.print("\n[dim]Resume one with: pr-context chat --session <id>[/dim]")
        return

    provider = (provider or "anthropic").lower()
    if session:
        meta = SessionManager().load_meta(session)
        if meta and meta.get("provider"):
            provider = meta["provider"]

    if provider == "groq":
        key = groq_api_key or os.environ.get("GROQ_API_KEY")
        if not key:
            console.print(
                "[red]Error: Groq API key required. "
                "Set GROQ_API_KEY env var or use --groq-api-key flag.[/red]"
            )
            raise SystemExit(1)
    else:
        key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            console.print(
                "[red]Error: Anthropic API key required. "
                "Set ANTHROPIC_API_KEY env var or use --api-key flag.[/red]"
            )
            raise SystemExit(1)

    from .session.chat import ChatSession

    chat_session = ChatSession(
        key, token, model=model, session_id=session,
        workspace_id=workspace_id, provider=provider,
    )
    chat_session.run()


@cli.command("mcp-server")
@click.option("--host", default="0.0.0.0", show_default=True,
              help="Interface to bind the MCP server to")
@click.option("--port", default=8000, show_default=True, type=int,
              help="Port to bind the MCP server to")
def mcp_server(host: str, port: int) -> None:
    """Run the PR analyzers as MCP tools (used by TrueForge and MCP clients)."""
    from .mcp_server import mcp

    mcp.settings.host = host
    mcp.settings.port = port
    console.print(
        f"[green]PR Context MCP server listening on http://{host}:{port}/mcp "
        "(streamable HTTP)[/green]"
    )
    mcp.run(transport="streamable-http")


def main() -> None:
    """Entry point for the CLI."""
    cli(obj={})


if __name__ == "__main__":
    main()
