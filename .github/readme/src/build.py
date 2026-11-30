#!/usr/bin/env python3
"""Build the animated README images: the project carousel and the tech stack slideshow.

GitHub strips JavaScript and CSS from READMEs, but an SVG shown through <img> keeps its own
CSS animations. So both "interactive" pieces are self-contained SVGs with every image and font
embedded as a data URI (an SVG loaded as an image cannot fetch anything).

    python3 .github/readme/src/build.py           # rebuild the four SVGs
    python3 .github/readme/src/build.py --obra    # also re-render card-obra-half-*.webp (needs Chrome + cwebp)

Standard library only. Icons are from skillicons.dev (MIT), fonts are Inter and JetBrains Mono (OFL).
"""

from __future__ import annotations

import base64
import subprocess
import sys
from html import escape
from pathlib import Path

SRC = Path(__file__).resolve().parent
OUT = SRC.parent

EASE = "cubic-bezier(0.22, 1, 0.36, 1)"

THEMES = {
    "light": {
        "surface": "#ffffff", "border": "#d8dee4", "text": "#1f2328", "muted": "#59636e",
        "track": "#e6eaef", "accent": "#1a8a57", "dot": "#d0d7de",
        "chip_bg": "#eef2f5", "chip_border": "#d8dee5", "chip_text": "#1f2328",
    },
    "dark": {
        "surface": "#161c23", "border": "#2b3138", "text": "#eef2f6", "muted": "#9198a1",
        "track": "#2d343d", "accent": "#36d589", "dot": "#30363d",
        "chip_bg": "#262c35", "chip_border": "#2f3640", "chip_text": "#f1f7fc",
    },
}

# Order is the carousel order. Card art lives next to the README as card-<slug>-<theme>.webp.
PROJECTS = ["obra-half", "moodiary", "picklewhere", "cr8", "minima"]

# (title, [(skillicons id, label)], [chips]) per slide.
STACK = [
    ("Languages", [("ts", "TypeScript"), ("js", "JavaScript"), ("py", "Python"), ("dart", "Dart"),
                   ("java", "Java"), ("cs", "C#"), ("php", "PHP"), ("c", "C")], []),
    ("Web", [("react", "React"), ("nextjs", "Next.js"), ("tailwind", "Tailwind"), ("vite", "Vite"),
             ("html", "HTML"), ("css", "CSS")], []),
    ("Mobile & games", [("flutter", "Flutter"), ("dotnet", ".NET MAUI"), ("godot", "Godot")], []),
    ("Backend & data", [("nodejs", "Node.js"), ("express", "Express"), ("fastapi", "FastAPI"),
                        ("mongodb", "MongoDB"), ("firebase", "Firebase")], ["Socket.io", "Mongoose"]),
    ("AI & machine learning", [("pytorch", "PyTorch")],
     ["ONNX", "ConceptNet", "Groq", "Llama", "Gemini", "GPT", "Claude"]),
    ("Cloud & tools", [("vercel", "Vercel"), ("git", "Git"), ("github", "GitHub"), ("vscode", "VS Code"),
                       ("postman", "Postman")], ["DigitalOcean", "Render", "Railway"]),
    ("APIs", [], ["Google Places", "OpenStreetMap", "Firebase Cloud Messaging", "Resend"]),
]


def data_uri(path: Path, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def pct(x: float) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".") + "%"


def font_faces() -> str:
    inter = data_uri(SRC / "fonts/inter-latin.woff2", "font/woff2")
    mono = data_uri(SRC / "fonts/jbmono-latin.woff2", "font/woff2")
    return (
        f'@font-face{{font-family:"Inter";src:url({inter}) format("woff2");font-weight:100 900}}'
        f'@font-face{{font-family:"JetBrains Mono";src:url({mono}) format("woff2");font-weight:500}}'
    )


# --- Project carousel -------------------------------------------------------------------------
# A coverflow: the active card sits in the middle at full size, its neighbours peek in from the
# edges, smaller and faded. Every card runs the same keyframes, offset by its index.

def carousel(theme: str) -> str:
    c = THEMES[theme]
    n = len(PROJECTS)
    hold, move = 3.4, 0.8
    step = hold + move
    cycle = step * n
    w, h = 1000, 470
    cw, ch = 540, 408  # card art is 900x680
    cy = 4 + ch / 2
    side_scale, side_dx, far_dx, side_opacity = 0.86, 504, 1010, 0.62

    def pose(pos: int) -> str:
        dx = {0: 0, 1: side_dx, -1: -side_dx, 2: far_dx, -2: -far_dx}[pos]
        s = 1 if pos == 0 else side_scale
        o = {0: 1, 1: side_opacity, -1: side_opacity}.get(pos, 0)
        return f"transform:translate({dx}px,0px) scale({s});opacity:{o}"

    # Card path through one cycle, starting in the middle: 0 -> -1 -> -2 -> (jump off-screen) +2 -> +1 -> 0.
    hold_end = hold / cycle * 100
    seg = step / cycle * 100
    frames = [(0, 0), (hold_end, 0), (seg, -1), (seg + hold_end, -1), (2 * seg, -2),
              (2 * seg + hold_end, -2), (2 * seg + hold_end + 0.01, 2), (3 * seg + hold_end, 2),
              (4 * seg, 1), (4 * seg + hold_end, 1), (100, 0)]
    card_kf = "".join(f"{pct(p)}{{{pose(pos)}}}" for p, pos in frames)

    dot_gap = 28
    dot_x = [w / 2 + (i - (n - 1) / 2) * dot_gap for i in range(n)]
    dot_y = ch + 34
    pill_w = 26
    pill_frames = []
    for i in range(n):
        x = dot_x[i] - dot_x[0]
        pill_frames += [(i * seg, x), (i * seg + hold_end, x)]
    pill_frames.append((100, 0))
    pill_kf = "".join(f"{pct(p)}{{transform:translate({x}px,0px)}}" for p, x in pill_frames)
    fill_end = hold / step * 100

    css = (
        f".c{{animation:card {cycle}s {EASE} infinite}}"
        f"@keyframes card{{{card_kf}}}"
        f".pill{{animation:pill {cycle}s {EASE} infinite}}"
        f"@keyframes pill{{{pill_kf}}}"
        f".fill{{transform:scaleX(1);animation:fill {step}s linear infinite}}"
        f"@keyframes fill{{0%{{transform:scaleX(0)}}{pct(fill_end)}{{transform:scaleX(1)}}100%{{transform:scaleX(1)}}}}"
        "@media (prefers-reduced-motion:reduce){.c,.pill,.fill{animation:none}}"
    )
    start_pos = {0: 0, 1: 1, 2: 2, 3: -2, 4: -1}
    cards = []
    for i, slug in enumerate(PROJECTS):
        href = data_uri(OUT / f"card-{slug}-{theme}.webp", "image/webp")
        delay = -((n - i) % n) * step
        cards.append(
            f'<g transform="translate({w / 2} {cy})">'
            f'<g class="c" style="animation-delay:{delay:g}s;{pose(start_pos[i])}">'
            f'<image href="{href}" x="{-cw / 2}" y="{-ch / 2}" width="{cw}" height="{ch}"/></g></g>'
        )
    dots = "".join(f'<circle cx="{x}" cy="{dot_y}" r="4.5" fill="{c["dot"]}"/>' for x in dot_x)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
<title>Featured projects</title>
<defs>
<style>{css}</style>
<linearGradient id="edge" x1="0" x2="1" y1="0" y2="0">
<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="0.17" stop-color="#fff"/>
<stop offset="0.83" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>
</linearGradient>
<mask id="fade"><rect width="{w}" height="{h}" fill="url(#edge)"/></mask>
<clipPath id="pillclip"><rect x="{-pill_w / 2}" y="-4.5" width="{pill_w}" height="9" rx="4.5"/></clipPath>
</defs>
<g mask="url(#fade)">{''.join(reversed(cards))}</g>
{dots}
<g transform="translate({dot_x[0]} {dot_y})"><g class="pill"><g clip-path="url(#pillclip)">
<rect x="{-pill_w / 2}" y="-4.5" width="{pill_w}" height="9" fill="{c["dot"]}"/>
<g transform="translate({-pill_w / 2} 0)"><rect class="fill" y="-4.5" width="{pill_w}" height="9" fill="{c["accent"]}"/></g>
</g></g></g>
</svg>
"""


# --- Tech stack slideshow ---------------------------------------------------------------------
# One category per slide, with a stories-style segmented progress bar along the top.

def stack(theme: str) -> str:
    c = THEMES[theme]
    n = len(STACK)
    step = 3.2
    cycle = step * n
    win = 100 / n
    w, h, pad = 1000, 380, 40
    inner = w - 2 * pad
    seg_gap = 8
    seg_w = (inner - (n - 1) * seg_gap) / n
    tile, tile_gap = 92, 26
    mono_size = 17
    mono_adv = 0.6 * mono_size  # JetBrains Mono advance is 600/1000 em
    chip_h, chip_pad, chip_gap = 40, 18, 10

    css = [
        font_faces(),
        f"text{{font-family:Inter,-apple-system,'Segoe UI',sans-serif}}",
        f".mono{{font-family:'JetBrains Mono',ui-monospace,Menlo,monospace;font-weight:500}}",
        # The next slide starts entering (at the end of its cycle) while the current one leaves,
        # so the two cross over instead of leaving an empty frame between them.
        f".s{{opacity:0;animation:slide {cycle}s {EASE} infinite}}.s0{{opacity:1}}",
        f"@keyframes slide{{0%{{opacity:1;transform:translate(0px,0px)}}{pct(win - 1.8)}{{opacity:1;transform:translate(0px,0px)}}"
        f"{pct(win)}{{opacity:0;transform:translate(-24px,0px)}}{pct(100 - 2.2)}{{opacity:0;transform:translate(24px,0px)}}"
        f"100%{{opacity:1;transform:translate(0px,0px)}}}}",
        f".t{{animation:rise {cycle}s {EASE} infinite backwards}}",
        f"@keyframes rise{{0%{{opacity:1;transform:translate(0px,0px)}}{pct(win)}{{opacity:1;transform:translate(0px,0px)}}"
        f"{pct(win + 0.1)}{{opacity:0;transform:translate(0px,14px)}}{pct(100 - 2.2)}{{opacity:0;transform:translate(0px,14px)}}"
        f"100%{{opacity:1;transform:translate(0px,0px)}}}}",
        ".f{transform:scaleX(0)}.f0{transform:scaleX(1)}",
    ]
    for i in range(n):
        a, b = i * win, (i + 1) * win
        css.append(
            f".f{i}{{animation:seg{i} {cycle}s linear infinite}}"
            f"@keyframes seg{i}{{0%{{transform:scaleX(0)}}{pct(a)}{{transform:scaleX(0)}}"
            f"{pct(b)}{{transform:scaleX(1)}}99.99%{{transform:scaleX(1)}}100%{{transform:scaleX(0)}}}}"
        )
    css.append("@media (prefers-reduced-motion:reduce){.s,.t,.f{animation:none}}")

    segs = []
    for i in range(n):
        x = pad + i * (seg_w + seg_gap)
        segs.append(
            f'<rect x="{x:.2f}" y="40" width="{seg_w:.2f}" height="6" rx="3" fill="{c["track"]}"/>'
            f'<g transform="translate({x:.2f} 40)"><rect class="f f{i}" width="{seg_w:.2f}" height="6" rx="3" fill="{c["accent"]}"/></g>'
        )

    slides = []
    for i, (title, tiles, chips) in enumerate(STACK):
        delay = -((n - i) % n) * step
        parts = [
            f'<text class="mono" x="{pad}" y="96" font-size="{mono_size}" fill="{c["muted"]}">{i + 1:02d} / {n:02d}</text>',
            f'<text x="{pad - 2}" y="142" font-size="40" font-weight="600" letter-spacing="-0.8" fill="{c["text"]}">{escape(title)}</text>',
        ]
        k = 0
        for j, (icon, label) in enumerate(tiles):
            x = pad + j * (tile + tile_gap)
            href = data_uri(SRC / f"icons/{icon}-{theme}.svg", "image/svg+xml")
            parts.append(
                f'<g transform="translate({x} 172)"><g class="t" style="animation-delay:{delay + k * 0.06:.2f}s">'
                f'<image href="{href}" width="{tile}" height="{tile}"/>'
                f'<text x="{tile / 2}" y="{tile + 30}" text-anchor="middle" font-size="17" font-weight="500" fill="{c["muted"]}">{escape(label)}</text>'
                f"</g></g>"
            )
            k += 1
        cx, cy = pad, 318 if tiles else 172
        for chip in chips:
            cw = len(chip) * mono_adv + 2 * chip_pad
            parts.append(
                f'<g transform="translate({cx:.1f} {cy})"><g class="t" style="animation-delay:{delay + k * 0.06:.2f}s">'
                f'<rect x="0.75" y="0.75" width="{cw - 1.5:.1f}" height="{chip_h - 1.5}" rx="{chip_h / 2}" '
                f'fill="{c["chip_bg"]}" stroke="{c["chip_border"]}" stroke-width="1.5"/>'
                f'<text class="mono" x="{chip_pad}" y="26" font-size="{mono_size}" fill="{c["chip_text"]}">{escape(chip)}</text>'
                f"</g></g>"
            )
            cx += cw + chip_gap
            k += 1
        slides.append(f'<g class="s s{i}" style="animation-delay:{delay:g}s">{"".join(parts)}</g>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
<title>Tech stack</title>
<defs><style>{''.join(css)}</style></defs>
<rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="28" fill="{c["surface"]}" stroke="{c["border"]}" stroke-width="1.5"/>
{''.join(segs)}
{''.join(slides)}
</svg>
"""


def render_obra_card() -> None:
    chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    for theme in THEMES:
        png = SRC / f"obra-{theme}.png"
        subprocess.run([
            chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
            "--default-background-color=00000000", "--force-device-scale-factor=1", "--window-size=900,680",
            "--virtual-time-budget=3000", f"--screenshot={png}", f"{(SRC / 'obra-card.html').as_uri()}?theme={theme}",
        ], check=True, capture_output=True)
        subprocess.run(["cwebp", "-quiet", "-q", "90", "-alpha_q", "100", str(png),
                        "-o", str(OUT / f"card-obra-half-{theme}.webp")], check=True)
        png.unlink()


def main() -> None:
    if "--obra" in sys.argv:
        render_obra_card()
    for theme in THEMES:
        for name, build in (("carousel", carousel), ("stack", stack)):
            path = OUT / f"{name}-{theme}.svg"
            path.write_text(build(theme))
            print(f"{path.relative_to(OUT.parent.parent)}  {path.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
