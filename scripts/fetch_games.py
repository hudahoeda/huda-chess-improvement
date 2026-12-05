#!/usr/bin/env python3
"""Download chess.com game archives for a player into data/archives/YYYY-MM.json.

Uses the public chess.com API (no login). Past months are only fetched once;
the current and previous month are always refreshed.

Usage: python3 scripts/fetch_games.py [username]
"""
import json
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "archives"
UA = "chess-improvement-script/1.0"
USERNAME = sys.argv[1] if len(sys.argv) > 1 else "hudahoeda"


def get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    base = f"https://api.chess.com/pub/player/{USERNAME}"
    archives = get(f"{base}/games/archives")["archives"]

    today = date.today()
    prev = date(today.year - (today.month == 1), (today.month - 2) % 12 + 1, 1)
    fresh = {f"{today:%Y-%m}", f"{prev:%Y-%m}"}

    fetched = 0
    for url in archives:
        y, m = url.rstrip("/").split("/")[-2:]
        key = f"{y}-{m}"
        path = OUT / f"{key}.json"
        if path.exists() and key not in fresh:
            continue
        games = get(url)["games"]
        path.write_text(json.dumps(games, separators=(",", ":")))
        fetched += 1
        print(f"{key}: {len(games)} games")
        time.sleep(0.3)  # be polite to the API

    (ROOT / "data" / "stats.json").write_text(json.dumps(get(f"{base}/stats"), indent=2))
    print(f"done: {fetched} month(s) fetched, {len(archives)} total")


if __name__ == "__main__":
    main()
