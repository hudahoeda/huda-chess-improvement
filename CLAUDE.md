# Chess improvement repo

Personal training repo for chess.com account `hudahoeda` (rapid 1152 on 2026-12-05, goal 1800 then 2000). Not a software project: the code is four Python scripts (two stdlib, two using python-chess + Stockfish); the rest is plans and logs in Markdown.

## Data

- `python3 scripts/fetch_games.py` downloads all games via the public chess.com API into `data/archives/YYYY-MM.json` (gitignored, ~22 MB) and `data/stats.json`. Past months are cached; the current and previous month are refreshed.
- `python3 scripts/analyze.py [--months N]` writes `reports/latest.md` and `data/ratings_monthly.csv`. Times are WIB (UTC+7).
- Find a game by link: `jq -c '.[] | select(.url == "<url>")' data/archives/*.json`. The PGN has `%clk` clock comments per move.
- Phase ratings (Openings / Tactics / Strategy / Endgames) are not in the API. They are on https://www.chess.com/member/hudahoeda/stats (needs the logged-in browser).
- `.venv/bin/python scripts/engine_scan.py [--classes rapid,blitz] [--months 12] [--depth 14]` runs Stockfish 19 (Homebrew) on new games, caches evals in `data/engine/evals.jsonl` (committed; one JSON line per game with per-ply `san`, `best`, `cp` from white's view, `clk`), and writes `reports/engine.md`. ~2 s per game with 8 workers. `--report-only` re-renders without scanning. If the cache format changes, delete the file and rescan.
- `.venv/bin/python scripts/review_game.py <link or id> [--depth 16]` reviews one game: move table with clock, key moments with best line and punishing reply, FEN for each. Accepts any chess.com game/analysis link. ~2 min at depth 16. Use it when the user shares a game, then write it up in `games/` from `games/README.md`'s template.
- Move classes use Lichess win-chance thresholds (10 / 20 / 30 points = inaccuracy / mistake / blunder). "Thrown win" = reached +3 or better, then did not win.
- Division of labour: local Stockfish finds patterns and picks games; chess.com Game Review (Diamond) explains the individual games. Don't scrape Game Review.

## Monthly review (when asked)

1. Run the three scripts (fetch, analyze, engine_scan).
2. Read the previous `log/YYYY-MM.md` and its "one focus".
3. Write `log/YYYY-MM.md` from `log/_template.md`: numbers, whether the focus was followed (check s/move and rapid vs blitz volume in the report), engine numbers (blunders per game, thrown wins, % of blunders under 5 s), patterns in losses, one focus for next month.
4. Update the milestone table in `README.md` if a milestone was hit.

## Coaching principles

- Main leak: plays rapid too fast (6.3 s/move baseline), loses won positions, often to checkmate. Measure progress against that first.
- One focus per month. Change monthly focus, not the whole roadmap; roadmap changes are the user's call.
- Honest timelines: plateaus are normal, judge by months.
- When analyzing a lost game, find the single move where it turned and *why* it was missed (speed, threat blindness, relaxing when ahead), then link it to a pattern in `games/`.
