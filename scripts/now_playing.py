"""Draw the "Now playing" hi-fi for the profile README (SVG, standard library only).

now-playing.json decides what is on the turntable:
  mode "auto"    whichever was worked on last: the pinned repo, or the public
                 repo you pushed to most recently. Comparing them needs
                 TRACK_TOKEN, a read-only token for the pinned private repo.
                 Without it the pinned track plays, with no date.
  mode "pinned"  always the pinned track.
Commit messages are never read into the drawing, and no private repo other than
the pinned one is ever looked at.
"""
import datetime as dt
import json
import math
import os
import pathlib
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).parent.parent
GLYPHS = json.loads((ROOT / "scripts/glyphs.json").read_text())
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
LABELS = {  # record label colours, matching the album sleeves
    "kelu": "#3f9a5f", "aegis-v2": "#ffc94d", "webcloak": "#ff7ad1",
    "paper-compass": "#e2583a", "mancave": "#d8402c", "saarthi-whackiest2026": "#ffc466",
}


def api(path, token):
    req = urllib.request.Request(f"https://api.github.com/{path}", headers={"Accept": "application/vnd.github+json"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def day(stamp):
    d = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(IST)
    return f"{d.day} {d:%B}"


def last_public_push():
    """Return (time, repo) of your latest public push outside the profile repo."""
    login, token = os.environ["GH_LOGIN"], os.environ.get("GH_TOKEN")
    for e in api(f"users/{login}/events/public?per_page=100", token):
        repo = e["repo"]["name"]
        if e["type"] == "PushEvent" and repo.lower() != f"{login}/{login}".lower():
            return e["created_at"], repo
    return "", None


def pick(cfg):
    """Return (repo name, title, subtitle, date or None)."""
    pinned = (cfg["repo"].split("/")[1], cfg["title"], cfg["subtitle"])
    if not os.environ.get("TRACK_TOKEN"):
        return (*pinned, None)
    try:
        commit = api(f"repos/{cfg['repo']}/commits?per_page=1", os.environ["TRACK_TOKEN"])[0]
        when = commit["commit"]["committer"]["date"]
    except (urllib.error.URLError, IndexError) as err:
        print(f"could not read the pinned repo ({err}), leaving the date out")
        return (*pinned, None)
    if cfg["mode"] == "auto":
        pushed, repo = last_public_push()
        if repo and pushed > when:
            about = api(f"repos/{repo}", os.environ.get("GH_TOKEN")).get("description") or ""
            name = repo.split("/")[1]
            return name, name, about, day(pushed)
    return (*pinned, day(when))


def clean(s, face):
    return "".join(c for c in s if c in GLYPHS[face] and len(c) == 1).strip()


def width(s, size, face):
    return sum(GLYPHS[face][c][0] for c in s) * size / 1000


def text(s, x, y, size, fill, face="b6", room=None):
    s = clean(s, face)
    if room and width(s, size, face) > room:
        size = max(size * room / width(s, size, face), size * 0.7)
        if width(s, size, face) > room + 0.5:
            while width(s + "...", size, face) > room:
                s = s[:-1].rstrip()
            s += "..."
    out, scale = [], size / GLYPHS[face]["upm"]
    for c in s:
        adv, path = GLYPHS[face][c]
        if path:
            out.append(f'<path transform="translate({x:.1f} {y}) scale({scale:.4f} {-scale:.4f})" d="{path}"/>')
        x += adv * size / 1000
    return f'<g fill="{fill}">{"".join(out)}</g>'


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")


def render(repo, title, subtitle, when):
    cx, cy, label = 150, 130, LABELS.get(repo.lower(), "#f2b632")
    o = ['<rect x="52" y="244" width="46" height="14" rx="4" fill="#3b2115"/><rect x="802" y="244" width="46" height="14" rx="4" fill="#3b2115"/>',
         '<rect x="4" y="6" width="892" height="240" rx="16" fill="#85502b"/><rect x="4" y="6" width="892" height="230" rx="16" fill="#b9743f"/>',
         '<g fill="none" stroke="#a5642f" stroke-width="3"><path d="M20 40Q240 28 460 44T880 34M20 206Q260 218 500 202T880 212"/></g>',
         '<rect x="22" y="22" width="296" height="198" rx="12" fill="#d8cfb4"/>',
         f'<circle cx="{cx}" cy="{cy - 9}" r="93" fill="#8fa6a0"/>']
    cy -= 9
    o.append(f'<circle cx="{cx}" cy="{cy}" r="87" fill="#15161a"/><g fill="none" stroke="#34373e" stroke-width="2">'
             + "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}"/>' for r in range(42, 84, 8)) + "</g>")
    o.append(f'<g class="sp"><path d="M{cx} {cy}L{cx + 54} {cy - 66}A85 85 0 0 1 {cx + 72} {cy - 46}Z" fill="#fff" opacity=".16"/>'
             f'<path d="M{cx} {cy}L{cx - 54} {cy + 66}A85 85 0 0 1 {cx - 72} {cy + 46}Z" fill="#fff" opacity=".16"/>'
             f'<circle cx="{cx}" cy="{cy}" r="32" fill="{label}"/>'
             f'<path d="M{cx} {cy}L{cx - 12} {cy - 29.7}A32 32 0 0 1 {cx + 12} {cy - 29.7}Z" fill="#fff" opacity=".6"/></g>'
             f'<circle cx="{cx}" cy="{cy}" r="4" fill="#d8cfb4"/>')
    o.append('<g class="arm"><path d="M284 52V146L222 172" fill="none" stroke="#5a6664" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"/>'
             '<path d="M232 160L210 170 216 183 238 173Z" fill="#22262b"/></g><circle cx="284" cy="52" r="17" fill="#8fa6a0"/><circle cx="284" cy="52" r="8" fill="#22262b"/>'
             '<circle cx="290" cy="200" r="7" fill="#ff7a2c"/>')
    o.append('<rect x="336" y="22" width="542" height="198" rx="12" fill="#102e2c"/><rect x="336" y="22" width="542" height="198" rx="12" fill="none" stroke="#d8cfb4" stroke-width="4"/>')
    o.append(text("Now playing", 364, 66, 26, "#a9c4bd"))
    o.append(text(title, 362, 132, 72, "#ffe6ad", "b8", room=490))
    o.append(text(subtitle, 364, 170, 27, "#ffffff", room=490))
    o.append(text(f"Last worked on {when}" if when else "On repeat", 364, 204, 23, "#a9c4bd"))
    for i in range(9):
        h = 16 + 26 * abs(math.sin(i * 1.9 + 0.6))
        o.append(f'<rect class="eq" style="animation-delay:-{i * 0.37 % 1.3:.2f}s" x="{742 + i * 13}" y="{76 - h:.0f}" width="8" height="{h:.0f}" rx="2" fill="{"#ff7a2c" if i % 3 == 1 else "#f2b632"}"/>')
    name = esc(f"Now playing: {title}. {subtitle}." + (f" Last worked on {when}." if when else ""))
    css = (f".sp{{animation:sp 3.2s linear infinite;transform-origin:{cx}px {cy}px}}@keyframes sp{{to{{transform:rotate(360deg)}}}}"
           ".arm{animation:arm 9s ease-in-out infinite alternate;transform-origin:284px 52px}@keyframes arm{to{transform:rotate(5deg)}}"
           ".eq{animation:eq 1.3s ease-in-out infinite alternate;transform-origin:0 76px}@keyframes eq{to{transform:scaleY(.25)}}"
           "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 262" width="900" height="262" role="img" aria-label="{name}">'
            f'<title>{name}</title><style>{css}</style>{"".join(o)}</svg>\n')


if __name__ == "__main__":
    track = pick(json.loads((ROOT / "now-playing.json").read_text(encoding="utf-8")))
    (ROOT / "assets/now-playing.svg").write_text(render(*track), encoding="utf-8")
    print("now playing:", track[1], "| date:", track[3])
