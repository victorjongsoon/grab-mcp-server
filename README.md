# GrabFood MCP Server

An MCP (Model Context Protocol) server that lets AI assistants autonomously order food from GrabFood — just by asking.

> "I'm hungry, order me a Big Mac from McDonald's"

...and watch a real browser open, search GrabFood, select your customizations, and place the order.

---

## Demo

[![Watch the demo](https://img.youtube.com/vi/gOBQ7tbcQWo/maxresdefault.jpg)](https://www.youtube.com/watch?v=gOBQ7tbcQWo)

---

## What It Does

This project connects your AI assistant (Claude, Cursor, etc.) to GrabFood via a live browser agent. The AI can:

1. **Search** — finds matching restaurants and menu items
2. **Inspect** — reads all customization options for an item (size, add-ons, drinks, etc.)
3. **Order** — selects your choices, fills in delivery details, and places the order

The browser runs in **headed mode** so you can see everything happening in real time.

---

## Architecture

```
You (AI chat)
    │
    ▼
MCP Tools (server.py)
    │
    ▼
Browser Agent (browser.py)  ←  OpenAI model
    │
    ▼
Headed Chrome  →  food.grab.com/sg/en
```

| File | Role |
|------|------|
| `server.py` | MCP server — tool definitions, async orchestration |
| `browser.py` | Browser agent — Chrome automation against GrabFood |

---

## Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) (recommended) or pip
- An [OpenAI API key](https://platform.openai.com/api-keys)
- Cursor, Claude Desktop, or the `mcp dev` inspector

---

## Setup

**1. Clone the repo**
```bash
git clone https://github.com/your-username/grab-mcp-server.git
cd grab-mcp-server
```

**2. Create a virtual environment and install dependencies**
```bash
uv venv
uv pip install -r requirements.txt
```

**3. Install the Chromium browser**
```bash
uv run playwright install chromium
```

**4. Configure your environment**
```bash
cp .env.example .env
```

Edit `.env` and fill in:
- `OPENAI_API_KEY` — your OpenAI key
- `GRAB_DELIVERY_ADDRESS` — your full street address
- `GRAB_DELIVERY_UNIT` — your unit number
- `OPENAI_MODEL` — optional, defaults to `gpt-4o-mini`

---

## Running

### Option A — MCP Inspector (easiest way to test)

```bash
uv run mcp dev server.py
```

Opens a UI at `http://localhost:5173`. Use the Tools panel to call any tool directly.

### Option B — Cursor

Add to `~/.cursor/mcp.json`:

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

Restart Cursor, then just chat naturally: *"Order me a chicken burger from the nearest restaurant"*

### Option C — Claude Desktop

Add to `claude_desktop_config.json` (`%APPDATA%\Claude\` on Windows, `~/Library/Application Support/Claude/` on macOS):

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

---

## First Run — Logging In

On first run, a Chrome window will open. If you're not already logged in to GrabFood, log in manually in the browser window. Your session is saved to `grab_browser_profile/` (gitignored) — you won't need to log in again on subsequent runs.

---

## How It Works

The AI follows this flow for every order:

```
search_item("chicken burger")
  → returns: restaurant name, item name, price, restaurant URL

inspect_item(restaurant_url, item_name)
  → returns: all customization sections and options

[AI asks you for each customization choice]

prepare_order(restaurant_url, item_name, customizations)
  → selects options, adds to cart, fills delivery details, places order
  → returns: order confirmation number and summary
```

---

## Tools

| Tool | What it does |
|------|-------------|
| `search_item(search_term)` | Searches GrabFood and returns matching items with prices |
| `inspect_item(item_url, item_name)` | Returns all customization options for an item |
| `prepare_order(item_url, item_name, customizations_json)` | Places the order end-to-end |

---

## Built With

- [browser-use](https://github.com/browser-use/browser-use) — AI browser automation
- [MCP (Model Context Protocol)](https://modelcontextprotocol.io) — AI tool protocol by Anthropic
- [OpenAI](https://platform.openai.com) — powers the browser agent
- [Playwright](https://playwright.dev) — browser automation engine
