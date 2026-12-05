# Chess improvement

Long-term training repo for chess.com account `hudahoeda`.

**Goal:** 1800 rapid, then 2000. Started at 600 in 2021, now 1152. Plateaued around 1100 since 2023 (peak 1301, July 2023).

| Milestone | Rapid | Target date | Status |
|---|---|---|---|
| Baseline | 1152 | 2026-12 | ✅ |
| Reclaim peak | 1300 | 2027-02 | |
| Year 1 | 1450 to 1500 (stretch 1600) | 2027-11 | |
| Club strong | 1800 | 2029 to 2030 | |
| Lifetime | 2000 | mid 2030s | |

## Where things live

| Path | What |
|---|---|
| [plan/roadmap.md](plan/roadmap.md) | Stages from 1150 to 2000, what to train in each, exit criteria |
| [plan/year-1.md](plan/year-1.md) | Dec 2026 to Nov 2027: quarterly focus, weekly routine, Diamond features |
| [plan/rules-of-play.md](plan/rules-of-play.md) | Rules to follow during every game. Read before playing |
| [repertoire/](repertoire/README.md) | Opening choices and why |
| [games/](games/README.md) | Write-ups of instructive games, mostly "was winning, then lost" |
| [log/](log/) | One file per month: numbers, what worked, what to change |
| [reports/latest.md](reports/latest.md) | Generated stats report (do not edit by hand) |
| [reports/engine.md](reports/engine.md) | Stockfish report: blunders, thrown wins, time spent on blunders, games to review |
| `data/engine/evals.jsonl` | Cached Stockfish evaluations, one line per game |
| `data/ratings_monthly.csv` | Month-end rating per time class, all history |
| `data/archives/` | Raw game downloads (gitignored, re-fetch any time) |

## Setup (once)

```sh
brew install stockfish
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

## Monthly routine (first weekend of the month)

```sh
python3 scripts/fetch_games.py              # download new games from chess.com
python3 scripts/analyze.py                  # rebuild reports/latest.md and data/ratings_monthly.csv
.venv/bin/python scripts/engine_scan.py     # Stockfish on new games -> reports/engine.md
```

## After a game

```sh
.venv/bin/python scripts/review_game.py <chess.com game link>   # every move with clock + key moments, ~2 min
```

Then chess.com Game Review for the explanations. Write it up in `games/` if it taught something.

Monthly: pick 1 or 2 games from the "Thrown wins to review" table in `reports/engine.md`, open them in chess.com Game Review, and write them up in `games/`. Then copy `log/_template.md` to `log/YYYY-MM.md`, fill it in from the report and the chess.com stats page (phase ratings: Openings / Tactics / Strategy / Endgames), and commit.
