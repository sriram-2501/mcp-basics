"""The HTTP server must turn away anyone without a valid API key."""

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import anyio
import pytest
from mcp import Client

SERVER = Path(__file__).resolve().parent.parent / "mcp_server.py"
KEY = "test-key"


@pytest.fixture(scope="module")
def url():
    """A real server on a free port that accepts only KEY."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    server = subprocess.Popen(
        [sys.executable, str(SERVER), "--http", "--port", str(port)],
        env={**os.environ, "MCP_API_KEYS": KEY},
    )
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            break
        except OSError:
            time.sleep(0.2)

    yield f"http://127.0.0.1:{port}/mcp"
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


def test_no_key_is_rejected(url):
    assert status(url) == 401


def test_wrong_key_is_rejected(url):
    assert status(url + "?key=wrong") == 401
    assert status(url, {"Authorization": "Bearer wrong"}) == 401


def test_key_in_header_is_accepted(url):
    assert status(url, {"Authorization": f"Bearer {KEY}"}) == 200


def test_key_in_url_lets_a_client_use_the_tools(url):
    async def go():
        async with Client(f"{url}?key={KEY}") as client:
            return (await client.list_tools()).tools

    assert len(anyio.run(go)) == 3


def test_server_will_not_start_without_keys():
    result = subprocess.run(
        [sys.executable, str(SERVER), "--http", "--port", "0"],
        env={**os.environ, "MCP_API_KEYS": ""},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode != 0
    assert "MCP_API_KEYS" in result.stderr
