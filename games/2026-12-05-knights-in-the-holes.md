# 2026-12-05 vs opponent (1172) · rapid 10|5 · lost (resigned)

Link: https://www.chess.com/game/live/188767387010
Opening: Bishop's Opening, 2...Bc5 3.Bc4 Nf6 4.d3 h6 5.Nxe5
Me: white (1140). chess.com accuracy 74.3 vs 79.6.
Reviewed with `scripts/review_game.py` (Stockfish depth 20) and chess.com Game Review.

## Clock: better

**13.5 s per move on average** (baseline 6.3). 7:25 left at move 20. The time habit is starting to show. The mistakes in this game were mostly *what* I looked at, not how long.

## Where it turned

| Move | Played | Time | Eval | Better | What I missed |
|---|---|---|---|---|---|
| 6 | Nc3 | 40s | +2.1 → +0.7 | Nxf7! Rxf7 Bxf7+ Kxf7 e5 | The sac was right *now*. I played it a move later when it was worth less. |
| 16 | g3 | 4s | -0.1 → -1.5 | Ne2 (trade the f4 knight) | g3 kicked the knight to a better square (Ne6, then g5, f3). |
| 20 | Ne2 | 35s | +0.5 → -1.9 | Rf1 | **20...Be3+** and the knights jump in with checks on d2/f3. Thought for 35s but didn't look at their checks. |
| 23 | d4 | 23s | 0.0 → -2.8 | Nc3 | 23...Nf6 and 24...Nxg4: the g4 pawn fell. |
| 27 | Rf1 | 8s | -0.7 → -3.8 | Rd3 (give back the exchange for the e3 bishop) | 27...Nfd2 forks. Game decided here. |
| 60 | g5+ | 3s | -0.5 → -6.9 | **f5!** = draw | Opponent blundered and gave me a draw. I played the first check I saw, in 3 seconds, with 1:39 on the clock. |

## Why

- **Opponent's checks.** Be3+, Nd2+, Ne1+, Nf2+: most of Black's play came with check against my king on the queenside. Same theme as "54% of my rapid losses end in checkmate": I look at my moves, not their checks.
- **Pawn moves made holes.** h3, g3, f4 left e3, f3, d2 and f2 without pawn cover. Two knights plus a bishop live on holes like that. My rooks needed open files, not a locked position.
- **Fast moves at the two critical moments** (27.Rf1 8s, 60.g5+ 3s). The slow thinks (19, 28 to 31) came after the position was already bad.

## Pattern

> Before every move, list **their checks** first. Before a pawn move, ask **which squares it stops guarding**.

Links to: rules-of-play blunder check step 2; Strategy phase (1082).

## Drill

- Set up the position before 60.g5+ (`8/8/5kpR/3K4/5PP1/b3r3/8/8 w - - 5 60`) vs a bot and find the draw.
- Puzzles: theme "defense" and "knight fork" this week.
