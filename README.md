# NBA-Scoring-By-Quarter
NBA Scoring by Quarter explores how players score across each period, revealing who starts hot, who excels in the middle quarters, and who delivers in the clutch. By comparing quarter-by-quarter performance, the project uncovers scoring patterns that full-game averages can hide.

## Visuals

These charts are in the repo. On GitHub, open the project page and scroll this section. Rank 1 is the top of each line chart. 2026–27 regular season, 413 games through Dec 20, 2026.

### Kings of each quarter

| # | Quarter | King | Points per game |
| --- | --- | --- | --- |
| 1 | 1st | Luka Doncic | 13.96 |
| 2 | 2nd | Victor Wembanyama | 9.21 |
| 3 | 3rd | Shai Gilgeous-Alexander | 11.73 |
| 4 | 4th | Jamal Murray | 7.92 |

![Kings of each quarter](visuals/quarter-kings.png)

### Steadiest ranks

Luka Doncic is 1st, 7th, 3rd, and 11th. That spread, 3.84, is the smallest of anyone who qualifies in all four quarters. Scottie Barnes was the steadiest name on Dec 6. His fourth quarter has since jumped to 2nd, and his other quarters fell.

![Steadiest ranks across the four quarters](visuals/steadiest-ranks.png)

### Best average rank

Luka Doncic’s average rank across the four quarters is 5.5, the best in the league. His line still drops to 11th in the fourth.

![Best average rank across the four quarters](visuals/best-average-rank.png)

### Points per game by quarter

![1st quarter points per game](visuals/q1-points-per-game.png)

![2nd quarter points per game](visuals/q2-points-per-game.png)

![3rd quarter points per game](visuals/q3-points-per-game.png)

![4th quarter points per game](visuals/q4-points-per-game.png)

### Three fourth-quarter fits

These are roster fits from the quarter scoring, not contract proposals.

The Spurs do not fail to close. They are 23-7 and outscore opponents by 1.0 in the fourth. Their scoring does fall from 30.0 in the second quarter to 26.9 in the fourth, and Victor Wembanyama drops from 9.21 points per game in the second to 6.29 in the fourth. Jamal Murray is the better fourth-quarter scorer, but Boston’s fourth is the one that actually breaks.

1. **Celtics, Jamal Murray.** Boston scores 25.2 in the fourth, second-lowest in the league, and loses that quarter by 1.0 after winning the first by 5.1. Jayson Tatum is 2nd in the first quarter and 89th in the fourth. Murray is 1st in the fourth at 7.92.
2. **Lakers, Scottie Barnes.** The Lakers lose the fourth by 1.6. Luka Doncic falls from 13.96 in the first quarter to 6.30 in the fourth. Austin Reaves is already 4th in the fourth. Barnes is 2nd, and the fourth is his best quarter.
3. **Spurs, Franz Wagner.** The Spurs still win the fourth, but the margin shrinks from the second and third quarters. Wagner is 3rd in the fourth at 7.22, and the fourth is his best quarter.

![Three fourth-quarter fits](visuals/trade-fits.png)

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
| `data/2026-27/ranks/trade-fits.json` | Three fourth-quarter roster fits, with the team and player numbers behind each one |
| `data/2026-27/manifest.json` | File index, date range, and check against the box score |

A player is ranked in a quarter when he has played at least half his team's games and averaged at least 4 minutes in that quarter. The rank is points in that quarter divided by games played.

Rebuild the tables with:

```bash
python scripts/build_quarter_ranks.py
python scripts/build_visuals.py
```
