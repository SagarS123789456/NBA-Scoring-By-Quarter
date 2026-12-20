"""Build 2026-27 quarter scoring tables from ESPN play-by-play.

NBA.com's period splits timed out from this machine, so each quarter is
reconstructed from scoring plays (points) and substitutions (minutes).
Overtime is excluded from the four quarters. Ranks use points per game
among players who have played at least half their team's games and
averaged at least 4 minutes in that quarter.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "2026-27"
CACHE = DATA / ".cache" / "games"
SEASON = "2026-27"
SEASON_START = date(2026, 10, 1)
SEASON_END = date(2026, 12, 19)
QUARTER_SECONDS = 12 * 60
MIN_MPG = 4.0
MIN_GAME_FRACTION = 0.5
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; NBA-Scoring-By-Quarter/1.0)"}


def fetch_json(url: str, timeout: int = 40) -> dict:
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            time.sleep(0.6 * (attempt + 1))
    raise RuntimeError(f"failed to fetch {url}: {last_error}")


def clock_remaining(display: str) -> int:
    display = display.strip()
    if "." in display:
        # Drop tenths: "0:39.6" or "39.6" is not used; ESPN uses "M:SS".
        head, tail = display.split(".", 1)
        if ":" in head:
            display = head
    parts = display.split(":")
    if len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1])
    return int(float(display))


def parse_box_minutes(value: str) -> float:
    value = (value or "").strip()
    if not value or value == "--":
        return 0.0
    if ":" in value:
        minutes, seconds = value.split(":", 1)
        return int(minutes) + int(seconds) / 60.0
    return float(value)


def game_ids_for_day(day: date) -> list[str]:
    stamp = day.strftime("%Y%m%d")
    url = (
        "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
        f"?dates={stamp}&limit=100"
    )
    payload = fetch_json(url)
    ids: list[str] = []
    for event in payload.get("events") or []:
        status = event.get("status", {}).get("type", {})
        season = event.get("season") or {}
        if not status.get("completed"):
            continue
        if season.get("type") != 2 and season.get("type") != "2":
            # Scoreboard season.type is sometimes missing; summary rechecks it.
            if season.get("type") not in (None, "", 2, "2"):
                continue
        ids.append(str(event["id"]))
    return ids


def load_summary(game_id: str) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{game_id}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    url = (
        "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary"
        f"?event={game_id}"
    )
    payload = fetch_json(url)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return payload


def split_substitution(text: str) -> tuple[str, str] | None:
    marker = " enters the game for "
    if marker not in text:
        return None
    entering, leaving = text.split(marker, 1)
    entering = entering.strip()
    leaving = leaving.strip()
    if not entering or not leaving:
        return None
    return entering, leaving


def parse_game(summary: dict) -> dict | None:
    header = summary.get("header") or {}
    season = header.get("season") or {}
    if str(season.get("type")) not in ("2",):
        return None
    competitions = header.get("competitions") or []
    if not competitions:
        return None
    competition = competitions[0]
    status = (competition.get("status") or {}).get("type") or {}
    if not status.get("completed"):
        return None

    game_id = str(competition.get("id") or header.get("id"))
    game_date = (competition.get("date") or "")[:10]
    teams: dict[str, dict] = {}
    for competitor in competition.get("competitors") or []:
        team = competitor.get("team") or {}
        team_id = str(team.get("id"))
        lines = []
        for item in competitor.get("linescores") or []:
            raw = item.get("displayValue") or item.get("value") or "0"
            lines.append(int(float(raw)))
        teams[team_id] = {
            "abbr": team.get("abbreviation") or team.get("shortDisplayName") or team_id,
            "linescores": lines,
        }

    players: dict[str, dict] = {}
    starters: dict[str, list[str]] = defaultdict(list)
    names: dict[tuple[str, str], str] = {}
    for group in (summary.get("boxscore") or {}).get("players") or []:
        team = group.get("team") or {}
        team_id = str(team.get("id"))
        abbr = team.get("abbreviation") or teams.get(team_id, {}).get("abbr") or team_id
        teams.setdefault(team_id, {"abbr": abbr, "linescores": []})
        teams[team_id]["abbr"] = abbr
        blocks = group.get("statistics") or []
        if not blocks:
            continue
        block = blocks[0]
        labels = block.get("labels") or []
        try:
            min_index = labels.index("MIN")
            pts_index = labels.index("PTS")
        except ValueError:
            continue
        for athlete_row in block.get("athletes") or []:
            athlete = athlete_row.get("athlete") or {}
            player_id = str(athlete.get("id"))
            name = athlete.get("displayName") or athlete.get("shortName") or player_id
            stats = athlete_row.get("stats") or []
            box_min = parse_box_minutes(stats[min_index] if min_index < len(stats) else "0")
            box_pts = 0.0
            if pts_index < len(stats) and stats[pts_index] not in ("", "--"):
                box_pts = float(stats[pts_index])
            played = not athlete_row.get("didNotPlay")
            players[player_id] = {
                "name": name,
                "team_id": team_id,
                "team": abbr,
                "box_min": box_min,
                "box_pts": box_pts,
                "played": played,
            }
            names[(team_id, name)] = player_id
            if athlete_row.get("starter") and played:
                starters[team_id].append(player_id)

    points = defaultdict(lambda: defaultdict(int))
    unknown_points = defaultdict(int)
    seconds = defaultdict(lambda: defaultdict(int))
    sub_errors = 0

    plays = summary.get("plays") or []
    plays_by_period: dict[int, list] = defaultdict(list)
    for play in plays:
        period = int((play.get("period") or {}).get("number") or 0)
        if period < 1:
            continue
        plays_by_period[period].append(play)

    # The five starters open Q1. Later quarters keep whoever is still on the
    # floor; ESPN logs the quarter-break changes as substitutions at 12:00.
    on_court: dict[str, set[str]] = {}
    for team_id, starter_ids in starters.items():
        if len(starter_ids) != 5:
            sub_errors += 1
        on_court[team_id] = set(starter_ids[:5])

    for period in sorted(plays_by_period):
        period_plays = plays_by_period[period]
        period_plays.sort(key=lambda play: int(play.get("sequenceNumber") or 0))
        period_length = QUARTER_SECONDS if period <= 4 else 5 * 60
        entered_at: dict[str, dict[str, int]] = {
            team_id: {player_id: period_length for player_id in court}
            for team_id, court in on_court.items()
        }

        for play in period_plays:
            if play.get("scoringPlay"):
                value = int(play.get("scoreValue") or 0)
                participants = play.get("participants") or []
                if value > 0 and participants:
                    player_id = str(participants[0].get("athlete", {}).get("id"))
                    if player_id in players:
                        points[player_id][period] += value
                    else:
                        unknown_points[period] += value
                elif value > 0:
                    unknown_points[period] += value

            parsed = split_substitution(play.get("text") or "")
            if not parsed:
                continue
            entering_name, leaving_name = parsed
            team_id = str((play.get("team") or {}).get("id") or "")
            if team_id not in on_court:
                sub_errors += 1
                continue
            entering_id = names.get((team_id, entering_name))
            leaving_id = names.get((team_id, leaving_name))
            if not entering_id or not leaving_id:
                sub_errors += 1
                continue
            try:
                remaining = clock_remaining((play.get("clock") or {}).get("displayValue") or "0:00")
            except ValueError:
                sub_errors += 1
                continue
            remaining = max(0, min(period_length, remaining))
            if leaving_id not in on_court[team_id]:
                sub_errors += 1
                continue
            started = entered_at[team_id].pop(leaving_id, remaining)
            seconds[leaving_id][period] += max(0, started - remaining)
            on_court[team_id].discard(leaving_id)
            if entering_id not in on_court[team_id]:
                on_court[team_id].add(entering_id)
                entered_at[team_id][entering_id] = remaining

        for team_id, court in on_court.items():
            for player_id in court:
                started = entered_at[team_id].get(player_id, 0)
                seconds[player_id][period] += max(0, started)

    quarter_point_sum = defaultdict(int)
    for player_id, by_period in points.items():
        for period, value in by_period.items():
            if 1 <= period <= 4:
                quarter_point_sum[period] += value

    regulated_box = 0
    for team in teams.values():
        regulated_box += sum(team["linescores"][:4])

    player_quarter_points = sum(quarter_point_sum.values())
    player_all_points = sum(sum(by_period.values()) for by_period in points.values())
    box_points = sum(player["box_pts"] for player in players.values())

    minute_gaps = []
    for player_id, player in players.items():
        if not player["played"]:
            continue
        tracked = sum(seconds[player_id].values()) / 60.0
        minute_gaps.append(abs(tracked - player["box_min"]))

    return {
        "game_id": game_id,
        "date": game_date,
        "teams": teams,
        "players": players,
        "points": {pid: dict(periods) for pid, periods in points.items()},
        "seconds": {pid: dict(periods) for pid, periods in seconds.items()},
        "sub_errors": sub_errors,
        "unknown_points": dict(unknown_points),
        "player_quarter_points": player_quarter_points,
        "regulated_box": regulated_box,
        "player_all_points": player_all_points,
        "box_points": box_points,
        "mean_minute_gap": (sum(minute_gaps) / len(minute_gaps)) if minute_gaps else 0.0,
        "max_minute_gap": max(minute_gaps) if minute_gaps else 0.0,
    }


def collect_game_ids() -> list[str]:
    ids: list[str] = []
    day = SEASON_START
    while day <= SEASON_END:
        ids.extend(game_ids_for_day(day))
        day += timedelta(days=1)
    # Preserve order, drop duplicates.
    seen: set[str] = set()
    unique: list[str] = []
    for game_id in ids:
        if game_id not in seen:
            seen.add(game_id)
            unique.append(game_id)
    return unique


def aggregate(games: list[dict]) -> tuple[dict, dict]:
    players: dict[str, dict] = {}
    team_games: dict[str, int] = defaultdict(int)
    team_abbr: dict[str, str] = {}
    for game in games:
        seen_teams: set[str] = set()
        for team_id, team in game["teams"].items():
            team_abbr[team_id] = team["abbr"]
            if team_id not in seen_teams:
                team_games[team_id] += 1
                seen_teams.add(team_id)
        for player_id, player in game["players"].items():
            row = players.setdefault(
                player_id,
                {
                    "player_id": player_id,
                    "player_name": player["name"],
                    "team_id": player["team_id"],
                    "team": player["team"],
                    "games_played": 0,
                    "season_points": 0.0,
                    "points": {1: 0, 2: 0, 3: 0, 4: 0},
                    "seconds": {1: 0, 2: 0, 3: 0, 4: 0},
                    "last_date": "",
                },
            )
            if game["date"] >= row["last_date"]:
                row["last_date"] = game["date"]
                row["team_id"] = player["team_id"]
                row["team"] = player["team"]
                row["player_name"] = player["name"]
            if player["played"]:
                row["games_played"] += 1
                row["season_points"] += player["box_pts"]
            for period in (1, 2, 3, 4):
                row["points"][period] += int(game["points"].get(player_id, {}).get(period, 0) or game["points"].get(player_id, {}).get(str(period), 0))
                row["seconds"][period] += int(game["seconds"].get(player_id, {}).get(period, 0) or game["seconds"].get(player_id, {}).get(str(period), 0))
    for row in players.values():
        row["team_games"] = team_games.get(row["team_id"], 0)
    return players, dict(team_games)


def rank_players(players: dict[str, dict]) -> list[dict]:
    rows = []
    for player in players.values():
        gp = player["games_played"]
        team_games = player["team_games"]
        games_ok = team_games > 0 and gp >= MIN_GAME_FRACTION * team_games
        season_ppg = (player["season_points"] / gp) if gp else 0.0
        record = {
            "player_id": player["player_id"],
            "player_name": player["player_name"],
            "team": player["team"],
            "games_played": gp,
            "team_games": team_games,
            "season_points": round(player["season_points"], 1),
            "season_ppg": round(season_ppg, 3),
            "games_qualified": games_ok,
        }
        for period in (1, 2, 3, 4):
            points = player["points"][period]
            minutes = player["seconds"][period] / 60.0
            ppg = (points / gp) if gp else 0.0
            mpg = (minutes / gp) if gp else 0.0
            qualified = bool(games_ok and mpg >= MIN_MPG)
            record[f"q{period}_points"] = points
            record[f"q{period}_minutes"] = round(minutes, 2)
            record[f"q{period}_ppg"] = round(ppg, 3)
            record[f"q{period}_mpg"] = round(mpg, 3)
            record[f"q{period}_qualified"] = qualified
        rows.append(record)

    def assign(key_value: str, key_flag: str, key_rank: str) -> None:
        pool = [row for row in rows if row[key_flag]]
        pool.sort(key=lambda row: (-row[key_value], row["player_name"]))
        previous = None
        previous_rank = 0
        for index, row in enumerate(pool, start=1):
            if previous is not None and row[key_value] == previous:
                rank = previous_rank
            else:
                rank = index
                previous_rank = index
            previous = row[key_value]
            row[key_rank] = rank
        for row in rows:
            row.setdefault(key_rank, "")

    assign("season_ppg", "games_qualified", "season_rank")
    for period in (1, 2, 3, 4):
        assign(f"q{period}_ppg", f"q{period}_qualified", f"q{period}_rank")

    for row in rows:
        ranks = []
        for period in (1, 2, 3, 4):
            rank = row[f"q{period}_rank"]
            if rank != "":
                ranks.append(rank)
        row["quarters_qualified"] = len(ranks)
        row["average_quarter_rank"] = round(sum(ranks) / len(ranks), 3) if len(ranks) == 4 else ""
        row["worst_quarter_rank"] = max(ranks) if len(ranks) == 4 else ""
        row["rank_sd"] = round(statistics.pstdev(ranks), 3) if len(ranks) == 4 else ""
        row["rank_range"] = (max(ranks) - min(ranks)) if len(ranks) == 4 else ""
    return rows


def most_consistent(rows: list[dict], limit: int = 8) -> list[dict]:
    pool = [row for row in rows if row["quarters_qualified"] == 4]
    pool.sort(
        key=lambda row: (
            row["average_quarter_rank"],
            row["worst_quarter_rank"],
            -row["season_ppg"],
            row["player_name"],
        )
    )
    return pool[:limit]


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def quarter_rows(rows: list[dict], period: int) -> list[dict]:
    exported = []
    for row in rows:
        if row["games_played"] <= 0:
            continue
        exported.append(
            {
                "player_id": row["player_id"],
                "player_name": row["player_name"],
                "team": row["team"],
                "games_played": row["games_played"],
                "team_games": row["team_games"],
                "points": row[f"q{period}_points"],
                "minutes": row[f"q{period}_minutes"],
                "points_per_game": row[f"q{period}_ppg"],
                "minutes_per_game": row[f"q{period}_mpg"],
                "qualified": row[f"q{period}_qualified"],
                "rank": row[f"q{period}_rank"],
            }
        )
    exported.sort(key=lambda row: (-(row["rank"] != ""), row["rank"] if row["rank"] != "" else 10**9, -row["points_per_game"]))
    # Qualified players first, by rank, then everyone else by points per game.
    exported.sort(
        key=lambda row: (
            0 if row["qualified"] else 1,
            row["rank"] if row["rank"] != "" else 10**9,
            -row["points_per_game"],
            row["player_name"],
        )
    )
    return exported


def write_outputs(rows: list[dict], games: list[dict], game_count: int) -> None:
    quarter_fields = [
        "player_id",
        "player_name",
        "team",
        "games_played",
        "team_games",
        "points",
        "minutes",
        "points_per_game",
        "minutes_per_game",
        "qualified",
        "rank",
    ]
    for period in (1, 2, 3, 4):
        write_csv(DATA / "quarters" / f"q{period}.csv", quarter_rows(rows, period), quarter_fields)

    season_export = []
    for row in rows:
        if row["games_played"] <= 0:
            continue
        season_export.append(
            {
                "player_id": row["player_id"],
                "player_name": row["player_name"],
                "team": row["team"],
                "games_played": row["games_played"],
                "team_games": row["team_games"],
                "points": row["season_points"],
                "points_per_game": row["season_ppg"],
                "qualified": row["games_qualified"],
                "rank": row["season_rank"],
            }
        )
    season_export.sort(
        key=lambda row: (
            0 if row["qualified"] else 1,
            row["rank"] if row["rank"] != "" else 10**9,
            -row["points_per_game"],
        )
    )
    write_csv(
        DATA / "quarters" / "season.csv",
        season_export,
        [
            "player_id",
            "player_name",
            "team",
            "games_played",
            "team_games",
            "points",
            "points_per_game",
            "qualified",
            "rank",
        ],
    )

    rank_fields = [
        "player_id",
        "player_name",
        "team",
        "games_played",
        "team_games",
        "season_points",
        "season_ppg",
        "season_rank",
    ]
    for period in (1, 2, 3, 4):
        rank_fields.extend(
            [
                f"q{period}_points",
                f"q{period}_minutes",
                f"q{period}_ppg",
                f"q{period}_mpg",
                f"q{period}_qualified",
                f"q{period}_rank",
            ]
        )
    rank_fields.extend(
        ["quarters_qualified", "average_quarter_rank", "worst_quarter_rank", "rank_sd", "rank_range"]
    )
    ranked = [row for row in rows if row["games_played"] > 0]
    ranked.sort(
        key=lambda row: (
            row["average_quarter_rank"] if row["average_quarter_rank"] != "" else 10**9,
            row["season_rank"] if row["season_rank"] != "" else 10**9,
            row["player_name"],
        )
    )
    write_csv(DATA / "ranks" / "player-quarter-ranks.csv", ranked, rank_fields)

    quarter_names = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th"}
    kings = []
    for period in (1, 2, 3, 4):
        pool = [row for row in rows if row[f"q{period}_rank"] == 1]
        pool.sort(key=lambda row: row["player_name"])
        if not pool:
            continue
        king = pool[0]
        kings.append(
            {
                "place": period,
                "quarter": quarter_names[period],
                "player_id": king["player_id"],
                "player_name": king["player_name"],
                "team": king["team"],
                "games_played": king["games_played"],
                "points": king[f"q{period}_points"],
                "points_per_game": king[f"q{period}_ppg"],
                "rank": 1,
            }
        )
    write_csv(
        DATA / "ranks" / "quarter-kings.csv",
        kings,
        ["place", "quarter", "player_id", "player_name", "team", "games_played", "points", "points_per_game", "rank"],
    )

    steadiest = [row for row in rows if row["quarters_qualified"] == 4]
    steadiest.sort(
        key=lambda row: (
            row["rank_sd"],
            row["rank_range"],
            row["average_quarter_rank"],
            row["player_name"],
        )
    )
    write_csv(
        DATA / "ranks" / "rank-variability.csv",
        steadiest,
        [
            "player_id",
            "player_name",
            "team",
            "games_played",
            "q1_rank",
            "q2_rank",
            "q3_rank",
            "q4_rank",
            "rank_sd",
            "rank_range",
            "average_quarter_rank",
            "season_ppg",
            "season_rank",
        ],
    )

    leaders = most_consistent(rows, limit=8)
    dates = sorted(game["date"] for game in games if game.get("date"))
    point_gaps = [abs(game["player_quarter_points"] - game["regulated_box"]) for game in games]
    box_gaps = [abs(game["player_all_points"] - game["box_points"]) for game in games]
    minute_gaps = [game["max_minute_gap"] for game in games]
    payload = {
        "season": SEASON,
        "source": "ESPN play-by-play and box scores",
        "nba_stats_endpoint": "timed out; official period splits were not used",
        "through": dates[-1] if dates else None,
        "games": game_count,
        "qualifier": {
            "games": "at least half of the player's current team's completed games",
            "minutes_per_game_in_quarter": MIN_MPG,
            "rank_metric": "points in that quarter divided by games played",
            "overtime": "excluded from all four quarters",
        },
        "consistency": "lowest average rank across Q1-Q4 among players qualified in every quarter; ties broken by best worst-quarter rank, then season points per game",
        "validation": {
            "games_checked": len(games),
            "mean_abs_quarter_points_vs_linescore": round(sum(point_gaps) / len(point_gaps), 3) if point_gaps else None,
            "games_with_quarter_point_mismatch": sum(1 for gap in point_gaps if gap > 0),
            "mean_abs_all_points_vs_box": round(sum(box_gaps) / len(box_gaps), 3) if box_gaps else None,
            "games_with_box_point_mismatch": sum(1 for gap in box_gaps if gap > 0.5),
            "median_max_player_minute_gap": round(sorted(minute_gaps)[len(minute_gaps) // 2], 3) if minute_gaps else None,
            "games_with_minute_gap_over_2": sum(1 for gap in minute_gaps if gap > 2),
        },
        "leaders": leaders,
    }
    path = DATA / "ranks" / "most-consistent.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    manifest = {
        "season": SEASON,
        "generated_for": "quarter scoring ranks",
        "files": {
            "data/2026-27/quarters/q1.csv": "Points and minutes scored in the 1st quarter",
            "data/2026-27/quarters/q2.csv": "Points and minutes scored in the 2nd quarter",
            "data/2026-27/quarters/q3.csv": "Points and minutes scored in the 3rd quarter",
            "data/2026-27/quarters/q4.csv": "Points and minutes scored in the 4th quarter",
            "data/2026-27/quarters/season.csv": "Full-game points, used for the season scoring rank",
            "data/2026-27/ranks/player-quarter-ranks.csv": "One row per player with season rank and each quarter rank",
            "data/2026-27/ranks/most-consistent.json": "Players qualified in all four quarters, best average rank first",
            "data/2026-27/ranks/quarter-kings.csv": "The rank-1 scorer in each quarter",
            "data/2026-27/ranks/rank-variability.csv": "Players qualified in all four quarters, smallest rank spread first",
            "data/2026-27/ranks/trade-fits.json": "Three fourth-quarter roster fits from the quarter scoring",
        },
        "through": payload["through"],
        "games": game_count,
        "validation": payload["validation"],
    }
    (DATA / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only-game", help="Parse one ESPN game id and print a validation report")
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()

    if args.only_game:
        summary = load_summary(args.only_game)
        parsed = parse_game(summary)
        if not parsed:
            print("game skipped")
            return 1
        print(json.dumps({k: parsed[k] for k in [
            "game_id", "date", "sub_errors", "unknown_points",
            "player_quarter_points", "regulated_box", "player_all_points",
            "box_points", "mean_minute_gap", "max_minute_gap",
        ]}, indent=2))
        # Show a few players with box vs tracked.
        print("PLAYER CHECK")
        for player_id, player in parsed["players"].items():
            tracked_pts = sum(v for k, v in parsed["points"].get(player_id, {}).items() if int(k) <= 4)
            tracked_min = sum(v for k, v in parsed["seconds"].get(player_id, {}).items() if int(k) <= 4) / 60
            ot_pts = sum(v for k, v in parsed["points"].get(player_id, {}).items() if int(k) > 4)
            if not player["played"] and tracked_pts == 0:
                continue
            gap = abs((tracked_min + 0) - player["box_min"])
            pt_gap = abs((tracked_pts + ot_pts) - player["box_pts"])
            if gap > 1.2 or pt_gap > 0.1:
                print(
                    f"{player['name']:24} box {player['box_pts']:5} / {player['box_min']:5.1f}m"
                    f"  tracked {tracked_pts + ot_pts:5} / {tracked_min:5.1f}m"
                    f"  gap {gap:4.1f}m"
                )
        return 0

    print("collecting schedule", SEASON_START, "to", SEASON_END)
    ids = collect_game_ids()
    print("games", len(ids))
    parsed_games: list[dict] = []
    failures = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(load_summary, game_id): game_id for game_id in ids}
        done = 0
        for future in as_completed(futures):
            game_id = futures[future]
            done += 1
            try:
                summary = future.result()
                parsed = parse_game(summary)
                if parsed:
                    parsed_games.append(parsed)
            except Exception as exc:  # noqa: BLE001 — keep the batch going and report.
                failures.append((game_id, str(exc)))
            if done % 25 == 0 or done == len(ids):
                print(f"fetched {done}/{len(ids)} parsed {len(parsed_games)} failed {len(failures)}")

    if failures:
        print("FAILURES")
        for game_id, message in failures[:20]:
            print(game_id, message)

    players, _team_games = aggregate(parsed_games)
    rows = rank_players(players)
    write_outputs(rows, parsed_games, len(parsed_games))
    leaders = most_consistent(rows, 5)
    print("MOST CONSISTENT")
    for row in leaders:
        print(
            row["player_name"],
            "avg", row["average_quarter_rank"],
            "ranks", row["q1_rank"], row["q2_rank"], row["q3_rank"], row["q4_rank"],
            "ppg", row["q1_ppg"], row["q2_ppg"], row["q3_ppg"], row["q4_ppg"],
        )
    point_gaps = [abs(game["player_quarter_points"] - game["regulated_box"]) for game in parsed_games]
    print(
        "quarter point mismatches",
        sum(1 for gap in point_gaps if gap > 0),
        "of",
        len(parsed_games),
        "mean gap",
        round(sum(point_gaps) / len(point_gaps), 3) if point_gaps else None,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
