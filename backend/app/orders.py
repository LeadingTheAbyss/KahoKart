"""Order history: every checkout is saved so it can be shown later and placed again in one tap.

Orders belong to a device id. A logged-in person's device id is "user-<id>", so their history follows the account.
"""

import json
import time

from . import db

KEEP = 20  # most recent orders shown


def _init():
    con = db.get()
    con.execute(
        """CREATE TABLE IF NOT EXISTS orders(
          id INTEGER PRIMARY KEY AUTOINCREMENT, device_id TEXT NOT NULL, created_at REAL NOT NULL,
          total INTEGER NOT NULL, items TEXT NOT NULL, groups TEXT NOT NULL)"""
    )
    con.execute("CREATE INDEX IF NOT EXISTS orders_device ON orders(device_id, created_at)")
    con.commit()
    return con


def save(device_id: str, items: list[dict], groups: list[dict], total: int) -> int:
    """items: [{product_id, packs, provider}] to rebuild the cart; groups: what the checkout screen showed."""
    con = _init()
    cur = con.execute(
        "INSERT INTO orders(device_id, created_at, total, items, groups) VALUES(?,?,?,?,?)",
        (device_id, time.time(), total, json.dumps(items), json.dumps(groups, ensure_ascii=False)),
    )
    con.commit()
    return cur.lastrowid


def history(device_id: str) -> list[dict]:
    rows = (
        _init()
        .execute("SELECT * FROM orders WHERE device_id=? ORDER BY created_at DESC, id DESC LIMIT ?", (device_id, KEEP))
        .fetchall()
    )
    return [
        {"id": r["id"], "createdAt": r["created_at"], "total": r["total"], "groups": json.loads(r["groups"])}
        for r in rows
    ]


def items_of(device_id: str, order_id: int) -> list[dict] | None:
    row = _init().execute("SELECT items FROM orders WHERE id=? AND device_id=?", (order_id, device_id)).fetchone()
    return json.loads(row["items"]) if row else None
