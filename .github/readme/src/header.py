"""Draws the header of the profile README: python3 .github/readme/src/header.py

The lines are the engraved background of kentjester.vercel.app, traced as shapes. Each one swells
where the surface turns away from the light.
"""

from __future__ import annotations

import base64
import math
from html import escape
from pathlib import Path

SRC = Path(__file__).resolve().parent
OUT = SRC.parent
FONT = base64.b64encode((SRC / "fonts/jbmono-latin.woff2").read_bytes()).decode()

ALT = (
    "Kent Jester Gatchalian. Computer science student in Cebu. I build full-stack apps and put AI "
    "to work inside them. Looking for an internship. See my portfolio at kentjester.vercel.app."
)
THEMES = {
    "light": {"text": "#141716", "muted": "#5b615d", "on": "#ffffff", "ink": 0.62, "lit": False},
    "dark": {"text": "#eceeea", "muted": "#9aa19c", "on": "#141716", "ink": 0.58, "lit": True},
}
LAYOUTS = {
    "wide": {
        "size": (848, 300),
        # Which part of the surface to show, then where its raised fold sits.
        "place": (2400, 900, 680, 160),
        "name": (0, 72),
        "lines": ["Computer science student in Cebu. I build", "full-stack apps and put AI to work", "inside them."],
        "foot": "Looking for an internship.",
        "node": (560, 204),
    },
    "phone": {
        "size": (360, 380),
        "place": (2888, 814, 192, 246),
        "name": (0, 28),
        "lines": ["Computer science student in Cebu. I", "build full-stack apps and put AI to", "work inside them."],
        "foot": "Looking for an internship.",
        "node": (92, 292),
    },
}
GAP, RELIEF, STEP = 8.0, 250.0, 2.5
CHAR = 0.6  # JetBrains Mono: every character is 0.6em wide.


def fract(x: float) -> float:
    return x - math.floor(x)


def mix(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(a: float, b: float, x: float) -> float:
    t = min(max((x - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


def grain(x: float, y: float) -> float:
    a, b = fract(x * 0.1031), fract(y * 0.1031)
    d = a * (b + 33.33) + b * (a + 33.33) + a * (a + 33.33)
    a, b, c = a + d, b + d, a + d
    return fract((a + b) * c)


def noise(x: float, y: float) -> float:
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = (t * t * t * (t * (t * 6 - 15) + 10) for t in (x - ix, y - iy))
    top = mix(grain(ix, iy), grain(ix + 1, iy), fx)
    return mix(top, mix(grain(ix, iy + 1), grain(ix + 1, iy + 1), fx), fy)


def surface(x: float, y: float, place: tuple[float, float, float, float]) -> float:
    u, v = (x + place[0]) / 430 + 20, ((y + place[1]) / 430 + 20) * 0.5
    wx, wy = noise(u * 0.7 + 3, v * 0.7), noise(u * 0.7 + 11, v * 0.7 + 5)
    broad = noise(u * 0.8 + wx * 1.25, v * 0.8 + wy * 1.25)
    fold = 0.34 * math.exp(-((x - place[2]) ** 2 + (y - place[3]) ** 2) / 170**2)
    return broad * 0.82 + noise(u * 1.7 + wy * 1.3, v * 1.7 + wx * 1.3) * 0.18 + fold


def tone(x: float, y: float, place: tuple[float, float, float, float], lit: bool) -> tuple[float, float]:
    """How much ink goes here, and how fast the lines pass from one to the next."""
    h = surface(x, y, place)
    sx = (surface(x + STEP, y, place) - h) / STEP * RELIEF
    sy = (surface(x, y + STEP, place) - h) / STEP * RELIEF
    n = math.hypot(sx * 1.5, sy * 1.5, 1)
    light = math.hypot(0.62, 0.5, 0.6)
    bright = smoothstep(0.22, 0.98, max((sx * 1.5 * 0.62 + sy * 1.5 * 0.5 + 0.6) / n / light, 0))
    return (bright if lit else 1 - bright), max(1 + sy, 0.25)


def engrave(size: tuple[int, int], place: tuple[float, float, float, float], lit: bool, left: float) -> str:
    """Follows each line across and returns its outline."""
    width, height = size
    step = 8
    columns = [left + i * step for i in range(int((width - left) // step) + 2)]
    tracks: dict[int, list[tuple[float, float, float] | None]] = {}
    for c, x in enumerate(columns):
        previous = None
        for row in range(-10, height + 12, 2):
            level = (row + place[1] + surface(x, row, place) * RELIEF) / GAP
            if previous is not None and math.floor(level) > math.floor(previous):
                for k in range(math.floor(previous) + 1, math.floor(level) + 1):
                    y = row - 2 + 2 * (k - previous) / (level - previous)
                    ink, slope = tone(x, y, place, lit)
                    weight = mix(0.07, 0.6, ink * ink) * GAP / slope
                    track = tracks.setdefault(k, [None] * len(columns))
                    if track[c] is None:
                        track[c] = (x, y, min(weight, 6.5))
            previous = level
    shapes = []
    for k in sorted(tracks):
        run: list[tuple[float, float, float]] = []
        for point in [*tracks[k], None]:
            if point and (not run or abs(point[1] - run[-1][1]) < 14):
                run.append(point)
                continue
            if len(run) > 2:
                top = [(x, y - w / 2) for x, y, w in run]
                under = [(x, y + w / 2) for x, y, w in reversed(run)]
                shapes.append(outline(top) + outline(under, "L") + "z")
            run = [point] if point else []
    return "".join(shapes)


def outline(points: list[tuple[float, float]], start: str = "M") -> str:
    """A smooth curve through the points, in relative steps to keep the file small."""
    x, y = (round(v, 1) for v in points[0])
    path = f"{start}{x:g} {y:g}"
    middles = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(points, points[1:])]
    for (cx, cy), (mx, my) in zip(points[1:-1], middles[1:]):
        a, b, c, d = round(cx - x, 1), round(cy - y, 1), round(mx - x, 1), round(my - y, 1)
        path += f"q{a:g} {b:g} {c:g} {d:g}"
        x, y = round(x + c, 1), round(y + d, 1)
    ex, ey = points[-1]
    return path + f"l{round(ex - x, 1):g} {round(ey - y, 1):g}"


def header(theme: str, layout: str) -> str:
    colour, page = THEMES[theme], LAYOUTS[layout]
    width, height = page["size"]
    (nx, ny), (dx, dy) = page["name"], page["node"]
    wide = layout == "wide"
    name, label = "Kent Jester Gatchalian", "kentjester.vercel.app"
    left = width * 0.43 if wide else 0
    lines = engrave(page["size"], page["place"], colour["lit"], left - 8)

    text = "".join(
        f'<text x="{nx}" y="{ny + 34 + i * 24}" fill="{colour["text"]}">{escape(line)}</text>'
        for i, line in enumerate(page["lines"])
    )
    foot = ny + 34 + len(page["lines"]) * 24 + 8
    button = len(label) * 14 * CHAR + 32
    if wide:
        start, drop = nx + len(name) * 16 * CHAR + 14, dy - (ny - 5)
        bend = dx - 30 - drop
        wire = f"M{start:g} {ny - 5}H{bend:g}L{dx - 30} {dy}H{dx - 10}"
        # The lines fade out before the words and at every edge.
        fade = (
            '<linearGradient id="x"><stop offset=".43" stop-color="#000"/><stop offset=".78" stop-color="#fff"/>'
            '<stop offset=".88" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
        )
    else:
        wire = f"M{nx + 6} {foot + 16}V{dy - 24}L{nx + 30} {dy}H{dx - 10}"
        fade = (
            '<linearGradient id="x" x2="0" y2="1"><stop offset=".4" stop-color="#000"/>'
            '<stop offset=".66" stop-color="#fff"/></linearGradient>'
            # Clears the strokes from under the connecting line, and softens the right edge.
            '<linearGradient id="z"><stop offset=".06" stop-color="#000"/><stop offset=".5" stop-color="#000" stop-opacity="0"/>'
            '<stop offset=".86" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000"/></linearGradient>'
        )
    sides = "" if wide else f'<rect width="{width}" height="{height}" fill="url(#z)"/>'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img">
<title>{escape(ALT)}</title>
<style>
@font-face{{font-family:m;src:url(data:font/woff2;base64,{FONT})format("woff2");font-weight:100 800}}
text{{font:500 14px m,ui-monospace,monospace}}
.wire{{stroke-dasharray:1;animation:draw 900ms cubic-bezier(.22,1,.36,1) 300ms both}}
.ink{{animation:rise 1200ms cubic-bezier(.22,1,.36,1) both}}
.node{{animation:rise 600ms cubic-bezier(.22,1,.36,1) 800ms both}}
@keyframes draw{{from{{stroke-dashoffset:1}}to{{stroke-dashoffset:0}}}}
@keyframes rise{{from{{opacity:0;transform:translateY(12px)}}to{{opacity:1;transform:none}}}}
@media(prefers-reduced-motion:reduce){{.wire,.ink,.node{{animation:none}}}}
</style>
<defs>{fade}<linearGradient id="y" x2="0" y2="1"><stop stop-color="#000"/><stop offset=".2" stop-color="#000" stop-opacity="0"/><stop offset=".8" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000"/></linearGradient>
<mask id="f" maskUnits="userSpaceOnUse" x="0" y="0" width="{width}" height="{height}"><rect width="{width}" height="{height}" fill="url(#x)"/><rect width="{width}" height="{height}" fill="url(#y)"/>{sides}</mask></defs>
<g mask="url(#f)"><path class="ink" fill="{colour["text"]}" fill-opacity="{colour["ink"]}" d="{lines}"/></g>
<text x="{nx}" y="{ny}" fill="{colour["text"]}" style="font-size:16px;font-weight:700">{name}</text>
{text}
<text x="{nx}" y="{foot}" fill="{colour["muted"]}">{escape(page["foot"])}</text>
<path class="wire" pathLength="1" fill="none" stroke="{colour["text"]}" stroke-width="1.5" d="{wire}"/>
<g class="node"><circle cx="{dx}" cy="{dy}" r="9.5" fill="none" stroke="{colour["text"]}" stroke-width="1.5"/><circle cx="{dx}" cy="{dy}" r="5.5" fill="{colour["text"]}"/>
<rect x="{dx + 20}" y="{dy - 19}" width="{button:g}" height="38" rx="10" fill="{colour["text"]}"/><text x="{dx + 36}" y="{dy + 5}" fill="{colour["on"]}" style="font-weight:700">{label}</text></g>
</svg>
"""


if __name__ == "__main__":
    for theme in THEMES:
        for layout in LAYOUTS:
            path = OUT / f"header-{layout}-{theme}.svg"
            path.write_text(header(theme, layout))
            print(path.name, f"{path.stat().st_size / 1024:.0f} KB")
