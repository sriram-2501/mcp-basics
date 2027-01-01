# MCP Basics: a secured restaurant tool server

A small [MCP](https://modelcontextprotocol.io) server with three restaurant tools, protected by a login. It shows how to publish tools and how to stop strangers from using them.

## How it works

```text
1. You      ---  create account       --->  /login   --->  your personal MCP link
2. Claude   ---  MCP link (with key)  --->  auth.py  --->  mcp_server.py  --->  data.py
                                              |
                                              +---> 401 if the key is missing or wrong
```

- A **tool** is a function with a name, typed arguments and a description.
- An **MCP server** publishes tools. An **MCP client** lists and calls them.
- A **key** identifies you. The server creates it from your account and a secret only it knows. Accounts are kept in a small SQLite file; keys are not stored.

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

## Set the secret

Copy `backend/.env.example` to `backend/.env` and add a long random text:

```ini
MCP_SECRET=paste-a-long-random-text
```

Make the text with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

## Run the server and create an account

From `backend/`:

```bash
python mcp_server.py --http
```

Open http://127.0.0.1:8080/login, type any username and password, and click **Create account**. The page shows your login and your MCP link. Next time, click **Sign in**.

## Manage users

```bash
python users.py list
python users.py remove asha
```

Removing a user cancels their link immediately. Passwords are stored as hashes in `users.db`, which Git ignores.

## See the security working

| Try | Result |
|---|---|
| Open http://127.0.0.1:8080/mcp without a key | `401`, missing or invalid key |
| Sign in with a wrong password | No link |
| Sign in correctly and connect with your link | The three tools |
| Run `python users.py remove <name>` | That link stops working |

A client can also send the key as a header, `Authorization: Bearer <key>`, which is safer than putting it in the URL.

## Connect Claude Desktop

The login page shows these steps with your own link filled in.

**Server on your laptop** (needs [Node.js](https://nodejs.org)): open **Settings > Developer > Edit Config**, add this, then quit and reopen Claude Desktop.

```json
{
  "mcpServers": {
    "restaurant": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "paste-your-MCP-link-here", "--allow-http", "--no-oauth"]
    }
  }
}
```

**Deployed server:** open Claude's **Connectors** settings, add a custom connector and paste your `https` link. Choose no sign-in, because the key is already in the link. On Team or Enterprise plans, an owner adds the connector.

Then ask: "Which Indian restaurants serve biryani?"

## Before putting it online

This version is meant to run on your own computer. **Anyone who can open the login page can create an account and use the tools.** Before hosting it publicly, limit who can sign up. Free hosting may also erase `users.db` on each restart.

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
  users.py         accounts in SQLite
  auth.py          keys and the check on each request
  login.py         the login page
  data.py          sample restaurant data
  .env.example     where the secret goes
  tests/           tool tests and security tests
```

## What this does not cover

This is a teaching example. There is no key expiry, rate limit, password reset or per-tool permission, and the page shows your password back to you, which a real product would not. A real product would use OAuth. Changing `MCP_SECRET` cancels every key.
