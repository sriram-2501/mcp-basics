"""Security: personal keys, and the check on every request.

A user signs in at /login and gets a personal key. A client sends it either way:
  * header:  Authorization: Bearer <key>
  * URL:     http://host/mcp?key=<key>
"""

import hashlib
import hmac
import os
import secrets
from urllib.parse import parse_qs

from starlette.responses import JSONResponse

from users import password_hash

LOGIN_PATH = "/login"  # the only page that needs no key


def make_key(username: str) -> str:
    """The user's key: their name, signed with a secret only the server knows.

    The key itself is not stored. Removing the user cancels it.
    """
    message = f"{username}:{password_hash(username)}"
    signature = hmac.new(os.environ["MCP_SECRET"].encode(), message.encode(), hashlib.sha256)
    return f"{username}.{signature.hexdigest()}"


def is_valid_key(key: str) -> bool:
    username = key.rpartition(".")[0]
    if password_hash(username) is None:
        return False
    # compare_digest takes the same time for right and wrong guesses.
    return secrets.compare_digest(key.encode(), make_key(username).encode())


def _key_from(scope) -> str:
    """The key the client sent, or an empty string."""
    header = dict(scope["headers"]).get(b"authorization", b"").decode("latin-1")
    if header.lower().startswith("bearer "):
        return header[len("bearer "):].strip()
    query = parse_qs(scope["query_string"].decode("latin-1"))
    return query.get("key", [""])[0]


class KeyCheck:
    """Sits in front of the server and checks every HTTP request."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"] != LOGIN_PATH and not is_valid_key(_key_from(scope)):
            response = JSONResponse(
                {"error": f"Missing or invalid key. Sign in at {LOGIN_PATH} to get yours."},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
