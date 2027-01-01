"""User accounts, kept in a small SQLite database (users.db).

Passwords are stored only as salted hashes, never as plain text.

Manage accounts from the command line:
    python users.py list
    python users.py remove <username>
"""

import hashlib
import os
import secrets
import sqlite3
import sys
from contextlib import closing
from pathlib import Path


def _run(sql: str, *values) -> list[tuple]:
    path = os.getenv("MCP_DB") or Path(__file__).with_name("users.db")
    with closing(sqlite3.connect(path)) as db, db:  # closes the file, saves the change
        db.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password_hash TEXT)")
        return db.execute(sql, values).fetchall()


def _hash(password: str, salt: bytes) -> str:
    return salt.hex() + ":" + hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def create_user(username: str, password: str) -> bool:
    """Returns False if the username is already taken."""
    try:
        _run("INSERT INTO users VALUES (?, ?)", username, _hash(password, secrets.token_bytes(16)))
    except sqlite3.IntegrityError:
        return False
    return True


def password_hash(username: str) -> str | None:
    rows = _run("SELECT password_hash FROM users WHERE username = ?", username)
    return rows[0][0] if rows else None


def check_password(username: str, password: str) -> bool:
    stored = password_hash(username)
    if stored is None:
        return False
    salt = bytes.fromhex(stored.split(":")[0])
    return secrets.compare_digest(_hash(password, salt), stored)


if __name__ == "__main__":
    if sys.argv[1:] == ["list"]:
        print("\n".join(name for (name,) in _run("SELECT username FROM users")) or "No users yet.")
    elif len(sys.argv) == 3 and sys.argv[1] == "remove":
        _run("DELETE FROM users WHERE username = ?", sys.argv[2])
        print(f"Removed {sys.argv[2]}. Their link no longer works.")
    else:
        print(__doc__)
