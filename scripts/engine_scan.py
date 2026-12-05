#!/usr/bin/env python3
"""Run Stockfish over downloaded games and write reports/engine.md.

Results are cached in data/engine/evals.jsonl (one line per game), so each game
is only analyzed once. Needs Stockfish on PATH and python-chess (see requirements.txt).

Usage: .venv/bin/python scripts/engine_scan.py [--classes rapid,blitz] [--months 12]
                                                [--depth 14] [--workers 8] [--report-only]
"""
import argparse
import io
import json
import math
import os
import shutil
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median

import chess
import chess.engine
import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze import ROOT, TZ, load_games, pct  # noqa: E402

CACHE = ROOT / "data" / "engine" / "evals.jsonl"
MATE = 10000
# Lichess thresholds on the win-chance scale (percentage points lost by one move)
INACCURACY, MISTAKE, BLUNDER = 10, 20, 30
WINNING = 300  # centipawns: "clearly winning"


def win_pct(cp: int) -> float:
    cp = max(-1500, min(1500, cp))
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def evaluate(engine, board, depth) -> tuple[int, str | None]:
    """Eval from white's point of view in centipawns, plus best move in SAN."""
    if board.is_checkmate():
        return (-MATE if board.turn == chess.WHITE else MATE), None
    if board.is_game_over():
        return 0, None
    info = engine.analyse(board, chess.engine.Limit(depth=depth))
    pv = info.get("pv")
    return info["score"].white().score(mate_score=MATE), (board.san(pv[0]) if pv else None)


def scan_game(engine, g, depth) -> dict:
    game = chess.pgn.read_game(io.StringIO(g["pgn"]))
    board = game.board()
    plies = []
    for node in game.mainline():
        cp, best = evaluate(engine, board, depth)
        plies.append({"san": board.san(node.move), "best": best, "cp": cp, "clk": node.clock()})
        board.push(node.move)
    final_cp, _ = evaluate(engine, board, depth)
    return {"url": g["url"], "cls": g["cls"], "tc": g["tc"], "color": g["color"], "outcome": g["outcome"],
            "how": g["how"], "end": g["end"], "rating": g["rating"], "opp": g["opp"], "depth": depth,
            "plies": plies, "final_cp": final_cp}


def load_cache() -> dict:
    if not CACHE.exists():
        return {}
    return {d["url"]: d for d in map(json.loads, CACHE.read_text().splitlines()) if d}


def run_scan(todo, depth, workers) -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()
    local = threading.local()
    engines = []

    def worker(g):
        if not hasattr(local, "engine"):
            local.engine = chess.engine.SimpleEngine.popen_uci(shutil.which("stockfish"))
            local.engine.configure({"Threads": 1, "Hash": 64})
            with lock:
                engines.append(local.engine)
        return scan_game(local.engine, g, depth)

    start, done = time.time(), 0
    try:
        with ThreadPoolExecutor(max_workers=workers) as pool, open(CACHE, "a") as out:
            for fut in as_completed([pool.submit(worker, g) for g in todo]):
                try:
                    res = fut.result()
                except Exception as e:  # one bad PGN should not stop the scan
                    print(f"skipped a game: {e}", file=sys.stderr)
                    continue
                with lock:
                    out.write(json.dumps(res, separators=(",", ":")) + "\n")
                    out.flush()
                done += 1
                if done % 10 == 0 or done == len(todo):
                    rate = (time.time() - start) / done
                    print(f"  {done}/{len(todo)} games, ~{rate * (len(todo) - done) / 60:.0f} min left", flush=True)
    finally:
        for e in engines:
            e.quit()


def analyze_game(d) -> dict:
    """Per-move classification from my side, plus thrown-win detection."""
    me_white = d["color"] == "white"
    sign = 1 if me_white else -1
    base, _, inc = d["tc"].partition("+")
    prev_clk = {True: float(base), False: float(base)}
    evals = [p["cp"] for p in d["plies"]] + [d["final_cp"]]
    moves, best_for_me = [], -MATE
    for i, p in enumerate(d["plies"]):
        white_moved = i % 2 == 0
        spent = None
        if p["clk"] is not None:
            spent = max(prev_clk[white_moved] - p["clk"] + float(inc or 0), 0)
            prev_clk[white_moved] = p["clk"]
        if white_moved != me_white:
            continue
        before, after = sign * evals[i], sign * evals[i + 1]
        best_for_me = max(best_for_me, before)
        loss = win_pct(before) - win_pct(after)
        kind = "blunder" if loss >= BLUNDER else "mistake" if loss >= MISTAKE else "inaccuracy" if loss >= INACCURACY else None
        moves.append({"ply": i, "move_no": i // 2 + 1, "san": p["san"], "best": p["best"], "before": before,
                      "after": after, "loss": loss, "kind": kind, "spent": spent,
                      "allowed_mate": after <= -MATE + 100 and before > -MATE + 100})
    thrown = d["outcome"] != "W" and best_for_me >= WINNING
    # Turning point: the costliest move after I first became clearly winning (else the costliest move overall)
    first_win = next((k for k, m in enumerate(moves) if m["before"] >= WINNING), 0)
    after_win = moves[first_win:] or moves
    turning = max(after_win, key=lambda m: m["loss"]) if after_win else None
    return {"moves": moves, "peak": best_for_me, "thrown": thrown, "turning": turning}


def fmt_cp(cp: int) -> str:
    if abs(cp) >= MATE - 100:
        return "mate" if cp > 0 else "-mate"
    return f"{cp / 100:+.1f}"


def report(cache, classes, months) -> str:
    cutoff = (datetime.now(TZ) - timedelta(days=30 * months)).timestamp()
    L = [f"# Engine report (Stockfish, last {months} months)", "",
         f"Generated {datetime.now(TZ):%Y-%m-%d %H:%M} WIB. Move quality uses Lichess thresholds: a move that drops "
         f"my winning chances by {BLUNDER}+ points is a blunder, {MISTAKE}+ a mistake, {INACCURACY}+ an inaccuracy. "
         f"\"Clearly winning\" means {WINNING / 100:+.0f} or better.", ""]
    for cls in classes:
        games = sorted((d for d in cache.values() if d["cls"] == cls and d["end"] >= cutoff), key=lambda d: d["end"])
        if not games:
            continue
        A = [(d, analyze_game(d)) for d in games]
        mv = [m for _, a in A for m in a["moves"]]
        kinds = Counter(m["kind"] for m in mv)
        n = len(games)
        L += [f"## {cls.title()} ({n} games)", "",
              "| Per game | Blunders | Mistakes | Inaccuracies |", "|---|---|---|---|",
              f"| Average | {kinds['blunder'] / n:.2f} | {kinds['mistake'] / n:.2f} | {kinds['inaccuracy'] / n:.2f} |", ""]

        # Thrown wins
        was_winning = [(d, a) for d, a in A if a["peak"] >= WINNING]
        thrown = [(d, a) for d, a in was_winning if a["thrown"]]
        losses = [d for d in games if d["outcome"] == "L"]
        thrown_losses = [d for d, _ in thrown if d["outcome"] == "L"]
        L += ["### Winning positions thrown away", "",
              f"- I was clearly winning in **{len(was_winning)}** games and failed to win **{len(thrown)}** of them "
              f"({pct(len(thrown) / len(was_winning)) if was_winning else '-'}).",
              f"- **{len(thrown_losses)} of my {len(losses)} losses** ({pct(len(thrown_losses) / len(losses)) if losses else '-'}) "
              f"were games I was clearly winning at some point.", ""]

        # Clock vs blunders
        spent_all = [m["spent"] for m in mv if m["spent"] is not None]
        spent_bl = [m["spent"] for m in mv if m["kind"] == "blunder" and m["spent"] is not None]
        quick = [s for s in spent_bl if s < 5]
        if spent_all and spent_bl:
            L += ["### Time spent on blunders", "",
                  f"- Median time per move: {median(spent_all):.1f}s. "
                  f"Median time on a blunder: **{median(spent_bl):.1f}s**.",
                  f"- **{len(quick)} of {len(spent_bl)} blunders ({pct(len(quick) / len(spent_bl))}) took under 5 seconds.**", ""]

        # Where blunders happen
        bl = [m for m in mv if m["kind"] == "blunder"]
        if bl:
            phase = Counter("opening (1-12)" if m["move_no"] <= 12 else "middlegame (13-30)" if m["move_no"] <= 30
                            else "late (31+)" for m in bl)
            state = Counter("I was winning (+2 or more)" if m["before"] >= 200 else "I was losing (-2 or worse)"
                            if m["before"] <= -200 else "roughly equal" for m in bl)
            mates = sum(m["allowed_mate"] for m in bl)
            L += ["### Where blunders happen", "", "| When | Blunders |", "|---|---|"]
            L += [f"| {k} | {v} ({pct(v / len(bl))}) |" for k, v in phase.most_common()]
            L += ["", "| Position before the blunder | Blunders |", "|---|---|"]
            L += [f"| {k} | {v} ({pct(v / len(bl))}) |" for k, v in state.most_common()]
            L += ["", f"- Blunders that **allowed a forced mate**: {mates} ({pct(mates / len(bl))}).", ""]

        # Shortlist: most recent thrown wins decided on the board (time losses are a clock problem, listed as a count)
        on_time = [d for d, _ in thrown if d["how"] in ("timeout", "timevsinsufficient")]
        worst = [x for x in thrown if x[0]["how"] not in ("timeout", "timevsinsufficient")][-12:]
        if on_time:
            L += [f"- {len(on_time)} of the {len(thrown)} thrown wins were lost or drawn **on time**.", ""]
        if worst:
            L += ["### Recent thrown wins to review (open in Game Review, write up in games/)", "",
                  "| Date | Result | Peak | Turning move | Best was | Eval | Time spent | Link |",
                  "|---|---|---|---|---|---|---|---|"]
            for d, a in sorted(worst, key=lambda x: -x[0]["end"]):
                t = a["turning"]
                dots = "." if d["color"] == "white" else "..."
                spent = f"{t['spent']:.0f}s" if t["spent"] is not None else "-"
                L.append(f"| {datetime.fromtimestamp(d['end'], TZ):%Y-%m-%d} | {d['outcome']} ({d['how']}) | "
                         f"{fmt_cp(a['peak'])} | {t['move_no']}{dots}{t['san']} | {t['best'] or '-'} | "
                         f"{fmt_cp(t['before'])} → {fmt_cp(t['after'])} | {spent} | [game]({d['url']}) |")
            L.append("")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--classes", default="rapid,blitz")
    ap.add_argument("--months", type=int, default=12)
    ap.add_argument("--depth", type=int, default=14)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument("--limit", type=int, default=0, help="scan at most N new games (for testing)")
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()
    classes = a.classes.split(",")

    cache = load_cache()
    if not a.report_only:
        if not shutil.which("stockfish"):
            sys.exit("stockfish not found on PATH (brew install stockfish)")
        cutoff = (datetime.now(TZ) - timedelta(days=30 * a.months)).timestamp()
        todo = [g for g in load_games() if g["rated"] and g["cls"] in classes and g["end"] >= cutoff
                and g["url"] not in cache and g["pgn"]]
        todo.sort(key=lambda g: -g["end"])
        if a.limit:
            todo = todo[:a.limit]
        print(f"{len(todo)} new games to scan at depth {a.depth} with {a.workers} workers")
        if todo:
            run_scan(todo, a.depth, a.workers)
        cache = load_cache()

    out = report(cache, classes, a.months)
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "engine.md").write_text(out)
    print(out)


if __name__ == "__main__":
    main()
