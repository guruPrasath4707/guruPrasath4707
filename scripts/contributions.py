"""Draw the last year of GitHub contributions as a 3D calendar.

It uses the same year and total as the counter on the GitHub profile page.

Needs GITHUB_TOKEN. Usage: python scripts/contributions.py LOGIN
Writes assets/contributions-dark.svg and assets/contributions-light.svg.
"""
import datetime as dt
import json
import math
import os
import pathlib
import sys
import urllib.request

THEMES = {
    "dark": {
        "text": "#e6edf3", "muted": "#9198a1",
        "ramp": ["#1b2430", "#0f4c5c", "#15808c", "#2cb5ad", "#8ff0d2"],
    },
    "light": {
        "text": "#1f2328", "muted": "#59636e",
        "ramp": ["#e6ebf0", "#a9dfdc", "#55b9b8", "#1b8790", "#0b4f61"],
    },
}
QUERY = """query($login:String!,$to:DateTime){user(login:$login){contributionsCollection(to:$to){
contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""


def fetch(login):
    # GitHub files commits under the author's local date, so in India a new day
    # starts 5.5 hours before UTC midnight. Ask up to the end of that day.
    india = dt.timezone(dt.timedelta(hours=5, minutes=30))
    to = f"{dt.datetime.now(india):%Y-%m-%d}T23:59:59Z"
    body = json.dumps({"query": QUERY, "variables": {"login": login, "to": to}}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    if data.get("errors"):
        raise SystemExit(data["errors"])
    calendar = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [(d["date"], d["contributionCount"])
            for week in calendar["weeks"] for d in week["contributionDays"]]
    return calendar["totalContributions"], sorted(days)


def best_streak(counts):
    best = run = 0
    for count in counts:
        run = run + 1 if count else 0
        best = max(best, run)
    return best


def shade(colour, factor):
    channels = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{int(c * factor):02x}" for c in channels)


def level(count):
    return 0 if count == 0 else 1 if count < 5 else 2 if count < 15 else 3 if count < 40 else 4


def polygon(points, fill):
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    return f'<polygon points="{path}" fill="{fill}"/>'


def draw(total, days, theme):
    counts = [count for _, count in days]
    # Column 0 is the oldest week shown; rows run Sunday to Saturday.
    def sunday(day):
        return day - dt.timedelta(days=(day.weekday() + 1) % 7)
    first = sunday(dt.date.fromisoformat(days[0][0]))
    cells = []
    for date, count in days:
        day = dt.date.fromisoformat(date)
        cells.append(((sunday(day) - first).days // 7, (day.weekday() + 1) % 7, count))

    half_w, half_h, gap = 9.4, 4.7, 0.88
    origin_x, origin_y = 90, 72
    shapes = []
    for column, row, count in sorted(cells, key=lambda c: (c[0] + c[1], c[0])):
        x = origin_x + (column - row) * half_w
        y = origin_y + (column + row) * half_h
        # Square root keeps one very busy day from flattening the rest.
        height = 2.5 + 7.5 * math.sqrt(count)
        w, h = half_w * gap, half_h * gap
        colour = theme["ramp"][level(count)]
        top = y - height
        shapes += [
            polygon([(x - w, top), (x, top + h), (x, y + h), (x - w, y)], shade(colour, 0.72)),
            polygon([(x + w, top), (x, top + h), (x, y + h), (x + w, y)], shade(colour, 0.52)),
            polygon([(x, top - h), (x + w, top), (x, top + h), (x - w, top)], colour),
        ]

    busiest = max(days, key=lambda d: d[1])
    day = dt.date.fromisoformat(busiest[0])
    facts = [
        (f"{total:,}", "contributions in the last year"),
        (f"{best_streak(counts)} days", "longest streak"),
        (f"{busiest[1]}", f"on the busiest day, {day.day} {day:%b}"),
    ]
    font = 'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif"'
    text = []
    for i, (value, label) in enumerate(facts):
        y = 62 + i * 68
        text.append(f'<text x="620" y="{y}" font-size="28" font-weight="600" fill="{theme["text"]}">{value}</text>')
        text.append(f'<text x="620" y="{y + 21}" font-size="14" fill="{theme["muted"]}">{label}</text>')
    text.append(f'<text x="24" y="376" font-size="13" fill="{theme["muted"]}">One block per day. Taller means more that day.</text>')
    label = f"3D contribution calendar: {facts[0][0]} contributions in the last year, longest streak {facts[1][0]}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 392" role="img" aria-label="{label}">'
            f'{"".join(shapes)}<g {font}>{"".join(text)}</g></svg>\n')


def main():
    total, days = fetch(sys.argv[1])
    assets = pathlib.Path(__file__).resolve().parent.parent / "assets"
    assets.mkdir(exist_ok=True)
    for name, theme in THEMES.items():
        (assets / f"contributions-{name}.svg").write_text(draw(total, days, theme), encoding="utf-8")


if __name__ == "__main__":
    main()
