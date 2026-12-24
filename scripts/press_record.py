"""Press the last year of GitHub contributions onto a vinyl record (SVG).

Each spoke is a week, each ring is a weekday, brighter means more contributions.
Standard library only. Needs GH_TOKEN and GH_LOGIN, or --from-json FILE for a
local preview (a list of ["YYYY-MM-DD", count] pairs).
"""
import datetime as dt
import json
import math
import os
import pathlib
import sys
import urllib.request

HERE = pathlib.Path(__file__).parent
OUT = HERE.parent / "assets"
GLYPHS = json.loads((HERE / "glyphs.json").read_text())
QUERY = """query($login:String!){user(login:$login){contributionsCollection{
contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""
THEMES = {
    "night": dict(ink="#ffe6ad", soft="#a9c4bd", rim="#5d6a6c"),
    "day": dict(ink="#17403c", soft="#4d6b66", rim="#17181c"),
}
HEAT = ["#26292f", "#7a3a1f", "#c9572a", "#f29a38", "#ffe08a"]


def fetch(login, token):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        data = json.load(res)
    if data.get("errors") or not data["data"]["user"]:
        sys.exit(f"GitHub API error: {data}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [(d["date"], d["contributionCount"]) for w in weeks for d in w["contributionDays"]]


def text(s, x, y, size, fill, face="b6"):
    font, out = GLYPHS[face], []
    scale = size / font["upm"]
    for ch in s:
        adv, path = font[ch]
        if path:
            out.append(f'<path transform="translate({x:.1f} {y}) scale({scale:.4f} {-scale:.4f})" d="{path}"/>')
        x += adv * size / 1000
    return f'<g fill="{fill}">{"".join(out)}</g>'


def level(count, top):
    return 0 if not count else min(4, 1 + int(3.999 * math.sqrt(count / top)))


def sector(cx, cy, r0, r1, a0, a1):
    p = lambda r, a: f"{cx + r * math.sin(a):.1f} {cy - r * math.cos(a):.1f}"
    return f"M{p(r0, a0)}L{p(r1, a0)}A{r1} {r1} 0 0 1 {p(r1, a1)}L{p(r0, a1)}A{r0} {r0} 0 0 0 {p(r0, a0)}Z"


def render(days, theme, unit):
    c, cx, cy = THEMES[theme], 210, 210
    counts = [n for _, n in days]
    top, total, active = max(counts + [1]), sum(counts), sum(n > 0 for n in counts)
    best = run = 0
    for n in counts:
        run = run + 1 if n else 0
        best = max(best, run)
    busy_day, busy = max(days, key=lambda d: d[1])
    busy_day = dt.date.fromisoformat(busy_day)

    first = dt.date.fromisoformat(days[0][0])
    first -= dt.timedelta((first.weekday() + 1) % 7)  # weeks start on Sunday
    weeks = (dt.date.fromisoformat(days[-1][0]) - first).days // 7 + 1
    step, gap = 2 * math.pi / (weeks + 1), 0.012  # one empty spoke marks the start

    o = [f'<circle cx="{cx}" cy="{cy}" r="200" fill="#15161a" stroke="{c["rim"]}" stroke-width="2"/>']
    for date, n in days:
        off = (dt.date.fromisoformat(date) - first).days
        a, r = (off // 7 + 0.5) * step, 82 + (off % 7) * 15.6
        o.append(f'<path fill="{HEAT[level(n, top)]}" d="{sector(cx, cy, r, r + 13.4, a + gap, a + step - gap)}"/>')
    o.append(f'<g class="sp"><circle cx="{cx}" cy="{cy}" r="68" fill="#d8402c"/>'
             f'<path d="M{cx} {cy}L{cx - 24} {cy - 63.6}A68 68 0 0 1 {cx + 24} {cy - 63.6}Z" fill="#f2b632"/></g>'
             f'<circle cx="{cx}" cy="{cy}" r="7" fill="#15161a"/>')

    o.append(text(f"{total:,}", 460, 122, 104, c["ink"], "b8"))
    o.append(text(f"{unit} in the last year", 464, 164, 28, c["soft"]))
    for i, line in enumerate([
        f"{active} active days",
        f"Longest streak {best} days",
        f"Busiest day {busy_day.day} {busy_day:%b}, with {busy}",
    ]):
        o.append(text(line, 464, 232 + i * 44, 30, c["ink"]))
    o.append(text("Quiet", 464, 382, 22, c["soft"]))
    for i, h in enumerate(HEAT):
        o.append(f'<rect x="{530 + i * 34}" y="362" width="28" height="24" rx="3" fill="{h}" stroke="{c["rim"]}"/>')
    o.append(text("loud", 712, 382, 22, c["soft"]))
    label = f"{total} {unit} in the last year, {active} active days, longest streak {best} days"
    css = (f".sp{{animation:sp 4s linear infinite;transform-origin:{cx}px {cy}px}}"
           "@keyframes sp{to{transform:rotate(360deg)}}"
           "@media (prefers-reduced-motion:reduce){.sp{animation:none}}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 420" width="900" height="420" role="img" '
            f'aria-label="{label}"><title>{label}</title><style>{css}</style>{"".join(o)}</svg>\n')


if __name__ == "__main__":
    unit = "contributions"
    if len(sys.argv) > 2 and sys.argv[1] == "--from-json":
        days = [tuple(d) for d in json.loads(pathlib.Path(sys.argv[2]).read_text())]
        unit = sys.argv[3] if len(sys.argv) > 3 else unit
    else:
        days = fetch(os.environ["GH_LOGIN"], os.environ["GH_TOKEN"])
    for theme in THEMES:
        (OUT / f"year-{theme}.svg").write_text(render(days, theme, unit), encoding="utf-8")
    print(f"pressed {len(days)} days, {sum(n for _, n in days)} {unit}")
