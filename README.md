# NBA-Scoring-By-Quarter
NBA Scoring by Quarter explores how players score across each period, revealing who starts hot, who excels in the middle quarters, and who delivers in the clutch. By comparing quarter-by-quarter performance, the project uncovers scoring patterns that full-game averages can hide.

## Data

2026–27 regular-season tables are in `data/2026-27/`. Quarter points come from ESPN scoring plays. Minutes, used only to decide who qualifies, come from substitutions. Overtime is left out of all four quarters.

| File | What it stores |
| --- | --- |
| `data/2026-27/quarters/q1.csv` | Points and minutes in the 1st quarter |
| `data/2026-27/quarters/q2.csv` | Points and minutes in the 2nd quarter |
| `data/2026-27/quarters/q3.csv` | Points and minutes in the 3rd quarter |
| `data/2026-27/quarters/q4.csv` | Points and minutes in the 4th quarter |
| `data/2026-27/quarters/season.csv` | Full-game points, for the season scoring rank |
| `data/2026-27/ranks/player-quarter-ranks.csv` | One row per player: season rank and each quarter rank |
| `data/2026-27/ranks/most-consistent.json` | Players qualified in all four quarters, best average rank first |
| `data/2026-27/ranks/quarter-kings.csv` | The rank-1 scorer in each quarter |
| `data/2026-27/ranks/rank-variability.csv` | Players qualified in all four quarters, smallest rank spread first |
| `data/2026-27/manifest.json` | File index, date range, and check against the box score |

A player is ranked in a quarter when he has played at least half his team's games and averaged at least 4 minutes in that quarter. The rank is points in that quarter divided by games played.

Rebuild the tables with:

```bash
python scripts/build_quarter_ranks.py
```
