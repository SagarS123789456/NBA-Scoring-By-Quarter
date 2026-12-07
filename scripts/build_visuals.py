"""Write the GitHub-facing chart images from the season tables.

GitHub renders PNG files in the README. The Cursor canvas is separate and
does not appear on github.com.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "2026-27"
OUT = ROOT / "visuals"
BLUE = "#2E79B5"
INK = "#1A1A1A"
MUTED = "#5C6570"
GRID = "#E6E8EB"
LINE_COLORS = ["#0B3A82", "#7B64B8", "#C06028", "#1F8A65", "#8A8A8A"]


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def style_ax(ax, title: str, xlabel: str, ylabel: str) -> None:
    ax.set_title(title, loc="left", color=INK, fontsize=14, pad=12, fontweight="medium")
    ax.set_xlabel(xlabel, color=MUTED, fontsize=10)
    ax.set_ylabel(ylabel, color=MUTED, fontsize=10)
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(GRID)
    ax.spines["bottom"].set_color(GRID)
    ax.set_facecolor("white")
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def save(fig, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def quarter_leaders(period: int, limit: int = 8) -> list[dict]:
    rows = []
    for row in read_csv(DATA / "quarters" / f"q{period}.csv"):
        if row["qualified"] != "True":
            continue
        rows.append(row)
        if len(rows) == limit:
            break
    return rows


def bar_chart(names: list[str], values: list[float], title: str, filename: str, xlabel: str) -> None:
    # Draw the leader at the top.
    names = list(reversed(names))
    values = list(reversed(values))
    fig, ax = plt.subplots(figsize=(9.4, 4.8), constrained_layout=True)
    ax.barh(names, values, color=BLUE, height=0.62)
    for index, value in enumerate(values):
        ax.text(value + 0.08, index, f"{value:.2f}", va="center", ha="left", color=INK, fontsize=9)
    style_ax(ax, title, xlabel, "")
    ax.set_xlim(0, max(values) * 1.18)
    ax.tick_params(axis="y", colors=INK)
    save(fig, filename)


def rank_lines(series: list[tuple[str, list[int]]], title: str, filename: str, y_max: int) -> None:
    fig, ax = plt.subplots(figsize=(8.6, 5.0), constrained_layout=True)
    quarters = ["1st", "2nd", "3rd", "4th"]
    for index, (name, ranks) in enumerate(series):
        ax.plot(
            quarters,
            ranks,
            color=LINE_COLORS[index % len(LINE_COLORS)],
            linewidth=2.6 if index == 0 else 1.6,
            marker="o",
            markersize=7 if index == 0 else 4.5,
            label=name,
        )
        if index == 0:
            for quarter, rank in zip(quarters, ranks):
                ax.annotate(
                    str(rank),
                    (quarter, rank),
                    textcoords="offset points",
                    xytext=(8, -12 if rank <= 2 else 6),
                    color=INK,
                    fontsize=9,
                    fontweight="medium",
                )
    ax.invert_yaxis()
    ax.set_ylim(y_max, 0.4)
    style_ax(ax, title, "Quarter", "Rank (1 is best)")
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.legend(frameon=False, fontsize=9, loc="lower left")
    save(fig, filename)


def main() -> None:
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    kings = read_csv(DATA / "ranks" / "quarter-kings.csv")
    steadiest = read_csv(DATA / "ranks" / "rank-variability.csv")
    leaders = json.loads((DATA / "ranks" / "most-consistent.json").read_text(encoding="utf-8"))["leaders"]

    bar_chart(
        [f"{row['place']}. {row['quarter']} quarter — {row['player_name']}" for row in kings],
        [float(row["points_per_game"]) for row in kings],
        "Kings of each quarter",
        "quarter-kings.png",
        "Points per game in that quarter",
    )

    focus = steadiest[:3]
    rank_lines(
        [
            (row["player_name"], [int(row[f"q{q}_rank"]) for q in (1, 2, 3, 4)])
            for row in focus
        ],
        "Steadiest ranks across the four quarters",
        "steadiest-ranks.png",
        y_max=24,
    )
    rank_lines(
        [
            (row["player_name"], [int(row[f"q{q}_rank"]) for q in (1, 2, 3, 4)])
            for row in leaders[:5]
        ],
        "Best average rank across the four quarters",
        "best-average-rank.png",
        y_max=26,
    )

    titles = {
        1: "1st quarter points per game",
        2: "2nd quarter points per game",
        3: "3rd quarter points per game",
        4: "4th quarter points per game",
    }
    for period in (1, 2, 3, 4):
        leaders_q = quarter_leaders(period)
        bar_chart(
            [row["player_name"] for row in leaders_q],
            [float(row["points_per_game"]) for row in leaders_q],
            titles[period],
            f"q{period}-points-per-game.png",
            "Points per game",
        )

    print(f"wrote charts to {OUT} through {manifest['through']} games={manifest['games']}")


if __name__ == "__main__":
    main()
