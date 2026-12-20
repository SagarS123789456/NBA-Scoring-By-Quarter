"""Draw the GitHub stat cards: headshots, team-color rings, and bars.

The ring color is the franchise primary from ESPN. When that primary is
near-black and would disappear on the board, the official alternate is used
(Spurs silver, Nuggets gold, and the same case for a few other clubs).
"""

from __future__ import annotations

import csv
import json
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "2026-27"
OUT = ROOT / "visuals"
CACHE = OUT / ".cache" / "headshots"
FONTS = Path(r"C:\Windows\Fonts")

BG = (16, 17, 20)
INK = (244, 244, 245)
MUTED = (155, 155, 163)
HAIR = (42, 44, 50)
TRACK = (38, 40, 46)
FACE_BG = (28, 29, 34)

# ESPN franchise colors, primary then alternate. No leading hash.
TEAM_COLORS = {
    "ATL": ("c8102e", "fdb927"),
    "BOS": ("008348", "ffffff"),
    "BKN": ("000000", "ffffff"),
    "CHA": ("008ca8", "1d1060"),
    "CHI": ("ce1141", "000000"),
    "CLE": ("860038", "bc945c"),
    "DAL": ("0064b1", "bbc4ca"),
    "DEN": ("0e2240", "fec524"),
    "DET": ("1d428a", "c8102e"),
    "GS": ("fdb927", "1d428a"),
    "GSW": ("fdb927", "1d428a"),
    "HOU": ("ce0e2d", "000000"),
    "IND": ("0c2340", "ffd520"),
    "LAC": ("12173f", "c8102e"),
    "LAL": ("552583", "fdb927"),
    "MEM": ("5d76a9", "12173f"),
    "MIA": ("98002e", "000000"),
    "MIL": ("00471b", "eee1c6"),
    "MIN": ("266092", "79bc43"),
    "NO": ("0a2240", "b4975a"),
    "NOP": ("0a2240", "b4975a"),
    "NY": ("1d428a", "f58426"),
    "NYK": ("1d428a", "f58426"),
    "OKC": ("007ac1", "ef3b24"),
    "ORL": ("0150b5", "9ca0a3"),
    "PHI": ("1d428a", "e01234"),
    "PHX": ("29127a", "e56020"),
    "POR": ("e03a3e", "000000"),
    "SAC": ("5a2d81", "6a7a82"),
    "SA": ("000000", "c4ced4"),
    "SAS": ("000000", "c4ced4"),
    "TOR": ("d91244", "000000"),
    "UTA": ("4e008e", "79a3dc"),
    "UTAH": ("4e008e", "79a3dc"),
    "WSH": ("e31837", "002b5c"),
}


def rgb(value: str) -> tuple[int, int, int]:
    value = value.strip().lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def luminance(color: tuple[int, int, int]) -> float:
    def channel(part: int) -> float:
        c = part / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(part) for part in color)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def team_hue(abbr: str) -> tuple[int, int, int]:
    primary, alternate = TEAM_COLORS.get(abbr, ("f4f4f5", "9b9ba3"))
    chosen = rgb(primary)
    if luminance(chosen) < 0.045:
        chosen = rgb(alternate)
    return chosen


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def wrap(text: str, chosen: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        trial = word if not current else f"{current} {word}"
        if chosen.getlength(trial) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def fit(text: str, max_width: int, start: int, face: str = "segoeuib.ttf", minimum: int = 15) -> ImageFont.FreeTypeFont:
    size = start
    while size > minimum:
        chosen = font(face, size)
        if chosen.getlength(text) <= max_width:
            return chosen
        size -= 1
    return font(face, minimum)


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def headshot(player_id: str) -> Image.Image:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{player_id}.png"
    if not path.exists() or path.stat().st_size < 500:
        url = f"https://a.espncdn.com/i/headshots/nba/players/full/{player_id}.png"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                path.write_bytes(resp.read())
        except Exception:
            return Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    try:
        return Image.open(path).convert("RGBA")
    except Exception:
        return Image.new("RGBA", (200, 200), (0, 0, 0, 0))


def cover_face(image: Image.Image, size: int) -> Image.Image:
    image = image.convert("RGBA")
    alpha = image.getchannel("A")
    if alpha.getextrema()[0] < 250:
        bbox = alpha.point(lambda p: 255 if p > 20 else 0).getbbox()
        if bbox:
            image = image.crop(bbox)
    width, height = image.size
    if width <= 0 or height <= 0:
        return Image.new("RGBA", (size, size), (*FACE_BG, 255))
    scale = max(size / width, size / height)
    resized = image.resize((max(size, int(width * scale)), max(size, int(height * scale))), Image.Resampling.LANCZOS)
    left = max(0, (resized.width - size) // 2)
    top = max(0, (resized.height - size) // 2 - size // 14)
    return resized.crop((left, top, left + size, top + size))


def avatar(player_id: str, hue: tuple[int, int, int], diameter: int = 168, ring: int = 7) -> Image.Image:
    scale = 4
    face_d = diameter * scale
    ring_px = ring * scale
    total = face_d + ring_px * 2
    plate = Image.new("RGBA", (total, total), (0, 0, 0, 0))
    draw = ImageDraw.Draw(plate)
    draw.ellipse((0, 0, total - 1, total - 1), fill=(*hue, 255))
    face = cover_face(headshot(player_id), face_d)
    disc = Image.new("RGBA", (face_d, face_d), (*FACE_BG, 255))
    disc.paste(face, (0, 0), face)
    mask = Image.new("L", (face_d, face_d), 0)
    ImageDraw.Draw(mask).ellipse((1, 1, face_d - 2, face_d - 2), fill=255)
    plate.paste(disc, (ring_px, ring_px), mask)
    return plate.resize((diameter + ring * 2, diameter + ring * 2), Image.Resampling.LANCZOS)


def new_board(width: int, height: int) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGBA", (width, height), (*BG, 255))
    return image, ImageDraw.Draw(image)


def save(image: Image.Image, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(OUT / name, "PNG", optimize=True)


def through_label(manifest: dict) -> str:
    _year, month, day = manifest["through"].split("-")
    months = {
        "01": "JAN", "02": "FEB", "03": "MAR", "04": "APR", "05": "MAY", "06": "JUN",
        "07": "JUL", "08": "AUG", "09": "SEP", "10": "OCT", "11": "NOV", "12": "DEC",
    }
    return f"{months[month]} {int(day)}"


def ordinal(value: str | int) -> str:
    number = int(value)
    if 10 <= number % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{suffix}"


def footer(draw: ImageDraw.ImageDraw, width: int, height: int, sentence: str) -> None:
    body = font("segoeui.ttf", 18)
    draw.text((48, height - 46), sentence, font=body, fill=MUTED, anchor="ls")


def header_block(draw: ImageDraw.ImageDraw, eyebrow: str, title: str, deck: str) -> int:
    draw.text((48, 40), eyebrow, font=font("segoeuib.ttf", 16), fill=MUTED, anchor="lt")
    draw.text((48, 68), title, font=font("segoeuib.ttf", 48), fill=INK, anchor="lt")
    draw.text((48, 132), deck, font=font("segoeui.ttf", 22), fill=MUTED, anchor="lt")
    return 188


def rounded_bar(base: Image.Image, box: tuple[int, int, int, int], fill: tuple[int, int, int], radius: int) -> None:
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(overlay).rounded_rectangle(box, radius=radius, fill=(*fill, 255))
    base.alpha_composite(overlay)


def kings(manifest: dict, rows: list[dict]) -> None:
    width, height = 1760, 860
    image, draw = new_board(width, height)
    header_block(
        draw,
        f"2026–27  ·  {manifest['games']} GAMES THROUGH {through_label(manifest)}",
        "Kings of the quarter",
        "The player with the most points per game in that period.",
    )
    max_ppg = max(float(row["points_per_game"]) for row in rows) or 1
    left, right = 48, width - 48
    gap = 28
    col_w = (right - left - gap * 3) // 4
    top = 210
    for index, row in enumerate(rows):
        x = left + index * (col_w + gap)
        hue = team_hue(row["team"])
        draw.rounded_rectangle((x, top, x + col_w, height - 78), radius=18, fill=(22, 23, 27))
        draw.rectangle((x, top, x + col_w, top + 6), fill=hue)
        label = font("segoeuib.ttf", 15)
        draw.text((x + 24, top + 28), f"{row['place']}   {row['quarter'].upper()} QUARTER", font=label, fill=MUTED, anchor="lt")
        face = avatar(row["player_id"], hue, diameter=196, ring=8)
        image.alpha_composite(face, (x + (col_w - face.width) // 2, top + 64))
        name_font = fit(row["player_name"], col_w - 36, 28)
        draw.text((x + col_w / 2, top + 300), row["player_name"], font=name_font, fill=INK, anchor="mt")
        draw.text((x + col_w / 2, top + 338), row["team"], font=font("segoeuib.ttf", 16), fill=hue, anchor="mt")
        ppg = float(row["points_per_game"])
        draw.text((x + col_w / 2, top + 378), f"{ppg:.2f}", font=font("segoeuib.ttf", 54), fill=INK, anchor="mt")
        draw.text((x + col_w / 2, top + 440), "POINTS PER GAME", font=font("segoeui.ttf", 14), fill=MUTED, anchor="mt")
        bar_left = x + 24
        bar_right = x + col_w - 24
        bar_y = top + 478
        rounded_bar(image, (bar_left, bar_y, bar_right, bar_y + 14), TRACK, 7)
        fill_right = bar_left + max(14, int((bar_right - bar_left) * ppg / max_ppg))
        rounded_bar(image, (bar_left, bar_y, fill_right, bar_y + 14), hue, 7)
        games = f"{int(float(row['points']))} pts   ·   {row['games_played']} games"
        draw.text((x + col_w / 2, top + 512), games, font=font("segoeui.ttf", 16), fill=MUTED, anchor="mt")
    footer(draw, width, height, "Ranked among players with at least half their team’s games and 4 minutes per game in that quarter. Overtime is excluded.")
    save(image, "quarter-kings.png")


def leaderboard(manifest: dict, period: int, rows: list[dict]) -> None:
    names = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th"}
    width, height = 1680, 1040
    image, draw = new_board(width, height)
    quarter = names[period]
    leader = rows[0]
    hue = team_hue(leader["team"])
    header_block(
        draw,
        f"2026–27  ·  {manifest['games']} GAMES THROUGH {through_label(manifest)}",
        f"{quarter} quarter",
        "Points scored in this quarter, divided by games played.",
    )
    face = avatar(leader["player_id"], hue, diameter=112, ring=6)
    image.alpha_composite(face, (width - 48 - face.width, 36))
    king_font = fit(leader["player_name"], 420, 22)
    draw.text((width - 64 - face.width, 58), leader["player_name"], font=king_font, fill=INK, anchor="rt")
    draw.text((width - 64 - face.width, 92), f"{float(leader['points_per_game']):.2f}  PPG", font=font("segoeuib.ttf", 18), fill=hue, anchor="rt")
    max_ppg = max(float(row["points_per_game"]) for row in rows) or 1
    row_top = 210
    row_h = 92
    for index, row in enumerate(rows):
        y = row_top + index * row_h
        if index % 2 == 0:
            draw.rectangle((36, y, width - 36, y + row_h - 8), fill=(22, 23, 27))
        row_hue = team_hue(row["team"])
        draw.text((64, y + 38), str(row["rank"]), font=font("segoeuib.ttf", 22), fill=MUTED, anchor="lm")
        face = avatar(row["player_id"], row_hue, diameter=64, ring=4)
        image.alpha_composite(face, (108, y + 10))
        draw.text((196, y + 28), row["player_name"], font=fit(row["player_name"], 340, 24), fill=INK, anchor="lt")
        draw.text((196, y + 56), row["team"], font=font("segoeuib.ttf", 14), fill=row_hue, anchor="lt")
        bar_left, bar_right = 560, 1460
        bar_y = y + 36
        rounded_bar(image, (bar_left, bar_y, bar_right, bar_y + 16), TRACK, 8)
        ppg = float(row["points_per_game"])
        fill_right = bar_left + max(16, int((bar_right - bar_left) * ppg / max_ppg))
        rounded_bar(image, (bar_left, bar_y, fill_right, bar_y + 16), row_hue, 8)
        draw.text((1500, y + 44), f"{ppg:.2f}", font=font("segoeuib.ttf", 22), fill=INK, anchor="lm")
    footer(draw, width, height, f"Top eight qualified players in the {quarter} quarter. The bar length is points per game. Overtime is excluded.")
    save(image, f"q{period}-points-per-game.png")


def chart_panel(
    image: Image.Image,
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    series: list[dict],
    y_max: int,
    featured: str,
) -> None:
    left, top, right, bottom = box
    draw.rounded_rectangle(box, radius=18, fill=(22, 23, 27))
    pad_l, pad_r, pad_t, pad_b = 64, 28, 48, 112
    plot_l, plot_r = left + pad_l, right - pad_r
    plot_t, plot_b = top + pad_t, bottom - pad_b
    draw.text((left + 24, top + 18), "RANK IN EACH QUARTER", font=font("segoeuib.ttf", 14), fill=MUTED, anchor="lt")

    def y_of(rank: float) -> float:
        return plot_t + (rank - 1) / (y_max - 1) * (plot_b - plot_t)

    for tick in (1, 6, 11, 16, 21, y_max):
        if tick > y_max:
            continue
        y = y_of(tick)
        draw.line((plot_l, y, plot_r, y), fill=HAIR, width=1)
        draw.text((plot_l - 12, y), str(tick), font=font("segoeui.ttf", 13), fill=MUTED, anchor="rm")
    quarters = ["1st", "2nd", "3rd", "4th"]
    xs = [plot_l + i * (plot_r - plot_l) / 3 for i in range(4)]
    for x, label in zip(xs, quarters):
        draw.text((x, plot_b + 12), label, font=font("segoeui.ttf", 14), fill=MUTED, anchor="mt")
    for row in series:
        hue = team_hue(row["team"])
        ranks = [int(row[f"q{q}_rank"]) for q in (1, 2, 3, 4)]
        width = 5 if row["player_name"] == featured else 3
        points = [(xs[i], y_of(rank)) for i, rank in enumerate(ranks)]
        draw.line(points, fill=hue, width=width, joint="curve")
        for x, y in points:
            r = 6 if row["player_name"] == featured else 4
            draw.ellipse((x - r, y - r, x + r, y + r), fill=hue)
    legend_x = left + 24
    legend_y = bottom - 24
    for row in series:
        hue = team_hue(row["team"])
        face = avatar(row["player_id"], hue, diameter=28, ring=2)
        image.alpha_composite(face, (legend_x, legend_y - 16))
        short = row["player_name"].split()[-1]
        label = fit(short, 150, 14, minimum=12)
        draw.text((legend_x + 36, legend_y), short, font=label, fill=INK, anchor="lm")
        legend_x += 36 + int(label.getlength(short)) + 18


def steadiest(manifest: dict, rows: list[dict]) -> None:
    width, height = 1760, 900
    image, draw = new_board(width, height)
    hero = rows[0]
    hue = team_hue(hero["team"])
    header_block(
        draw,
        f"2026–27  ·  {manifest['games']} GAMES THROUGH {through_label(manifest)}",
        "The rank that barely moves",
        "Standard deviation of the four quarter ranks. Lower means he scores in the same place every period.",
    )
    face = avatar(hero["player_id"], hue, diameter=220, ring=9)
    image.alpha_composite(face, (48, 230))
    draw.text((300, 250), hero["player_name"], font=fit(hero["player_name"], 460, 36), fill=INK, anchor="lt")
    draw.text((300, 300), hero["team"], font=font("segoeuib.ttf", 18), fill=hue, anchor="lt")
    draw.text((300, 348), f"{float(hero['rank_sd']):.2f}", font=font("segoeuib.ttf", 64), fill=INK, anchor="lt")
    draw.text((300, 424), "RANK SPREAD", font=font("segoeui.ttf", 16), fill=MUTED, anchor="lt")
    ranks = [hero[f"q{q}_rank"] for q in (1, 2, 3, 4)]
    labels = ["1ST", "2ND", "3RD", "4TH"]
    for index, (label, rank) in enumerate(zip(labels, ranks)):
        x = 300 + index * 110
        draw.rounded_rectangle((x, 470, x + 96, 560), radius=12, fill=(22, 23, 27))
        draw.rectangle((x, 470, x + 96, 476), fill=hue)
        draw.text((x + 48, 492), label, font=font("segoeuib.ttf", 13), fill=MUTED, anchor="mt")
        draw.text((x + 48, 518), str(rank), font=font("segoeuib.ttf", 28), fill=INK, anchor="mt")
    chart_panel(image, draw, (820, 220, width - 48, height - 78), rows[:3], 24, hero["player_name"])
    footer(draw, width, height, f"{hero['player_name']} is {ordinal(hero['season_rank'])} in the league at {float(hero['season_ppg']):.1f} points per game. He qualified in all four quarters.")
    save(image, "steadiest-ranks.png")


def best_average(manifest: dict, rows: list[dict]) -> None:
    width, height = 1760, 940
    image, draw = new_board(width, height)
    hero = rows[0]
    hue = team_hue(hero["team"])
    header_block(
        draw,
        f"2026–27  ·  {manifest['games']} GAMES THROUGH {through_label(manifest)}",
        "Best average rank",
        "Mean of the four quarter ranks. A player can lead this list and still drop off in one quarter.",
    )
    face = avatar(hero["player_id"], hue, diameter=188, ring=8)
    image.alpha_composite(face, (48, 230))
    draw.text((270, 246), hero["player_name"], font=fit(hero["player_name"], 500, 34), fill=INK, anchor="lt")
    draw.text((270, 294), hero["team"], font=font("segoeuib.ttf", 18), fill=hue, anchor="lt")
    draw.text((270, 340), f"{float(hero['average_quarter_rank']):.2f}", font=font("segoeuib.ttf", 60), fill=INK, anchor="lt")
    draw.text((270, 412), "AVERAGE RANK", font=font("segoeui.ttf", 16), fill=MUTED, anchor="lt")
    ranks = [int(hero[f"q{q}_rank"]) for q in (1, 2, 3, 4)]
    sentence = "  ·  ".join(f"Q{q} {rank}" for q, rank in zip((1, 2, 3, 4), ranks))
    draw.text((270, 470), sentence, font=font("segoeuib.ttf", 18), fill=INK, anchor="lt")
    draw.text((270, 508), f"{float(hero['season_ppg']):.1f} points per game for the season", font=font("segoeui.ttf", 18), fill=MUTED, anchor="lt")
    worst = max(int(row[f"q{q}_rank"]) for row in rows[:5] for q in (1, 2, 3, 4))
    chart_panel(image, draw, (820, 220, width - 48, height - 78), rows[:5], max(26, worst + 1), hero["player_name"])
    footer(draw, width, height, "Lines use each player’s franchise color. 1 is the top of the chart. Overtime points are not in any quarter.")
    save(image, "best-average-rank.png")


def trades(manifest: dict) -> None:
    payload = json.loads((DATA / "ranks" / "trade-fits.json").read_text(encoding="utf-8"))
    width, height = 1760, 1040
    image, draw = new_board(width, height)
    header_block(
        draw,
        f"2026–27  ·  {manifest['games']} GAMES THROUGH {through_label(manifest)}",
        "Three fourth-quarter fits",
        "A team whose fourth quarter drops, matched to a player who scores in that quarter.",
    )
    top = 200
    row_h = 250
    for index, trade in enumerate(payload["trades"]):
        y = top + index * row_h
        team_hue_color = team_hue(trade["team"])
        player_hue = team_hue(trade["player_team"])
        draw.rounded_rectangle((48, y, width - 48, y + row_h - 16), radius=18, fill=(22, 23, 27))
        draw.rectangle((48, y, 56, y + row_h - 16), fill=team_hue_color)
        draw.text((80, y + 22), f"{index + 1}", font=font("segoeuib.ttf", 28), fill=MUTED, anchor="lt")
        draw.text((128, y + 24), trade["team_name"].upper(), font=font("segoeuib.ttf", 26), fill=INK, anchor="lt")
        draw.text((128, y + 60), f"{trade['record']}   ·   4TH QUARTER {trade['team_q4_ppg']:.1f} PPG   ·   MARGIN {trade['team_q4_diff']:+.1f}", font=font("segoeui.ttf", 16), fill=MUTED, anchor="lt")
        body = font("segoeui.ttf", 17)
        for line_index, line in enumerate(wrap(trade["need"], body, 1040)[:2]):
            draw.text((128, y + 92 + line_index * 22), line, font=body, fill=INK, anchor="lt")
        face = avatar(trade["player_id"], player_hue, diameter=92, ring=5)
        image.alpha_composite(face, (width - 48 - 28 - face.width, y + 28))
        draw.text((width - 64 - face.width, y + 48), trade["player_name"], font=fit(trade["player_name"], 360, 24), fill=INK, anchor="rt")
        draw.text((width - 64 - face.width, y + 82), f"4TH  ·  {ordinal(trade['player_q4_rank'])}  ·  {trade['player_q4_ppg']:.2f} PPG", font=font("segoeuib.ttf", 16), fill=player_hue, anchor="rt")
        why_font = font("segoeui.ttf", 16)
        for line_index, line in enumerate(wrap(trade["why"], why_font, 1080)[:4]):
            draw.text((128, y + 142 + line_index * 20), line, font=why_font, fill=MUTED, anchor="lt")
    footer(draw, width, height, "Fits from quarter scoring only. Not a contract or salary proposal. Overtime is excluded from the quarter ranks.")
    save(image, "trade-fits.png")


def main() -> None:
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    kings(manifest, read_csv(DATA / "ranks" / "quarter-kings.csv"))
    for period in (1, 2, 3, 4):
        qualified = [row for row in read_csv(DATA / "quarters" / f"q{period}.csv") if row["qualified"] == "True"]
        leaderboard(manifest, period, qualified[:8])
    steady_rows = read_csv(DATA / "ranks" / "rank-variability.csv")
    steadiest(manifest, steady_rows)
    leaders = json.loads((DATA / "ranks" / "most-consistent.json").read_text(encoding="utf-8"))["leaders"]
    best_average(manifest, leaders)
    trades(manifest)
    print(f"wrote stat cards to {OUT}")


if __name__ == "__main__":
    main()
