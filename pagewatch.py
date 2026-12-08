"""Respectful page change monitor with an allowlist and robots.txt checks."""
import argparse
import hashlib
import os
import sqlite3
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

USER_AGENT = "PageChangeWatch/0.1 (+https://github.com/w1zxt/page-change-watch)"
MAX_BYTES = 2 * 1024 * 1024


class SameHostRedirectHandler(HTTPRedirectHandler):
    """Allow redirects only when the hostname stays the same."""
    def redirect_request(self, request, response, code, message, headers, new_url):
        old_host = urlsplit(request.full_url).hostname
        new_host = urlsplit(new_url).hostname
        if not old_host or old_host.lower() != (new_host or "").lower():
            raise HTTPError(request.full_url, code, "Cross-host redirect blocked", headers, response)
        return super().redirect_request(request, response, code, message, headers, new_url)


_SAFE_OPENER = build_opener(SameHostRedirectHandler())


def safe_open(request: Request, timeout: int):
    return _SAFE_OPENER.open(request, timeout=timeout)


def allowed_url(url: str, allowed_hosts: list[str]) -> bool:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False
    return parsed.hostname.lower() in {host.lower() for host in allowed_hosts}


def content_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def robots_allows(url: str) -> bool:
    parsed = urlsplit(url)
    robots_url = urlunsplit((parsed.scheme, parsed.netloc, "/robots.txt", "", ""))
    request = Request(robots_url, headers={"User-Agent": USER_AGENT})
    try:
        with safe_open(request, timeout=10) as response:
            robots_text = response.read(512_000).decode("utf-8", "replace")
    except HTTPError as exc:
        if exc.code == 404:
            return True
        raise RuntimeError("robots.txt request was rejected; refusing to fetch") from None
    except URLError:
        raise RuntimeError("robots.txt is unavailable; refusing to fetch") from None

    parser = RobotFileParser()
    parser.parse(robots_text.splitlines())
    return parser.can_fetch(USER_AGENT, url)


def fetch_page(url: str) -> bytes:
    if not robots_allows(url):
        raise PermissionError("robots.txt disallows this URL")
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with safe_open(request, timeout=15) as response:
        content = response.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise ValueError("Page exceeds the 2 MiB response limit")
    return content


class StateStore:
    def __init__(self, path: str = "pagewatch.sqlite3"):
        self.path = path
        if path != ":memory:":
            Path(path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS snapshots "
                "(url TEXT PRIMARY KEY, digest TEXT NOT NULL, checked_at REAL NOT NULL)"
            )

    def record(self, url: str, digest: str) -> str:
        now = time.time()
        with sqlite3.connect(self.path) as connection:
            row = connection.execute(
                "SELECT digest FROM snapshots WHERE url=?", (url,)
            ).fetchone()
            if row is None:
                status = "baseline"
                connection.execute(
                    "INSERT INTO snapshots(url, digest, checked_at) VALUES (?, ?, ?)",
                    (url, digest, now),
                )
            elif row[0] != digest:
                status = "changed"
                connection.execute(
                    "UPDATE snapshots SET digest=?, checked_at=? WHERE url=?",
                    (digest, now, url),
                )
            else:
                status = "unchanged"
                connection.execute(
                    "UPDATE snapshots SET checked_at=? WHERE url=?", (now, url)
                )
        return status


def notify_telegram(message: str) -> None:
    token = os.getenv("WATCH_BOT_TOKEN")
    chat_id = os.getenv("WATCH_CHAT_ID")
    if not token or not chat_id:
        return
    data = urlencode({"chat_id": chat_id, "text": message}).encode()
    request = Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=data,
        headers={"User-Agent": USER_AGENT},
    )
    try:
        with urlopen(request, timeout=10):
            pass
    except (HTTPError, URLError):
        print("Telegram notification failed", file=sys.stderr)


def check_once(url: str, store: StateStore) -> str:
    status = store.record(url, content_hash(fetch_page(url)))
    if status == "baseline":
        print(f"Baseline saved: {url}")
    elif status == "changed":
        message = f"Page changed: {url}"
        print(message)
        notify_telegram(message)
    else:
        print(f"No change: {url}")
    return status


def main() -> None:
    parser = argparse.ArgumentParser(description="Monitor changes on allowed public pages")
    parser.add_argument("--url", required=True)
    parser.add_argument("--allow-host", action="append", required=True,
                        help="Exact hostname allowed for fetching; can be repeated")
    parser.add_argument("--db", default="pagewatch.sqlite3")
    parser.add_argument("--interval", type=int, default=300)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()

    if not allowed_url(args.url, args.allow_host):
        parser.error("URL host must exactly match one of the --allow-host values")
    if not args.once and args.interval < 60:
        parser.error("Polling interval must be at least 60 seconds")

    store = StateStore(args.db)
    while True:
        try:
            check_once(args.url, store)
        except Exception as exc:
            print(f"Check failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
