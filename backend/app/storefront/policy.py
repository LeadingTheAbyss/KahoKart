"""Access policy for storefront reading. Everything here exists to make the reader a polite, honest visitor:

- identify honestly (no spoofed user agent, no stealth tooling)
- obey robots.txt (a robots.txt that is unreachable, 401/403 or 5xx means: do NOT fetch)
- rate limit per host
- stop at the first sign of blocking (403/429, bot challenge, CAPTCHA) and remember it: no retries, no workarounds
"""

import re
import time
import urllib.error
import urllib.request
import urllib.robotparser
from urllib.parse import urlparse

from .. import db

UA = "BoloMangaoResearch/0.1 (local academic prototype; honours robots.txt)"
MIN_INTERVAL_S = float(__import__("os").environ.get("STOREFRONT_MIN_INTERVAL", "8"))
BLOCK_BACKOFF_S = 24 * 3600
_CHALLENGE = re.compile(
    r"captcha|verify you are human|access denied|are you a robot|unusual traffic|challenge-platform|awswaf|_incapsula_|px-captcha",
    re.I,
)


class StorefrontBlocked(Exception):
    """The site refused or challenged automated access. We stop; we never try to get around it."""


class RobotsDisallowed(Exception):
    pass


def _host(url: str) -> str:
    return urlparse(url).netloc.lower()


def _ensure_tables():
    con = db.get()
    con.execute("CREATE TABLE IF NOT EXISTS storefront_block(host TEXT PRIMARY KEY, until_ts REAL, reason TEXT)")
    con.commit()


class Policy:
    def __init__(self, min_interval: float = MIN_INTERVAL_S):
        self.min_interval = min_interval
        self._robots: dict[str, tuple[float, urllib.robotparser.RobotFileParser | None, str]] = {}
        self._last: dict[str, float] = {}
        _ensure_tables()

    # ---- robots.txt ----
    def _load_robots(self, host: str, scheme: str = "https"):
        cached = self._robots.get(host)
        if cached and time.time() - cached[0] < 24 * 3600:
            return cached
        url = f"{scheme}://{host}/robots.txt"
        rp: urllib.robotparser.RobotFileParser | None = None
        note = ""
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=15) as r:
                body = r.read().decode("utf-8", "replace")
            rp = urllib.robotparser.RobotFileParser()
            rp.parse(body.splitlines())
            note = "robots.txt read"
        except urllib.error.HTTPError as e:
            if e.code == 404:
                rp = urllib.robotparser.RobotFileParser()
                rp.parse([])  # no robots.txt: everything allowed (RFC 9309)
                note = "no robots.txt (404)"
            else:
                note = f"robots.txt returned HTTP {e.code}: treated as access refused"
        except Exception as e:  # network error: be conservative
            note = f"robots.txt unreachable ({type(e).__name__}): treated as access refused"
        self._robots[host] = (time.time(), rp, note)
        return self._robots[host]

    def robots_status(self, url: str) -> dict:
        host = _host(url)
        _, rp, note = self._load_robots(host)
        return {"host": host, "note": note, "allowed": bool(rp and rp.can_fetch(UA, url))}

    def assert_allowed(self, url: str):
        self.assert_not_blocked(url)
        st = self.robots_status(url)
        if not st["allowed"]:
            raise RobotsDisallowed(
                f"{url}: {st['note'] if not st['allowed'] and 'refused' in st['note'] else 'disallowed by robots.txt'}"
            )

    # ---- blocked-host memory ----
    def assert_not_blocked(self, url: str):
        row = db.get().execute("SELECT until_ts, reason FROM storefront_block WHERE host=?", (_host(url),)).fetchone()
        if row and row["until_ts"] > time.time():
            raise StorefrontBlocked(f"{_host(url)} previously refused automated access ({row['reason']}); not retrying")

    def mark_blocked(self, url: str, reason: str):
        db.get().execute(
            "INSERT OR REPLACE INTO storefront_block VALUES(?,?,?)", (_host(url), time.time() + BLOCK_BACKOFF_S, reason)
        )
        db.get().commit()

    # ---- pacing ----
    def wait_turn(self, url: str):
        host = _host(url)
        gap = time.time() - self._last.get(host, 0)
        if gap < self.min_interval:
            time.sleep(self.min_interval - gap)
        self._last[host] = time.time()

    # ---- response inspection ----
    def inspect(self, url: str, status: int | None, html: str):
        """Raise StorefrontBlocked (and remember it) on any refusal or bot challenge."""
        reason = None
        if status in (401, 403, 429):
            reason = f"HTTP {status}"
        elif status == 202 and len(html.strip()) < 300:
            reason = "HTTP 202 with empty body (bot challenge)"
        elif _CHALLENGE.search(html[:20000]) and len(html) < 60000:
            reason = "CAPTCHA / bot-challenge page"
        if reason:
            self.mark_blocked(url, reason)
            raise StorefrontBlocked(f"{_host(url)}: {reason}")
