# Chess improvement repo

Personal training repo for chess.com account `hudahoeda` (rapid 1152 on 2026-12-05, goal 1800 then 2000). Not a software project: the code is two stdlib Python scripts; the rest is plans and logs in Markdown.

## Data

- `python3 scripts/fetch_games.py` downloads all games via the public chess.com API into `data/archives/YYYY-MM.json` (gitignored, ~22 MB) and `data/stats.json`. Past months are cached; the current and previous month are refreshed.
- `python3 scripts/analyze.py [--months N]` writes `reports/latest.md` and `data/ratings_monthly.csv`. Times are WIB (UTC+7).
- Find a game by link: `jq -c '.[] | select(.url == "<url>")' data/archives/*.json`. The PGN has `%clk` clock comments per move.
- Phase ratings (Openings / Tactics / Strategy / Endgames) are not in the API. They are on https://www.chess.com/member/hudahoeda/stats (needs the logged-in browser).
- No engine installed. Evaluations come from chess.com Game Review, or install Stockfish (`brew install stockfish`) if engine analysis is needed.

## Monthly review (when asked)

1. Run both scripts.
2. Read the previous `log/YYYY-MM.md` and its "one focus".
3. Write `log/YYYY-MM.md` from `log/_template.md`: numbers, whether the focus was followed (check s/move and rapid vs blitz volume in the report), patterns in losses, one focus for next month.
4. Update the milestone table in `README.md` if a milestone was hit.

## Coaching principles

- Main leak: plays rapid too fast (6.3 s/move baseline), loses won positions, often to checkmate. Measure progress against that first.
- One focus per month. Change monthly focus, not the whole roadmap; roadmap changes are the user's call.
- Honest timelines: plateaus are normal, judge by months.
- When analyzing a lost game, find the single move where it turned and *why* it was missed (speed, threat blindness, relaxing when ahead), then link it to a pattern in `games/`.
