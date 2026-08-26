# PR Context Agent — Chat Mode

An opencode-style interactive assistant that helps developers understand any
GitHub pull request through natural-language conversation, powered by Claude
and Anthropic tool calling.

## Quick Start

```bash
# Required: Anthropic API key
export ANTHROPIC_API_KEY="your-anthropic-api-key"

# Optional: GitHub token for private repos / higher rate limits
export GITHUB_TOKEN="your-github-token"

# Start chatting
pr-context chat
```

Try these queries:

```
You: Analyze this PR: https://github.com/internetarchive/openlibrary/pull/12727

You: What's the code quality score?

You: What's the blast radius?

You: Show me the historical patterns

You: Generate a markdown report

You: Is this PR safe to merge?
```

## LLM Providers

The chat is provider-agnostic — pick one with `--provider`:

| Provider | Command | Key | Cost |
| --- | --- | --- | --- |
| **Groq** | `pr-context chat --provider groq` | `GROQ_API_KEY` (console.groq.com/keys) | **Free tier** |
| **Anthropic** | `pr-context chat` | `ANTHROPIC_API_KEY` (console.anthropic.com) | Paid |

- **Groq is free** — great for running the demo without spending anything.
  Default model: `openai/gpt-oss-120b` (override with `--model`).
- Anthropic default model: `claude-sonnet-4-6`. If your key is
  *identity-linked*, also set `ANTHROPIC_WORKSPACE_ID` (or use a "Not linked"
  workspace key).

## Features

- **Natural Language Interface** — ask questions in plain English
- **Agentic Tool Calling** — Claude picks the right analyzer, calls it, and
  iterates until it can answer (multi-turn tool loops supported)
- **Rich Terminal Output** — formatted panels and status lines
- **Session Persistence** — every conversation is saved automatically; resume
  it any time
- **Multiple Output Formats** — markdown, HTML, JSON reports
- **Works without a GitHub token** for public repositories

## Commands Inside the Chat

- `help` — show available commands
- `clear` — reset the current conversation (keeps the session)
- `exit` — quit (session is saved automatically)

## Sessions

Every conversation is saved under a session id printed in the welcome banner.

```bash
# List saved sessions (with the last prompt of each)
pr-context chat --list-sessions

# Resume a conversation
pr-context chat --session sess-abc123

# Start with a specific model
pr-context chat --model claude-sonnet-4-6
```

## How It Works

1. You type a question (e.g. a PR URL to analyze).
2. Claude inspects the available tools and emits one or more `tool_use` blocks
   (`analyze_pr`, `get_code_quality`, `get_blast_radius`, `get_historical`,
   `generate_report`).
3. The agent executes each tool against the GitHub API, feeds the JSON result
   back to Claude, and continues until Claude produces a final answer.

## Example Session

```
$ pr-context chat

╭──────────────────────────────────────────────────────────────╮
│  Welcome                                                     │
│                                                              │
│  PR Context Agent                                            │
│                                                              │
│  Interactive PR analysis assistant.                          │
│  Ask me anything about GitHub pull requests!                 │
│                                                              │
│  Session: sess-1a2b3c4d                                      │
│                                                              │
│  Commands:                                                   │
│    • 'help' - Show available commands                        │
│    • 'clear' - Clear session history                        │
│    • 'exit' - Quit (session saved)                          │
│                                                              │
│  Example:                                                    │
│    Analyze this PR: https://github.com/owner/repo/pull/123  │
╰──────────────────────────────────────────────────────────────╯

You: Analyze this PR: https://github.com/internetarchive/openlibrary/pull/12727

  Calling tool: analyze_pr...

╭──────────────────────────────────────────────────────────────╮
│  PR Context Agent                                            │
│                                                              │
│  ## Analysis Complete                                        │
│                                                              │
│  **PR**: Fix: Make native select visible on focus…           │
│  **Risk Level**: 🟢 LOW (Score: 3/100)                       │
│                                                              │
│  ### Key Findings                                            │
│  - Code complexity: 0/10                                     │
│  - 0 code smells detected                                    │
│  - 0 potential bugs found                                    │
│  - Quality score: 95/100                                     │
│                                                              │
│  ### Recommendations                                         │
│  1. Looks good! No major concerns identified.                │
╰──────────────────────────────────────────────────────────────╯

You: What's the blast radius?

  Calling tool: get_blast_radius...
```

## Troubleshooting

| Message | Fix |
| --- | --- |
| `Error: Anthropic API key required` | `export ANTHROPIC_API_KEY="..."` |
| GitHub 404 / rate limits | Set `GITHUB_TOKEN` for private repos (anonymous is capped at 60 req/hr) |
| `No saved session 'x' found` | The id is wrong — check `pr-context chat --list-sessions` |

## Scripting / Automation

All the analysis logic is available programmatically:

```python
from pr_context.llm.tools import execute_tool

result = execute_tool(
    "analyze_pr",
    {"pr_url": "https://github.com/internetarchive/openlibrary/pull/12727"},
)
print(result)
```

Reports and diagrams can also be written straight from Python via
`pr_context.generators.reports` and `pr_context.generators.diagrams`.