# MCP Basics: a secured restaurant tool server

A small [MCP](https://modelcontextprotocol.io) server with three restaurant tools, protected by API keys. It shows how to publish tools and how to stop strangers from using them.

## How it works

```text
MCP client  --- request + API key --->  auth.py  --->  mcp_server.py  --->  data.py
                                           |
                                           +---> 401 if the key is missing or wrong
```

- A **tool** is a function with a name, typed arguments and a description.
- An **MCP server** publishes tools. An **MCP client** lists and calls them.
- An **API key** is a long secret string. The server accepts only the keys you chose.

## Tools

| Tool | Arguments | Returns |
|---|---|---|
| `search_restaurants_by_cuisine` | `cuisine_type` | Restaurants with rating and price |
| `check_reservation_availability` | `restaurant_name`, `date`, `party_size` | Whether that date is free |
| `get_specialities` | `query` (cuisine, dish or empty) | Signature dishes and who serves them |

All data is sample data in [backend/data.py](backend/data.py). Availability exists only for **2024-11-15 to 2024-11-17**, and nothing is actually booked.

## Setup

You need Python 3.10 or newer.

```bash
git clone https://github.com/manishpolishetty51-pixel/mcp-basics.git
cd mcp-basics/backend
python -m venv .venv
```

Activate the environment:

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

Install the dependencies:

```bash
pip install -r requirements.txt
```

## Create an API key

Make a random key:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Copy `backend/.env.example` to `backend/.env` and paste the key:

```ini
MCP_API_KEYS=paste-your-key-here
```

For several people, give each one their own key, separated by commas. To remove someone's access, delete their key and restart the server. Never commit `.env`.

## Run the server

From `backend/`:

```bash
python mcp_server.py --http
```

It listens at `http://127.0.0.1:8080/mcp`. It will not start without a key.

## Send the key

| Way | How | When to use it |
|---|---|---|
| Header | `Authorization: Bearer <key>` | Preferred |
| URL | `/mcp?key=<key>` | When a client only accepts a URL |

A key in a URL is easy to leak through screenshots, browser history and proxy logs. Over the internet, always use `https`.

## See the security working

With the server running, save this as `client.py`, put your key in it, and run it in a second terminal with the same environment:

```python
import asyncio

from mcp import Client

URL = "http://127.0.0.1:8080/mcp"
KEY = "paste-your-key-here"


async def list_tools(url):
    try:
        async with Client(url) as client:
            print("Allowed:", [t.name for t in (await client.list_tools()).tools])
    except Exception:
        print("Rejected")


async def main():
    await list_tools(URL)                  # no key
    await list_tools(f"{URL}?key=wrong")   # wrong key
    await list_tools(f"{URL}?key={KEY}")   # your key


asyncio.run(main())
```

You should see `Rejected`, `Rejected`, then the three tools. Do not commit the file with your key in it.

## Connect Claude Desktop

### To the server on your laptop

This needs [Node.js](https://nodejs.org). The `mcp-remote` package connects Claude Desktop to your local server and adds the key.

1. Start the server.
2. In Claude Desktop, open **Settings > Developer > Edit Config** and add:

```json
{
  "mcpServers": {
    "restaurant": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-remote",
        "http://127.0.0.1:8080/mcp",
        "--allow-http",
        "--no-oauth",
        "--header",
        "Authorization:${AUTH_HEADER}"
      ],
      "env": { "AUTH_HEADER": "Bearer paste-your-key-here" }
    }
  }
}
```

3. Quit Claude Desktop completely and open it again.
4. Ask: "Which Indian restaurants serve biryani?"

Change the key in the config to a wrong one and restart: the tools disappear.

### To a deployed server

Custom connectors are reached from Anthropic's servers, so the address must be public and use `https`.

1. Add a custom connector in Claude's **Connectors** settings. On Team or Enterprise plans, an owner adds it.
2. Enter `https://your-server/mcp`.
3. Choose **API key** as the sign-in method, sent as `Authorization: Bearer`, and paste the key.

If that option is not offered, choose no sign-in and use `https://your-server/mcp?key=<key>`.

## Deploy

1. Set `MCP_API_KEYS` in your host's environment settings, not in a file.
2. Start with `python mcp_server.py --http --host 0.0.0.0 --port $PORT`.

Every existing client must now send a key, or it gets `401`.

## Without a key: stdio

`python mcp_server.py` (no `--http`) talks to the program that started it and opens no network port, so it needs no key. The included [.mcp.json](.mcp.json) uses this mode with a Windows path.

## Run the tests

From `backend/`:

```bash
pip install pytest
python -m pytest tests
```

## Add your own tool

Add a function in [backend/mcp_server.py](backend/mcp_server.py):

```python
@mcp.tool()
def count_restaurants(cuisine_type: str) -> int:
    """Count the restaurants for a cuisine."""
    return len(search_restaurants_by_cuisine(cuisine_type))
```

The type hints become the argument schema and the docstring becomes the description. Then add the name to `EXPECTED_TOOLS` in [backend/tests/test_mcp_server.py](backend/tests/test_mcp_server.py). The key check covers new tools automatically.

## Project layout

```text
backend/
  mcp_server.py    the MCP server and its tools
  auth.py          the API key check
  data.py          sample restaurant data
  .env.example     where your keys go
  tests/           tool tests and security tests
```

## What this does not cover

API keys identify who may connect. There is no login page, expiry, rate limit or per-tool permission. For user sign-in, MCP supports OAuth.
