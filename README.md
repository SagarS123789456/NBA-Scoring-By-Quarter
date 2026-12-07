# NBA-Scoring-By-Quarter
NBA Scoring by Quarter explores how players score across each period, revealing who starts hot, who excels in the middle quarters, and who delivers in the clutch. By comparing quarter-by-quarter performance, the project uncovers scoring patterns that full-game averages can hide.

## Visuals

These charts are in the repo. On GitHub, open the project page and scroll this section. Rank 1 is the top of each line chart. 2026–27 regular season, 330 games through Dec 6, 2026.

### Kings of each quarter

| # | Quarter | King | Points per game |
| --- | --- | --- | --- |
| 1 | 1st | Luka Doncic | 13.60 |
| 2 | 2nd | Victor Wembanyama | 9.14 |
| 3 | 3rd | Shai Gilgeous-Alexander | 12.19 |
| 4 | 4th | Jamal Murray | 8.74 |

![Kings of each quarter](visuals/quarter-kings.png)

### Steadiest ranks

Scottie Barnes is 11th, 13th, 10th, and 7th. That spread is the smallest of anyone who qualifies in all four quarters.

![Steadiest ranks across the four quarters](visuals/steadiest-ranks.png)

### Best average rank

Luka Doncic’s average rank across the four quarters is 6.0, the best in the league. His line still swings from 1st to 13th.

![Best average rank across the four quarters](visuals/best-average-rank.png)

### Points per game by quarter

![1st quarter points per game](visuals/q1-points-per-game.png)

![2nd quarter points per game](visuals/q2-points-per-game.png)

![3rd quarter points per game](visuals/q3-points-per-game.png)

![4th quarter points per game](visuals/q4-points-per-game.png)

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
python scripts/build_visuals.py
```
