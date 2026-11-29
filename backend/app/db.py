"""SQLite storage. Never stores audio, transcripts or subtitles - only products, carts, language, consented address."""

import os
import sqlite3
import threading

from .catalog import PRODUCTS

DB_PATH = os.environ.get("BOLO_DB", os.path.join(os.path.dirname(os.path.dirname(__file__)), "bolomangao.db"))
_lock = threading.Lock()


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


_con: sqlite3.Connection | None = None


def get() -> sqlite3.Connection:
    global _con
    if _con is None:
        _con = connect()
        init(_con)
    return _con


def reset(path: str | None = None):
    """For tests: point at a fresh DB."""
    global _con, DB_PATH
    if path:
        DB_PATH = path
    _con = None


def init(con: sqlite3.Connection):
    with _lock:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS products(
              id TEXT PRIMARY KEY, category TEXT, name TEXT, pack_size REAL, unit TEXT,
              price INTEGER, eta_min INTEGER, freshness TEXT);
            CREATE TABLE IF NOT EXISTS sessions(
              device_id TEXT PRIMARY KEY, languages TEXT DEFAULT '', saved_address TEXT);
            """
        )
        cols = [r["name"] for r in con.execute("PRAGMA table_info(cart)").fetchall()]
        if cols and "provider" not in cols:  # older local DB: carts are disposable demo data
            con.execute("DROP TABLE cart")
        con.execute(
            """CREATE TABLE IF NOT EXISTS cart(
              device_id TEXT, product_id TEXT, packs INTEGER, provider TEXT,
              PRIMARY KEY(device_id, product_id))"""
        )
        for p in PRODUCTS:
            con.execute(
                "INSERT OR REPLACE INTO products VALUES(?,?,?,?,?,?,?,?)",
                (
                    p.id,
                    p.category,
                    p.name.en,
                    p.pack_size,
                    p.unit,
                    p.price,
                    p.eta_min,
                    p.freshness.en if p.freshness else None,
                ),
            )
        con.commit()


def get_session_row(device_id: str):
    con = get()
    row = con.execute("SELECT * FROM sessions WHERE device_id=?", (device_id,)).fetchone()
    if not row:
        con.execute("INSERT INTO sessions(device_id) VALUES(?)", (device_id,))
        con.commit()
        row = con.execute("SELECT * FROM sessions WHERE device_id=?", (device_id,)).fetchone()
    return row


def set_languages(device_id: str, languages: list[str]):
    get_session_row(device_id)
    con = get()
    con.execute("UPDATE sessions SET languages=? WHERE device_id=?", (",".join(languages), device_id))
    con.commit()


def set_address(device_id: str, address: str | None):
    get_session_row(device_id)
    con = get()
    con.execute("UPDATE sessions SET saved_address=? WHERE device_id=?", (address, device_id))
    con.commit()
