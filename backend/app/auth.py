"""Accounts: sign up / log in with a phone number and password, or with Google.

Passwords are stored only as salted PBKDF2-SHA256 hashes. Sessions are random bearer tokens kept in SQLite.
A logged-in person's cart and language follow their account (device id "user-<id>") instead of one browser.
"""

import hashlib
import hmac
import os
import re
import secrets
import time
from typing import Optional

import httpx

from . import db

ITERATIONS = 200_000
TOKEN_TTL_S = 60 * 60 * 24 * 30  # 30 days


class AuthError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def _init():
    con = db.get()
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT NOT NULL UNIQUE,
          pw_hash TEXT NOT NULL, salt TEXT NOT NULL, created_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS auth_tokens(
          token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires_at REAL NOT NULL);
        """
    )
    cols = {r["name"] for r in con.execute("PRAGMA table_info(users)")}
    if "email" not in cols:
        con.execute("ALTER TABLE users ADD COLUMN email TEXT")
    if "google_sub" not in cols:
        con.execute("ALTER TABLE users ADD COLUMN google_sub TEXT")
        con.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_google_sub ON users(google_sub)")
    con.commit()
    return con


def _hash(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS).hex()


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        raise AuthError(400, "Enter a valid 10-digit mobile number.")
    return digits


def _public(row) -> dict:
    # Google accounts have no phone; their phone column holds a unique "g:<sub>" placeholder
    phone = row["phone"] if not row["phone"].startswith("g:") else None
    return {
        "id": row["id"],
        "name": row["name"],
        "phone": phone,
        "email": row["email"],
        "deviceId": f"user-{row['id']}",
    }


def _issue(con, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    con.execute("INSERT INTO auth_tokens VALUES(?,?,?)", (token, user_id, time.time() + TOKEN_TTL_S))
    con.commit()
    return token


def signup(name: str, phone: str, password: str) -> dict:
    name = (name or "").strip()
    if not 2 <= len(name) <= 60:
        raise AuthError(400, "Please enter your name.")
    phone = normalize_phone(phone)
    if len(password or "") < 6:
        raise AuthError(400, "Password must be at least 6 characters.")
    con = _init()
    if con.execute("SELECT 1 FROM users WHERE phone=?", (phone,)).fetchone():
        raise AuthError(409, "An account with this number already exists. Please log in.")
    salt = secrets.token_hex(16)
    cur = con.execute(
        "INSERT INTO users(name, phone, pw_hash, salt, created_at) VALUES(?,?,?,?,?)",
        (name, phone, _hash(password, salt), salt, time.time()),
    )
    con.commit()
    row = con.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
    return {"token": _issue(con, row["id"]), "user": _public(row)}


def login(phone: str, password: str) -> dict:
    con = _init()
    try:
        phone = normalize_phone(phone)
    except AuthError:
        raise AuthError(401, "Wrong mobile number or password.") from None
    row = con.execute("SELECT * FROM users WHERE phone=?", (phone,)).fetchone()
    if not row or not hmac.compare_digest(row["pw_hash"], _hash(password or "", row["salt"])):
        raise AuthError(401, "Wrong mobile number or password.")
    return {"token": _issue(con, row["id"]), "user": _public(row)}


def user_for(token: Optional[str]) -> Optional[dict]:
    if not token:
        return None
    con = _init()
    row = con.execute(
        "SELECT u.* FROM auth_tokens t JOIN users u ON u.id=t.user_id WHERE t.token=? AND t.expires_at>?",
        (token, time.time()),
    ).fetchone()
    return _public(row) if row else None


def logout(token: Optional[str]) -> None:
    if token:
        con = _init()
        con.execute("DELETE FROM auth_tokens WHERE token=?", (token,))
        con.commit()


# ---------- Google sign-in ----------
GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


def google_client_id() -> Optional[str]:
    return os.getenv("GOOGLE_CLIENT_ID") or None


def verify_google_token(credential: str) -> dict:
    """Check a Google ID token with Google's tokeninfo endpoint and return its claims."""
    client_id = google_client_id()
    if not client_id:
        raise AuthError(503, "Google sign-in is not set up on this server.")
    try:
        r = httpx.get("https://oauth2.googleapis.com/tokeninfo", params={"id_token": credential}, timeout=10)
    except httpx.HTTPError:
        raise AuthError(502, "Couldn't reach Google. Please try again.") from None
    if r.status_code != 200:
        raise AuthError(401, "Google sign-in failed. Please try again.")
    claims = r.json()
    if claims.get("aud") != client_id or claims.get("iss") not in GOOGLE_ISSUERS:
        raise AuthError(401, "This Google sign-in was not meant for this site.")
    if int(claims.get("exp", 0)) < time.time():
        raise AuthError(401, "Google sign-in expired. Please try again.")
    return claims


def google_login(credential: str) -> dict:
    claims = verify_google_token(credential or "")
    sub = claims.get("sub")
    if not sub:
        raise AuthError(401, "Google sign-in failed. Please try again.")
    email = claims.get("email") if str(claims.get("email_verified")).lower() == "true" else None
    name = (claims.get("name") or (email or "").split("@")[0] or "Friend").strip()[:60]
    con = _init()
    row = con.execute("SELECT * FROM users WHERE google_sub=?", (sub,)).fetchone()
    if row:
        con.execute("UPDATE users SET name=?, email=? WHERE id=?", (name, email, row["id"]))
        con.commit()
        row = con.execute("SELECT * FROM users WHERE id=?", (row["id"],)).fetchone()
    else:
        cur = con.execute(
            "INSERT INTO users(name, phone, pw_hash, salt, created_at, email, google_sub) VALUES(?,?,?,?,?,?,?)",
            (name, f"g:{sub}", "", "", time.time(), email, sub),
        )
        con.commit()
        row = con.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
    return {"token": _issue(con, row["id"]), "user": _public(row)}
