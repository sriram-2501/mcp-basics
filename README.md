# Restaurant MCP Server with Login

A small [MCP](https://modelcontextprotocol.io) server with three restaurant tools. Only signed-in users can call them. Built for learning how to publish tools and protect them.

**Contents:** [How it works](#how-it-works) · [Quick start](#quick-start) · [Connect Claude Desktop](#connect-claude-desktop) · [Security](#security) · [Add a tool](#add-a-tool)

## How it works

```text
1. Sign up    you      ---  username + password  --->  /login  --->  your MCP link
2. Use tools  Claude   ---  MCP link (has key)   --->  auth.py --->  mcp_server.py
                                                          |
                                                          +--->  401 without a valid key
```

| Term | Meaning |
|---|---|
| **Tool** | A function with a name, typed arguments and a description |
| **MCP server** | Publishes tools |
| **MCP client** | Lists and calls tools, for example Claude Desktop |
| **Key** | Proof of who you are, inside your MCP link |

### The tools

| Tool | Arguments | Returns |
|---|---|---|
| `search_restaurants_by_cuisine` | `cuisine_type` | Restaurants with rating and price |
| `get_specialities` | `query` (cuisine, dish or empty) | Signature dishes and who serves them |
| `check_reservation_availability` | `restaurant_name`, `date`, `party_size` | Whether that date is free |

The data is made up. Availability exists only for **15 to 17 November 2024**, and nothing is booked.

## Quick start

You need Python 3.10 or newer.

**1. Get the code**

```bash
git clone https://github.com/sriram-2501/mcp-basics.git
cd mcp-basics/backend
python -m venv .venv
```

**2. Activate and install**

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

**3. Set the secret**

Make a random text:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Copy `.env.example` to `.env` and paste it in:

```ini
MCP_SECRET=paste-it-here
```

**4. Run the server**

```bash
python mcp_server.py --http
```

**5. Create your account**

Open http://127.0.0.1:8080/login, choose a username and password, and click **Create account**. The page shows your MCP link and the Claude Desktop config. Next time, click **Sign in**.

## Connect Claude Desktop

You need [Node.js](https://nodejs.org). Keep the server running.

1. In Claude Desktop, open **Settings > Developer > Edit Config**.
2. Add the config from your login page. It looks like this:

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

3. Quit Claude Desktop completely and open it again.
4. Ask: "Which Indian restaurants serve biryani?"

## Security

### See it working

| Try | Result |
|---|---|
| Open http://127.0.0.1:8080/mcp without a key | Rejected with `401` |
| Sign in with a wrong password | No link |
| Connect with your link | The three tools appear |
| Remove your account, then try the link again | Rejected with `401` |

### Manage users

```bash
python users.py list
python users.py remove asha
```

Removing a user cancels their link immediately.

### How a key is made and checked

```text
key = username . HMAC-SHA256(secret, username + password hash)
```

The server does not store keys. On each request it calculates the key again and compares. A client can send it in the link (`?key=`) or as a header (`Authorization: Bearer <key>`), which is safer.

### Limits

This is a teaching example meant to run on your own computer.

- **Anyone who can open the login page can create an account.** Limit sign-up before putting it online.
- Accounts are in `users.db`, which free hosting may erase on restart.
- There is no rate limit, password reset or key expiry, and the page shows your password back to you.

A real product would use OAuth.

## Add a tool

Add a function in [backend/mcp_server.py](backend/mcp_server.py):

```python
@mcp.tool()
def count_restaurants(cuisine_type: str) -> int:
    """Count the restaurants for a cuisine."""
    return len(search_restaurants_by_cuisine(cuisine_type))
```

The type hints become the argument schema and the docstring becomes the description. It is protected by the key check automatically. Add its name to `EXPECTED_TOOLS` in [backend/tests/test_mcp_server.py](backend/tests/test_mcp_server.py).

## Tests

From `backend/`:

```bash
pip install pytest
python -m pytest tests
```

## Project layout

```text
backend/
  mcp_server.py   the MCP server and its tools
  login.py        the login page
  users.py        accounts (SQLite, hashed passwords)
  auth.py         keys and the check on each request
  data.py         sample restaurant data
  tests/          tool and security tests
```

Running `python mcp_server.py` without `--http` uses stdio: only the program that started it can talk to it, so no key is needed.
