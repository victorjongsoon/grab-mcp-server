# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

`grab-mcp-server` is an MCP server that autonomously interacts with GrabFood (https://food.grab.com/sg/en/) via a browser agent. It uses:

- **`mcp[cli]`** — official MCP SDK; `FastMCP` is imported from `mcp.server.fastmcp` (NOT the third-party `fastmcp` package)
- **`browser-use`** — browser automation agent driven by an OpenAI model via `browser_use.llm.openai.chat.ChatOpenAI` (browser-use 0.11+ ships its own LLM layer; do NOT use `langchain-openai`)
- **asyncio** — browser actions run synchronously inside each tool call; results returned directly

## Commands

```bash
# Install dependencies (use uv)
uv pip install -r requirements.txt

# Install Playwright browser binaries (one-time)
uv run playwright install chromium

# Test the MCP server interactively via the inspector UI
uv run mcp dev server.py

# Run as a stdio MCP server (for Cursor / Claude Desktop)
python server.py
```

## Connecting to Cursor

Add to `~/.cursor/mcp.json` (or Cursor Settings → MCP):

```json
{
  "mcpServers": {
    "grab": {
      "command": "uv",
      "args": ["run", "python", "server.py"],
      "cwd": "/path/to/grab-mcp-server"
    }
  }
}
```

## Environment Variables

Copy `.env.example` to `.env` and set:

```
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-4o-mini        # optional, any OpenAI chat model
GRAB_DELIVERY_ADDRESS=...       # full street address
GRAB_DELIVERY_UNIT=...          # unit number only
GRAB_DRIVER_NOTE=               # optional
```

## Architecture

### Two-file split

| File | Responsibility |
|------|----------------|
| `server.py` | MCP server: tool definitions, step-progress callbacks, error handling |
| `browser.py` | browser-use agent: opens headed Chrome, runs tasks against GrabFood, returns structured data |

### Critical import note

`FastMCP` must be imported from the **official MCP SDK**:
```python
from mcp.server.fastmcp import FastMCP   # correct
from fastmcp import FastMCP              # wrong — different package, breaks mcp dev
```

### Browser session

`browser-use` 0.11+ uses `BrowserSession` with a `BrowserProfile` and its own LLM classes (not LangChain):
```python
from browser_use import Agent, BrowserSession
from browser_use.browser.profile import BrowserProfile
from browser_use.llm.openai.chat import ChatOpenAI  # NOT langchain_openai

profile = BrowserProfile(headless=False, user_data_dir="./grab_browser_profile")
browser = BrowserSession(browser_profile=profile)
agent = Agent(task=task, llm=llm, browser=browser)
history = await agent.run(max_steps=30)
result = history.final_result()   # returns string; parse with json.loads()
```

### Persistent login session

`grab_browser_profile/` (gitignored) stores the Chrome session on disk. The user only needs to log in to GrabFood once; subsequent runs reuse the saved cookies.

### Tool execution pattern

Tools in `server.py` **await** the browser function directly — no background tasks, no request IDs, no polling:
1. `on_step` callback sends progress updates to the MCP client via `context.info()` and `context.report_progress()`
2. The tool returns the result as a string once the browser agent finishes

### MCP Tools

| Tool | What it does |
|------|--------------|
| `search_item` | Searches GrabFood; returns item names, prices, restaurant URL |
| `inspect_item` | Opens item modal, reads ALL customization options without selecting anything |
| `prepare_order` | Selects customizations, adds to cart, fills delivery details, places the order |

### Ordering flow

```
search_item("chicken burger")
  → returns restaurant URL + matching items

inspect_item(url, item_name)
  → returns customization sections and options

[AI asks user for each choice]

prepare_order(url, name, customizations_json)
  → places order, returns confirmation
```

## Key Design Rules

- `prepare_order` places the order immediately — there is no separate confirmation step.
- Tools await browser functions directly; the MCP response is returned when the browser finishes.
- `browser.py` reads all config (delivery address, model) from environment variables — no hardcoded values.
- Keep `server.py` and `browser.py` decoupled: `server.py` imports from `browser.py`, not the reverse.
