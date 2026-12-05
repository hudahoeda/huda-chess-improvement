#!/usr/bin/env python3
"""Review one game with Stockfish: every move with clock, then the key moments with best lines.

Usage: .venv/bin/python scripts/review_game.py <chess.com game link or id> [--depth 16]

Pulls the game from data/archives (re-fetching recent months if it is not there yet).
Output is plain text; use it as the starting point for a write-up in games/.
"""
import argparse
import io
import re
import shutil
import subprocess
import sys
from pathlib import Path

import chess
import chess.engine
import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze import ROOT, load_games  # noqa: E402
from engine_scan import BLUNDER, INACCURACY, MISTAKE, analyze_game, fmt_cp, scan_game  # noqa: E402


def find_game(gid: str) -> dict | None:
    return next((g for g in load_games() if g["url"].rstrip("/").endswith("/" + gid)), None)


def mmss(sec) -> str:
    return "-" if sec is None else f"{int(sec // 60)}:{int(sec % 60):02d}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("game")
    ap.add_argument("--depth", type=int, default=16)
    a = ap.parse_args()
    gid = re.findall(r"\d{6,}", a.game)[-1]

    g = find_game(gid)
    if not g:
        subprocess.run([sys.executable, str(ROOT / "scripts" / "fetch_games.py")], check=True, capture_output=True)
        g = find_game(gid)
    if not g:
        sys.exit(f"game {gid} not found in your archives")

    eng = chess.engine.SimpleEngine.popen_uci(shutil.which("stockfish"))
    eng.configure({"Threads": 8, "Hash": 512})
    try:
        d = scan_game(eng, g, a.depth)
        an = analyze_game(d)
        base, _, inc = g["tc"].partition("+")
        n = len(an["moves"])
        last_clk = d["plies"][an["moves"][-1]["ply"]]["clk"] if n else None
        print(f"{g['url']}\nYou: {g['color']} {g['rating']} vs {g['opp']} · {g['tc']} · {g['outcome']} ({g['how']}) · "
              f"peak {fmt_cp(an['peak'])}")
        if last_clk is not None and n:
            avg = (float(base) + n * float(inc or 0) - last_clk) / n
            print(f"Average {avg:.1f} s per move over {n} moves.")
        print("\n move  played    time  clock   eval before -> after   best")
        for m in an["moves"]:
            tag = {"blunder": "BLUNDER", "mistake": "MISTAKE", "inaccuracy": "inacc."}.get(m["kind"], "")
            print(f"{m['move_no']:>4}.  {m['san']:<8} {m['spent'] or 0:>4.0f}s  {mmss(d['plies'][m['ply']]['clk']):>5}   "
                  f"{fmt_cp(m['before']):>6} -> {fmt_cp(m['after']):>6}   {str(m['best']):<8} {tag}")

        key = [m for m in an["moves"] if m["loss"] >= MISTAKE]
        print(f"\nKey moments (moves that cost {MISTAKE}+ points of winning chances):")
        game = chess.pgn.read_game(io.StringIO(g["pgn"]))
        boards = [game.board()]
        for node in game.mainline():
            b = boards[-1].copy()
            b.push(node.move)
            boards.append(b)
        for m in key:
            before, after = boards[m["ply"]], boards[m["ply"] + 1]
            best = eng.analyse(before, chess.engine.Limit(depth=a.depth))
            reply = eng.analyse(after, chess.engine.Limit(depth=a.depth))
            print(f"\n  {m['move_no']}. {m['san']} ({m['spent'] or 0:.0f}s, {fmt_cp(m['before'])} -> {fmt_cp(m['after'])})")
            print(f"    best:   {before.variation_san(best['pv'][:6])}")
            print(f"    punish: {after.variation_san(reply['pv'][:5])}")
            print(f"    FEN:    {before.fen()}")
        fast = [m for m in key if (m["spent"] or 0) < 10]
        if key:
            print(f"\n{len(fast)} of {len(key)} key mistakes were played in under 10 seconds.")
        print(f"(Thresholds: inaccuracy {INACCURACY}, mistake {MISTAKE}, blunder {BLUNDER} points of winning chances.)")
    finally:
        eng.quit()


if __name__ == "__main__":
    main()
