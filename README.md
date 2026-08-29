# PR Context Agent

An opencode-style **interactive PR analysis agent** for the terminal. Chat in
plain English about any GitHub pull request and get code-quality, blast-radius,
and historical-pattern insights — powered by an LLM with agentic tool calling.

Built for the **Agent Harness Hackathon**. Zero-cost option available: works
with the **free Groq API tier** — no paid Anthropic credits needed.

[Features](#features) · [Quick start](#quick-start) · [Providers](#providers) ·
[CLI reference](#cli-reference) · [Reports & diagrams](#reports-diagrams) ·
[Architecture](#architecture) · [Development](#development) ·
[Troubleshooting](#troubleshooting)

---

## Features

- 💬 **Natural-language chat** — "Analyze this PR…", "Is this safe to merge?",
  "What's the blast radius?"
- 🛠️ **Agentic tool calling** — the LLM decides which analyzer to invoke and
  iterates (multi-turn tool loops) until it can answer your question
- 🧩 **TrueForge-ready** — the analyzers are exposed as an **MCP server**
  (streamable HTTP) with a ready-made TrueForge agent manifest (`agent.json`);
  `generate_report` is annotated destructive and pauses for human approval
- 🔌 **Pluggable LLM providers** — Anthropic Claude *or* Groq (free tier, no
  billing setup) behind one interface; swap with `--provider groq`
- 📊 **Three analyzers** — code quality (complexity, smells, bugs), blast radius
  (dependencies / affected files), historical patterns (change frequency,
  past bugs, contributors)
- 🚦 **Risk assessment** — low / medium / high risk score with recommendations
- 🔁 **Session persistence** — conversations auto-save and can be resumed
  (`--session`, `--list-sessions`)
- 🗂️ **Reports & diagrams** — markdown / HTML / JSON reports plus Mermaid flow,
  structure, and How/What/Why diagrams
- 🖥️ **Rich TUI** — tables, colored status logs, banners, and an interactive
  output menu; works anonymously on public repos (no GitHub token required)

## Quick Start

```bash
# 1. Install from source
cd pr-context-agent
pip install -e ".[dev]"

# 2a. Groq (free) — recommended, no billing
export GROQ_API_KEY="gsk_..."        # get one: https://console.groq.com/keys
pr-context chat --provider groq

# 2b. Or Anthropic
export ANTHROPIC_API_KEY="sk-ant-..."   # https://console.anthropic.com/
pr-context chat
```

Then try:

```
You: Analyze this PR: https://github.com/internetarchive/openlibrary/pull/12727
You: What's the code quality score?
You: What's the blast radius?
You: Is this PR safe to merge?
You: Generate a markdown report
```

Works on public and private repos. Add `-t <token>` or set `GITHUB_TOKEN` for
private repos / higher GitHub rate limits (anonymous is capped at 60 req/hr).

## Running on TrueForge (the Agent Harness)

PR Context Agent exposes its analyzers as an **MCP server**, so any MCP-compatible
agent harness — including [TrueForge](https://trueforge.dev), the harness this
project is built for — can drive them. The harness runs the agent loop, reaches
the tools over MCP, sandboxes code execution, and pauses for human approval
before `generate_report` writes a file.

```
┌──────────────┐  MCP (streamable HTTP)   ┌─────────────────────────────┐
│  TrueForge   │ ───────────────────────▶ │  pr-context mcp-server      │
│  agent loop  │  list_tools / call_tool  │  analyze_pr                 │
│ approval     │ ◀─────────────────────── │  get_code_quality           │
│ sandbox      │                          │  get_blast_radius           │
│ sessions     │                          │  get_historical             │
└──────────────┘                          │  generate_report (gated)    │
                                          └─────────────────────────────┘
```

### 1. Start the MCP server

```bash
export GITHUB_TOKEN="ghp_..."   # only needed for private repos / history
pr-context mcp-server --port 8000
```

Lists the five analyzers at `http://127.0.0.1:8000/mcp`. Verify it from a second
terminal:

```bash
npx @modelcontextprotocol/inspector   # or any MCP client pointed at that URL
```

### 2. Register the connector in TrueForge

Launch TrueForge (`npx @truefoundry/trueforge`) and either:

- **Settings → Connectors → Add MCP Server** → url `http://127.0.0.1:8000/mcp`, or
- start it with this repo's catalog so the server appears as a preset
  (`trueforge/mcp-catalog.yaml`):

```bash
MCP_CATALOG_PATH=$PWD/trueforge/mcp-catalog.yaml npx @truefoundry/trueforge
```

### 3. Create the agent

`agent.json` in this repo is a ready-made TrueForge agent (model, instructions,
MCP server, skill, sandbox, approval policy). It attaches `pr-context`, requires
human approval for `generate_report` (also annotated `destructive` in the MCP
server, so TrueForge's default `["@write", "@destructive"]` gate pauses for it),
and enables the sandbox + sub-agents. Load it, then ask: *"Analyze this PR:
https://github.com/owner/repo/pull/123"*.

Everything the harness provides — the loop, the tool calls, the approval pause,
session persistence — is TrueForge's; this project supplies the tools it reaches.

## Providers

| Provider | Command | Default model | Cost |
| --- | --- | --- | --- |
| **Groq** | `pr-context chat --provider groq` | `openai/gpt-oss-120b` | **Free tier** |
| **Anthropic** | `pr-context chat` | `claude-sonnet-4-6` | Paid (usage-based) |

- **Groq**: create a free key at https://console.groq.com/keys and set
  `GROQ_API_KEY`. Models are served from fast open-source checkpoints.
- **Anthropic**: set `ANTHROPIC_API_KEY`. If you use an *identity-linked* key
  (the console's "Linked account" option), also set
  `ANTHROPIC_WORKSPACE_ID` to the workspace the key belongs to, or create a
  **"Not linked"** workspace key instead.
- **Any OpenAI-compatible provider** (OpenRouter, GitHub Models, Together, …):
  the `GroqClient` is OpenAI-compatible, so swapping providers is a small
  subclass/factory tweak.

Override the model with `--model`:

```bash
pr-context chat --provider groq --model llama3-70b-8192
pr-context chat --model claude-opus-4-8
```

### Resuming sessions

```bash
pr-context chat --list-sessions     # list saved sessions
pr-context chat --session sess-abc  # resume a session
```

## CLI Reference

```bash
# Full analysis with rich TUI (public repos work without a token)
pr-context analyze https://github.com/internetarchive/openlibrary/pull/12727

# Skip the interactive output menu
pr-context analyze <pr_url> --no-interactive

# Interactive chat (Anthropic)
pr-context chat

# Interactive chat (Groq free tier)
pr-context chat --provider groq

# Run the analyzers as an MCP server (reachable by TrueForge / MCP clients)
pr-context mcp-server --port 8000

# Manage config and analysis history
pr-context config set github-token ghp_xxx
pr-context config list
pr-context history list
pr-context history clear
```

## Reports & Diagrams

After analyzing a PR you can generate:

- **Markdown / HTML / JSON reports** — shareable summaries for the team
- **Flow diagram** — data flow through the changed code
- **Structure diagram** — file/package relationships
- **How / What / Why analysis** — three-angle breakdown of the change

Pick outputs from the interactive menu (Space to select, Enter to confirm) or
generate them programmatically:

```python
from pr_context.llm.tools import execute_tool

result = execute_tool(
    "analyze_pr",
    {"pr_url": "https://github.com/internetarchive/openlibrary/pull/12727"},
)
```

## Example Session

```
You: Analyze this PR: https://github.com/internetarchive/openlibrary/pull/12727

  Calling tool: analyze_pr...

╭──────────────────────────────────────────────────────────────╮
│  PR Context Agent                                            │
│                                                              │
│  ## Analysis Complete                                        │
│                                                              │
│  **PR**: Fix: Make native select visible on focus …          │
│  **Risk Level**: 🟢 LOW (Score: 3/100)                       │
│  ...                                                         │
╰──────────────────────────────────────────────────────────────╯
```

## Architecture

```
User input (natural language)
        │
        ▼
┌────────────────────────────────────────────────┐
│               Chat Session Loop                │
│  ┌──────────┐   tool_use /    ┌────────────┐   │
│  │   LLM    │ ───────────────▶│ Tool Router│   │
│  │ (Anthropic/Groq) ◀──────── │            │   │
│  └────┬─────┘  tool results   └─────┬──────┘   │
│       │                             │          │
│       ▼                             ▼          │
│  Session persistence        ┌─────────────────┐│
│  (JSON on disk)             │    Analyzers    ││
│                             │ code/blast/hist ││
│                             └─────────────────┘│
└───────┬────────────────────────────────────────┘
        ▼
  Response to user (rich TUI)
```

- `pr_context.llm.base.BaseClient` defines the provider-neutral interface
  (`create_message`, `extract_tool_calls`, …).
- `pr_context.llm.client.LLMClient` and `pr_context.llm.groq_client.GroqClient`
  implement it for Anthropic and OpenAI-compatible APIs.
- `pr_context.session.chat` runs the agentic tool loop and persistence — it
  only ever talks to `BaseClient`, so providers never touch session logic.

## Development

```bash
pip install -e ".[dev]"
pytest                  # run tests
ruff check src/ tests/  # lint
mypy src/               # type check
```

Quality gates are enforced in CI (`.github/workflows/ci.yml`):
- **83 unit tests** covering analyzers, both LLM clients, the agentic tool-use
  loop, session persistence, the provider factory, and CLI commands.
- **ruff** and **mypy** clean.

## Project Layout

```
src/pr_context/
├── llm/            # BaseClient interface, Claude + Groq clients, tools, prompts
├── session/        # Chat loop + session persistence
├── analyzers/      # GitHub, code quality, blast radius, historical
├── generators/     # Reports (md/html/json) + Mermaid diagrams
├── utils/          # Config + analysis history
└── cli.py          # Click CLI (analyze, chat, config, history)
```

## Troubleshooting

| Message | Fix |
| --- | --- |
| `Error: Groq API key required` | `export GROQ_API_KEY="gsk_..."` (console.groq.com/keys) |
| `Error: Anthropic API key required` | `export ANTHROPIC_API_KEY="sk-ant-..."` |
| Anthropic `anthropic-workspace-id is required` | Your key is identity-linked; set `ANTHROPIC_WORKSPACE_ID`, or create a "Not linked" workspace key |
| GitHub 404 / rate limits | Set `GITHUB_TOKEN` (anonymous is capped at 60 req/hr) |
| `No saved session 'x' found` | Wrong id — check `pr-context chat --list-sessions` |

## License

MIT