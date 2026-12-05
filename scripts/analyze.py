#!/usr/bin/env python3
"""Analyze downloaded chess.com games and write reports/latest.md + data/ratings_monthly.csv.

Run scripts/fetch_games.py first. Stdlib only.

Usage: python3 scripts/analyze.py [username] [--months N]   (N = window for deep dive, default 12)
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCH = ROOT / "data" / "archives"
TZ = timezone(timedelta(hours=7))  # WIB (Jakarta)
SESSION_GAP = 45 * 60  # seconds between games that still count as one session

USER = "hudahoeda"
MONTHS = 12

CLK = re.compile(r"\[%clk (\d+):(\d+):([\d.]+)\]")
DRAWS = {"agreed", "repetition", "stalemate", "insufficient", "50move", "timevsinsufficient"}


def load_games() -> list[dict]:
    games = []
    for f in sorted(ARCH.glob("*.json")):
        for g in json.loads(f.read_text()):
            if g.get("rules") != "chess":
                continue
            color = "white" if g["white"]["username"].lower() == USER else "black"
            opp = "black" if color == "white" else "white"
            me, them = g[color], g[opp]
            res = me["result"]
            outcome = "W" if res == "win" else "D" if res in DRAWS else "L"
            how = them["result"] if outcome == "W" else res  # how the loser lost
            games.append({
                "end": g["end_time"], "tc": g["time_control"], "cls": g["time_class"],
                "rated": g.get("rated", False), "color": color, "rating": me["rating"],
                "opp": them["rating"], "outcome": outcome, "how": how,
                "eco": g.get("eco", ""), "pgn": g.get("pgn", ""), "url": g["url"],
                "acc": (g.get("accuracies") or {}).get(color),
            })
    games.sort(key=lambda x: x["end"])
    return games


def score(gs) -> float:
    return sum(1 if g["outcome"] == "W" else 0.5 if g["outcome"] == "D" else 0 for g in gs) / len(gs) if gs else 0


def wdl(gs) -> str:
    c = Counter(g["outcome"] for g in gs)
    return f"{c['W']}/{c['D']}/{c['L']}"


def pct(x) -> str:
    return f"{100 * x:.0f}%"


def opening_family(url: str) -> str:
    slug = url.rsplit("/", 1)[-1]
    words = []
    for w in slug.split("-"):
        if re.match(r"^\d", w):
            break
        words.append(w)
        if w in {"Opening", "Defense", "Game", "Attack", "Gambit", "System"} and len(words) >= 2:
            break
    return " ".join(words) or "?"


def clock_stats(g) -> dict | None:
    """Return my average seconds per move and clock left at end, from PGN clocks."""
    clocks = [int(h) * 3600 + int(m) * 60 + float(s) for h, m, s in CLK.findall(g["pgn"])]
    if len(clocks) < 10:
        return None
    base, _, inc = g["tc"].partition("+")
    base, inc = float(base), float(inc or 0)
    mine = clocks[0::2] if g["color"] == "white" else clocks[1::2]
    prev, used = base, []
    for c in mine:
        used.append(max(prev - c + inc, 0))
        prev = c
    return {"avg": sum(used) / len(used), "left": mine[-1], "base": base, "moves": len(mine)}


def sessions(gs):
    out, cur = [], []
    for g in gs:
        if cur and g["end"] - cur[-1]["end"] > SESSION_GAP:
            out.append(cur)
            cur = []
        cur.append(g)
    if cur:
        out.append(cur)
    return out


def table(headers, rows) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return lines


def tilt_section(gs, label) -> list[str]:
    after = defaultdict(list)
    by_idx = defaultdict(list)
    for s in sessions(gs):
        streak = 0
        for i, g in enumerate(s):
            by_idx[min(i + 1, 6)].append(g)
            if i > 0:
                prev = s[i - 1]["outcome"]
                after["after a win" if prev == "W" else "after a draw" if prev == "D" else "after a loss"].append(g)
                if streak >= 2:
                    after["after 2+ losses in a row"].append(g)
            streak = streak + 1 if g["outcome"] == "L" else 0
    out = [f"**{label}: score by situation (same session, <{SESSION_GAP // 60} min gap)**", ""]
    out += table(["Situation", "Games", "Score"],
                 [[k, len(v), pct(score(v))] for k, v in after.items()])
    out += ["", f"**{label}: score by game number in session**", ""]
    out += table(["Game #", "Games", "Score"],
                 [[("6+" if k == 6 else k), len(v), pct(score(v))] for k, v in sorted(by_idx.items())])
    return out


def parse_args() -> None:
    global USER, MONTHS
    argv = sys.argv[1:]
    if "--months" in argv:
        i = argv.index("--months")
        MONTHS = int(argv[i + 1])
        del argv[i:i + 2]
    if argv:
        USER = argv[0].lower()


def main() -> None:
    parse_args()
    games = load_games()
    rated = [g for g in games if g["rated"]]
    stats = json.loads((ROOT / "data" / "stats.json").read_text())
    now = datetime.now(TZ)
    cutoff = (now - timedelta(days=30 * MONTHS)).timestamp()
    L = [f"# Chess report for {USER}", "", f"Generated {now:%Y-%m-%d %H:%M} WIB from {len(games)} games. "
         f"Deep-dive window: last {MONTHS} months.", ""]

    # 1. Current ratings
    L += ["## 1. Ratings now", ""]
    rows = []
    for k in ["chess_rapid", "chess_blitz", "chess_bullet", "chess_daily"]:
        if k in stats:
            s = stats[k]
            r = s["record"]
            best = datetime.fromtimestamp(s["best"]["date"], TZ).strftime("%Y-%m") if "best" in s else "-"
            rows.append([k.split("_")[1], s["last"]["rating"], s.get("best", {}).get("rating", "-"), best,
                         f"{r['win']}/{r.get('draw', 0)}/{r['loss']}"])
    L += table(["Mode", "Now", "Peak", "Peak date", "W/D/L all-time"], rows)
    if "tactics" in stats:
        L += ["", f"Puzzles: highest {stats['tactics']['highest']['rating']}."]

    # 2. Volume per year
    L += ["", "## 2. Games per year (rated)", ""]
    vol = defaultdict(Counter)
    for g in rated:
        vol[datetime.fromtimestamp(g["end"], TZ).year][g["cls"]] += 1
    L += table(["Year", "Rapid", "Blitz", "Bullet", "Daily"],
               [[y, c["rapid"], c["blitz"], c["bullet"], c["daily"]] for y, c in sorted(vol.items())])

    # 3. Monthly ratings -> CSV + last 24 months in report
    monthly = defaultdict(dict)
    for g in rated:
        m = datetime.fromtimestamp(g["end"], TZ).strftime("%Y-%m")
        d = monthly[m].setdefault(g["cls"], {"games": 0, "rating": 0, "W": 0, "D": 0, "L": 0})
        d["games"] += 1
        d["rating"] = g["rating"]
        d[g["outcome"]] += 1
    with open(ROOT / "data" / "ratings_monthly.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["month", "time_class", "end_rating", "games", "wins", "draws", "losses"])
        for m in sorted(monthly):
            for cls, d in sorted(monthly[m].items()):
                w.writerow([m, cls, d["rating"], d["games"], d["W"], d["D"], d["L"]])
    L += ["", "## 3. Month-end rating, last 24 months", ""]
    rows = []
    for m in sorted(monthly)[-24:]:
        r, b = monthly[m].get("rapid"), monthly[m].get("blitz")
        rows.append([m, f"{r['rating']} ({r['games']})" if r else "-", f"{b['rating']} ({b['games']})" if b else "-"])
    L += table(["Month", "Rapid (games)", "Blitz (games)"], rows)

    # 4. Deep dive per time class
    for cls in ["rapid", "blitz"]:
        gs = [g for g in rated if g["cls"] == cls and g["end"] >= cutoff]
        if not gs:
            continue
        L += ["", f"## 4.{1 if cls == 'rapid' else 2} {cls.title()} deep dive (last {MONTHS} months, {len(gs)} games)", ""]
        L += [f"Overall W/D/L {wdl(gs)}, score {pct(score(gs))}. "
              f"White {pct(score([g for g in gs if g['color'] == 'white']))}, "
              f"black {pct(score([g for g in gs if g['color'] == 'black']))}.", ""]
        tcs = Counter(g["tc"] for g in gs).most_common(4)
        L += ["Time controls: " + ", ".join(f"{t} ({n})" for t, n in tcs), ""]

        losses = [g for g in gs if g["outcome"] == "L"]
        wins = [g for g in gs if g["outcome"] == "W"]
        L += ["**How games end**", ""]
        L += table(["Reason", "My losses", "My wins"],
                   [[r, Counter(g["how"] for g in losses)[r], Counter(g["how"] for g in wins)[r]]
                    for r in ["resigned", "checkmated", "timeout", "abandoned"]])

        cs = [(g, clock_stats(g)) for g in gs]
        cs = [(g, c) for g, c in cs if c]
        if cs:
            avg = sum(c["avg"] for _, c in cs) / len(cs)
            base = cs[0][1]["base"]
            fast_losses = [g for g, c in cs if g["outcome"] == "L" and g["how"] != "timeout" and c["left"] > 0.5 * c["base"]]
            low_clock = [g for g, c in cs if c["left"] < 0.1 * c["base"]]
            L += ["", "**Clock use**", "",
                  f"- Average time per move: **{avg:.1f}s** (base time {base / 60:.0f} min).",
                  f"- Losses (not on time) with **more than half the clock left**: "
                  f"**{len(fast_losses)} of {len([g for g, _ in cs if g['outcome'] == 'L'])}**. "
                  "That is time you had and did not use.",
                  f"- Games finished with under 10% of the clock: {len(low_clock)} (score {pct(score(low_clock))})."]

        accs = [g["acc"] for g in gs if g["acc"]]
        if accs:
            L += [f"- Average accuracy in reviewed games: {sum(accs) / len(accs):.1f} ({len(accs)} games)."]

        fam = defaultdict(list)
        for g in gs:
            fam[(g["color"], opening_family(g["eco"]))].append(g)
        L += ["", "**Openings (5+ games)**", ""]
        rows = sorted(([c, o, len(v), pct(score(v))] for (c, o), v in fam.items() if len(v) >= 5),
                      key=lambda r: (r[0], -r[2]))
        L += table(["Color", "Opening", "Games", "Score"], rows[:30])

        by_hour = defaultdict(list)
        for g in gs:
            h = datetime.fromtimestamp(g["end"], TZ).hour
            by_hour["00-06" if h < 6 else "06-12" if h < 12 else "12-18" if h < 18 else "18-24"].append(g)
        L += ["", "**Time of day (WIB)**", ""]
        L += table(["Hours", "Games", "Score"], [[k, len(v), pct(score(v))] for k, v in sorted(by_hour.items())])
        L += [""] + tilt_section(gs, cls.title())

    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "latest.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
