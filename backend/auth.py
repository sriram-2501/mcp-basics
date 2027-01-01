"""API key security: only requests with a valid key reach the MCP server.

A client can send its key in either of two ways:
  * header:  Authorization: Bearer <key>
  * URL:     http://host/mcp?key=<key>
"""

import secrets
from urllib.parse import parse_qs

from starlette.responses import JSONResponse


def _key_from(scope) -> str:
    """The key the client sent, or an empty string."""
    header = dict(scope["headers"]).get(b"authorization", b"").decode("latin-1")
    if header.lower().startswith("bearer "):
        return header[len("bearer "):].strip()
    query = parse_qs(scope["query_string"].decode("latin-1"))
    return query.get("key", [""])[0]


class ApiKeyMiddleware:
    """Sits in front of the MCP app and checks every HTTP request."""

    def __init__(self, app, api_keys: list[str]):
        self.app = app
        self.api_keys = api_keys

    def _is_valid(self, key: str) -> bool:
        # compare_digest takes the same time for right and wrong guesses.
        return any(secrets.compare_digest(key.encode(), valid.encode()) for valid in self.api_keys)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and not self._is_valid(_key_from(scope)):
            response = JSONResponse(
                {"error": "Missing or invalid API key"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
