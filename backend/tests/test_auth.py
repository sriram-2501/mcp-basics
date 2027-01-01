"""The HTTP server must turn away anyone without a valid key, and hand keys only to real users."""

import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import anyio
import pytest
from mcp import Client

SERVER = Path(__file__).resolve().parent.parent / "mcp_server.py"
sys.path.insert(0, str(SERVER.parent))

import auth  # noqa: E402
import users  # noqa: E402

USER, PASSWORD = "asha", "test-password"
SECRET = "test-secret-that-is-long-enough-to-use"
ENV = {**os.environ, "MCP_SECRET": SECRET, "PUBLIC_URL": "", "RENDER_EXTERNAL_URL": ""}


@pytest.fixture(scope="module")
def url(tmp_path_factory):
    """A real server on a free port, with its own empty database and one account."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    server = subprocess.Popen(
        [sys.executable, str(SERVER), "--http", "--port", str(port)],
        env={**ENV, "MCP_DB": str(tmp_path_factory.mktemp("db") / "users.db")},
    )
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            break
        except OSError:
            time.sleep(0.2)

    address = f"http://127.0.0.1:{port}/mcp"
    assert sign_in(address, USER, PASSWORD, action="create")[0] == 200
    yield address
    server.terminate()
    server.wait()


def status(url, headers=None):
    """The HTTP status of an MCP `initialize` request."""
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}},
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


def sign_in(url, username, password, action="signin"):
    """Submit the login form. Returns (status, page)."""
    body = urllib.parse.urlencode({"username": username, "password": password, "action": action}).encode()
    try:
        with urllib.request.urlopen(url.replace("/mcp", "/login"), body, timeout=10) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def link_for(url):
    """Sign in as the test user and read the MCP link from the page."""
    page = sign_in(url, USER, PASSWORD)[1]
    return re.search(r'<pre id="link">(.*?)</pre>', page).group(1)


def test_no_key_is_rejected(url):
    assert status(url) == 401


def test_made_up_key_is_rejected(url):
    assert status(url + "?key=wrong") == 401
    assert status(url, {"Authorization": f"Bearer {USER}.0000"}) == 401


def test_login_page_is_open_to_everyone(url):
    with urllib.request.urlopen(url.replace("/mcp", "/login"), timeout=10) as response:
        assert response.status == 200


def test_wrong_password_gets_no_link(url):
    code, page = sign_in(url, USER, "guess")
    assert code == 401
    assert "?key=" not in page


def test_link_from_login_lets_a_client_use_the_tools(url):
    link = link_for(url)

    async def go():
        async with Client(link) as client:
            return (await client.list_tools()).tools

    assert len(anyio.run(go)) == 3


def test_key_from_login_works_as_a_header(url):
    key = link_for(url).split("?key=")[1]
    assert status(url, {"Authorization": f"Bearer {key}"}) == 200


def test_anyone_can_create_an_account_and_sees_their_password(url):
    code, page = sign_in(url, "ravi", "ravi-password", action="create")
    assert code == 200
    assert "ravi-password" in page


def test_a_taken_username_is_refused(url):
    code, page = sign_in(url, USER, "someone-else", action="create")
    assert code == 409
    assert "?key=" not in page


def test_removing_a_user_cancels_their_key(monkeypatch, tmp_path):
    monkeypatch.setenv("MCP_SECRET", SECRET)
    monkeypatch.setenv("MCP_DB", str(tmp_path / "users.db"))
    users.create_user(USER, PASSWORD)
    key = auth.make_key(USER)
    assert auth.is_valid_key(key)
    users._run("DELETE FROM users WHERE username = ?", USER)
    assert not auth.is_valid_key(key)


def test_password_is_not_stored_as_plain_text(monkeypatch, tmp_path):
    monkeypatch.setenv("MCP_DB", str(tmp_path / "users.db"))
    users.create_user(USER, PASSWORD)
    assert PASSWORD.encode() not in (tmp_path / "users.db").read_bytes()


def test_server_will_not_start_without_a_secret():
    result = subprocess.run(
        [sys.executable, str(SERVER), "--http", "--port", "0"],
        env={**ENV, "MCP_SECRET": ""},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode != 0
    assert "MCP_SECRET" in result.stderr
