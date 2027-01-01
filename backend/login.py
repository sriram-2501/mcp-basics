"""The login page: sign in or create an account, and get a personal MCP link."""

import asyncio
import json
import os
from html import escape
from urllib.parse import parse_qs, quote

from starlette.requests import Request
from starlette.responses import HTMLResponse

from auth import make_key
from users import check_password, create_user

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Restaurant MCP</title>
<style>
  body { font: 15px/1.5 system-ui, sans-serif; background: #f5f3ee; color: #1d1d1b; margin: 0; padding: 40px 16px; }
  main { max-width: 560px; margin: auto; background: #fff; border: 1px solid #e3e0d6; border-radius: 14px; padding: 28px; }
  h1 { font-size: 20px; margin: 0 0 4px; }
  h2 { font-size: 15px; margin: 24px 0 6px; }
  label { display: block; margin: 14px 0 4px; font-weight: 600; }
  input { width: 100%; box-sizing: border-box; padding: 10px; border: 1px solid #ccc8bc; border-radius: 8px; font: inherit; }
  button { margin-top: 16px; padding: 10px 18px; border: 0; border-radius: 8px; background: #c8501e; color: #fff; font: inherit; cursor: pointer; }
  pre { background: #f5f3ee; border-radius: 8px; padding: 12px; white-space: pre-wrap; word-break: break-all; font-size: 13px; }
  .error { color: #b3261e; }
  .muted { color: #6f6c63; }
  .check { font-weight: 400; display: flex; gap: 6px; align-items: center; }
  .check input { width: auto; }
  button.second { margin-left: 8px; background: #fff; color: #c8501e; border: 1px solid #c8501e; }
</style>
</head>
<body><main>__BODY__</main></body>
</html>"""

FORM = """<h1>Restaurant MCP</h1>
<p class="muted">Sign in, or create an account, to get your personal MCP link.</p>
__ERROR__
<form method="post">
  <label for="username">Username</label>
  <input id="username" name="username" autocomplete="username" maxlength="50" required autofocus>
  <label for="password">Password</label>
  <input id="password" name="password" type="password" autocomplete="off" maxlength="100" required>
  <label class="check"><input type="checkbox" onclick="password.type = this.checked ? 'text' : 'password'"> Show password</label>
  <button name="action" value="signin">Sign in</button>
  <button name="action" value="create" class="second">Create account</button>
</form>"""


def _page(body: str, status: int = 200) -> HTMLResponse:
    # no-store: the browser must not keep a copy of a page that shows a key.
    return HTMLResponse(PAGE.replace("__BODY__", body), status, headers={"Cache-Control": "no-store"})


def _public_url(request: Request) -> str:
    """The address users reach this server at. Render sets RENDER_EXTERNAL_URL itself."""
    url = os.getenv("PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL")
    return (url or f"{request.url.scheme}://{request.url.netloc}").rstrip("/")


def _result(username: str, password: str, link: str) -> str:
    if link.startswith("https://"):
        how = "<p>In Claude, open <b>Connectors</b>, add a custom connector and paste the link.</p>"
    else:
        # Connectors cannot reach your own computer, so Claude Desktop uses a bridge.
        config = {"mcpServers": {"restaurant": {
            "command": "npx",
            "args": ["-y", "mcp-remote", link, "--allow-http", "--no-oauth"],
        }}}
        how = (
            "<p>In Claude Desktop, open <b>Settings &gt; Developer &gt; Edit Config</b>, "
            "add this and restart the app.</p>"
            f'<pre id="config">{escape(json.dumps(config, indent=2))}</pre>'
        )
    return f"""<h1>Signed in as {escape(username)}</h1>
<h2>Your login</h2>
<pre>Username: {escape(username)}
Password: {escape(password)}</pre>
<h2>Your MCP link</h2>
<pre id="link">{escape(link)}</pre>
<button onclick="navigator.clipboard.writeText(document.getElementById('link').textContent); this.textContent='Copied'">Copy link</button>
<h2>Connect Claude</h2>
{how}
<p class="muted">The link works like a password. Do not share it or show it on screen.</p>"""


async def login_page(request: Request) -> HTMLResponse:
    if request.method == "GET":
        return _page(FORM.replace("__ERROR__", ""))

    form = parse_qs((await request.body()).decode())
    username = form.get("username", [""])[0].strip()
    password = form.get("password", [""])[0]

    def failed(message: str, status: int) -> HTMLResponse:
        return _page(FORM.replace("__ERROR__", f'<p class="error">{message}</p>'), status)

    if not username or not password or len(username) > 50 or len(password) > 100:
        return failed("Enter a username and a password.", 400)
    if form.get("action") == ["create"]:
        if not create_user(username, password):
            return failed("That username is taken.", 409)
    elif not check_password(username, password):
        await asyncio.sleep(1)  # slows down password guessing
        return failed("Wrong username or password.", 401)

    link = f"{_public_url(request)}/mcp?key={quote(make_key(username))}"
    return _page(_result(username, password, link))
