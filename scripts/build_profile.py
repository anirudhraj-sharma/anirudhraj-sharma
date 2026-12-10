#!/usr/bin/env python3
"""Render the profile README card.

    python scripts/build_profile.py

Writes assets/profile-dark.svg, assets/profile-light.svg and assets/data.json.

Standard library only. GITHUB_TOKEN is used for the GitHub API when it is set;
without it the unauthenticated limit (60 requests an hour) is plenty. If a
fetch fails, the values saved in assets/data.json by the last good run are used
instead, so a network hiccup never produces an empty card.

GitHub shows README images through <img>, which blocks scripts, external
fonts and external images. Everything here is therefore self-contained: the
fonts are embedded as base64, the logos are inline paths and all motion is
CSS keyframes or SMIL.
"""

from __future__ import annotations

import base64
import colorsys
import datetime as dt
import html
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
SCRIPTS = ROOT / "scripts"
DATA_FILE = ASSETS / "data.json"
PORTRAIT_FILE = SCRIPTS / "portrait.txt"
ICONS_FILE = SCRIPTS / "icons.json"
FONT_FILES = {400: ASSETS / "fonts" / "plexmono-regular.woff2",
              700: ASSETS / "fonts" / "plexmono-bold.woff2"}

USER = "anirudhraj-sharma"
CALENDAR_URL = f"https://github.com/users/{USER}/contributions"
REPOS_URL = f"https://api.github.com/users/{USER}/repos?per_page=100&sort=pushed"
MAX_REPOS = 8
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# --------------------------------------------------------------------------
# Content. The wording is the profile owner's own; keep it verbatim.
# **double stars** mark phrases that are drawn in bold.
# --------------------------------------------------------------------------
FULL_NAME = "Anirudh Raj Sharma"
NAME_BIG = "ANIRUDH"
NAME_SMALL = "RAJ SHARMA"
TITLE = "AI Engineer | Full Stack Developer"
TAGLINE = "Always open to interesting conversations, collaborations, and new opportunities."
PROMPT_USER = "anirudh@ml-lab"
FIRMWARE = "ML-LAB FIRMWARE  REV 3.1"
ABOUT = [
    "Currently working on **RL/AI applications** and **data engineering pipelines**",
    "Exploring **Deep Learning**, **LLMs**, **MLOps**, and **RL**",
    "Open to collaborating on **open source ML projects** and **full stack apps**",
    "Passionate about turning raw data into production-ready intelligent systems",
    "Fun fact: Things might break in production, but give me a terminal and "
    "enough coffee — **I'll engineer my way out of it**",
]
# Function-key menu of the boot screen; the first entry is the open one.
MENU = ["SYSTEM", "NOTES", "REPOS", "TOOLBOX", "ACTIVITY"]

# --------------------------------------------------------------------------
# Palettes
# --------------------------------------------------------------------------
THEMES = {
    "dark": {
        "page": "#0d1117", "panel": "#161b22", "border": "#30363d",
        "text": "#e6edf3", "dim": "#7d8590", "accent": "#58a6ff",
        "ok": "#3fb950", "live": "#d29922",
        # inset panel that holds the whole boot screen
        "boot": "#010409",
        # Portrait screen. Each theme has its own art file: portrait-dark.txt
        # has dense characters where the photo is bright (light ink on a
        # dark screen), portrait-light.txt where it is dark (dark ink on a
        # light screen). "scan" tints the glyphs under the sweeping band.
        "screen": "#010409", "ink": "#3e74b2", "scan": "#ffffff", "scan_peak": ".3",  # ink dimmed to about 70%
        "levels": ["#151b23", "#033a16", "#196c2e", "#2ea043", "#56d364"],
        "unlit": 0.09, "glow": True,
        "dots": ["#ff5f57", "#febc2e", "#28c840"], "dot_edge": "none",
    },
    "light": {
        "page": "#ffffff", "panel": "#f6f8fa", "border": "#d0d7de",
        "text": "#1f2328", "dim": "#59636e", "accent": "#0969da",
        "ok": "#1a7f37", "live": "#9a6700",
        "boot": "#eef2f6",
        "screen": "#ffffff", "ink": "#0a3069", "scan": "#0a3069", "scan_peak": ".55",  # scan = ink: the shades never lighten
        "levels": ["#eff2f5", "#aceebb", "#4ac26b", "#2da44e", "#116329"],
        "unlit": 0.04, "glow": False,
        "dots": ["#ff5f57", "#febc2e", "#28c840"], "dot_edge": "#00000026",
    },
}

# --------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------
W = 960
PAD = 24                 # inner padding of a window body
LEFT, RIGHT = PAD, W - PAD
INNER = RIGHT - LEFT     # 912
TITLE_H = 38
GAP = 16                 # space between windows
FS = 13                  # body font size
ADV = 0.6                # advance width of every glyph, in em
LH = 22                  # body line height
BLOCK_LH = 1.3           # line height (em) at which block glyphs tile
# The photo is sampled into cells twice as tall as they are wide, so an ASCII
# portrait row is drawn 2 * ADV = 1.2 em tall to keep the face's proportions.
PORTRAIT_LH = 1.2
# Ink of the ramp " .:-=+*#%@" in the embedded font runs from the baseline to
# about 0.72 em ('#' 0.70, '%' and '@' 0.72). Portrait glyphs are stretched
# by PORTRAIT_LH / RAMP_INK so neighbouring rows touch and read as one image.
RAMP_INK = 0.72
PORTRAIT_W = 284         # width of the portrait screen; its height follows the art
PORTRAIT_MAX_H = 440


def cw(size: float = FS) -> float:
    """Width of one character cell."""
    return size * ADV


# 5x7 dot-matrix letters for the name ("#" = lit).
GLYPHS = {
    "A": ".###./#...#/#...#/#####/#...#/#...#/#...#",
    "B": "####./#...#/#...#/####./#...#/#...#/####.",
    "C": ".###./#...#/#..../#..../#..../#...#/.###.",
    "D": "####./#...#/#...#/#...#/#...#/#...#/####.",
    "E": "#####/#..../#..../####./#..../#..../#####",
    "F": "#####/#..../#..../####./#..../#..../#....",
    "G": ".###./#...#/#..../#.###/#...#/#...#/.####",
    "H": "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    "I": "#####/..#../..#../..#../..#../..#../#####",
    "J": "..###/...#./...#./...#./...#./#..#./.##..",
    "K": "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    "L": "#..../#..../#..../#..../#..../#..../#####",
    "M": "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    "N": "#...#/#...#/##..#/#.#.#/#..##/#...#/#...#",
    "O": ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    "P": "####./#...#/#...#/####./#..../#..../#....",
    "Q": ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    "R": "####./#...#/#...#/####./#.#../#..#./#...#",
    "S": ".####/#..../#..../.###./....#/....#/####.",
    "T": "#####/..#../..#../..#../..#../..#../..#..",
    "U": "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    "V": "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    "W": "#...#/#...#/#...#/#.#.#/#.#.#/#.#.#/.#.#.",
    "X": "#...#/#...#/.#.#./..#../.#.#./#...#/#...#",
    "Y": "#...#/#...#/.#.#./..#../..#../..#../..#..",
    "Z": "#####/....#/...#./..#../.#.../#..../#####",
    "-": "...../...../...../#####/...../...../.....",
    ".": "...../...../...../...../...../.##../.##..",
    " ": "...../...../...../...../...../...../.....",
}


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------
def http_get(url: str, headers: dict | None = None, tries: int = 3) -> bytes:
    hdrs = {"User-Agent": f"{USER}-profile-builder"}
    hdrs.update(headers or {})
    last: Exception | None = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last = exc
            if isinstance(exc, urllib.error.HTTPError) and exc.code in (401, 403, 404):
                break
            if attempt < tries - 1:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"GET {url} failed: {last}")


def fetch_calendar() -> dict:
    """Scrape the public contribution calendar (no auth needed)."""
    page = http_get(CALENDAR_URL, {"Accept": "text/html"}).decode("utf-8", "replace")
    cells = {}
    for m in re.finditer(r'<td\b[^>]*\bdata-date="(\d{4}-\d{2}-\d{2})"[^>]*>', page):
        tag = m.group(0)
        cid = re.search(r'\bid="([^"]+)"', tag)
        lvl = re.search(r'\bdata-level="(\d)"', tag)
        cells[cid.group(1) if cid else m.group(1)] = (m.group(1), int(lvl.group(1)) if lvl else 0)
    tips = {}
    for m in re.finditer(r'<tool-tip\b[^>]*\bfor="([^"]+)"[^>]*>(.*?)</tool-tip>', page, re.S):
        tips[m.group(1)] = html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip()
    if len(cells) < 300:
        raise RuntimeError(f"calendar page had only {len(cells)} day cells")

    days = []
    for cid, (date, level) in cells.items():
        tip = tips.get(cid, "")
        if re.match(r"No contributions", tip):
            count = 0
        else:
            m = re.match(r"([\d,]+)\s+contributions?\b", tip)
            # No tooltip: the level still tells us whether the day was active.
            count = int(m.group(1).replace(",", "")) if m else level
        days.append([date, level, count])
    days.sort()

    flat = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page))
    m = re.search(r"([\d,]+) contributions? in the last year", flat)
    total = int(m.group(1).replace(",", "")) if m else sum(d[2] for d in days)
    return {"total": total, "days": days}


def fetch_repos() -> list[dict]:
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    raw = json.loads(http_get(REPOS_URL, headers))
    if not isinstance(raw, list):
        raise RuntimeError("unexpected repos response")
    keep = [r for r in raw
            if not r.get("fork") and not r.get("archived")
            and r.get("name", "").lower() != USER.lower()]
    keep.sort(key=lambda r: r.get("pushed_at") or "", reverse=True)
    return [{
        "name": r["name"],
        "description": (r.get("description") or "").strip(),
        "language": r.get("language") or "",
        "stars": int(r.get("stargazers_count") or 0),
        "pushed_at": r.get("pushed_at") or "",
    } for r in keep[:MAX_REPOS]]


def empty_calendar(today: dt.date) -> dict:
    start = today - dt.timedelta(days=364 + (today.weekday() + 1) % 7)
    days = [[(start + dt.timedelta(days=i)).isoformat(), 0, 0]
            for i in range((today - start).days + 1)]
    return {"total": 0, "days": days}


def load_saved() -> dict:
    try:
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def streaks(days: list) -> tuple[int, int]:
    counts = [d[2] for d in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c > 0 else 0
        longest = max(longest, run)
    i = len(counts) - 1
    if i >= 0 and counts[i] == 0:      # today may still be empty
        i -= 1
    current = 0
    while i >= 0 and counts[i] > 0:
        current += 1
        i -= 1
    return current, longest


def when_label(iso: str, today: dt.date) -> str:
    """Absolute date ("Dec 10"), so an unchanged repo list renders identically
    on later days. The year is added once it is not the current one."""
    try:
        day = dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).date()
    except ValueError:
        return "unknown"
    label = f"{MONTHS[day.month - 1]} {day.day}"
    return label if day.year == today.year else f"{label} {day.year}"


# --------------------------------------------------------------------------
# Small SVG helpers
# --------------------------------------------------------------------------
def num(v: float) -> str:
    if abs(v - round(v)) < 1e-6:
        return str(int(round(v)))
    return f"{v:.2f}".rstrip("0").rstrip(".")


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def text(x: float, y: float, runs, size: float = FS, cls: str = "t", attrs: str = "") -> str:
    """One line of monospaced text. `runs` is a str or [(str, classes), ...].

    Every run gets its own x so columns stay put even if a fallback font
    with other widths is used.
    """
    if isinstance(runs, str):
        runs = [(runs, cls)]
    runs = [(s, c) for s, c in runs if s]
    fs = "" if size == FS else f' font-size="{num(size)}"'
    if len(runs) == 1:
        s, c = runs[0]
        return f'<text x="{num(x)}" y="{num(y)}" class="{c}"{fs}{attrs}>{esc(s)}</text>'
    spans, col = [], 0
    for s, c in runs:
        spans.append(f'<tspan x="{num(x + col * cw(size))}" class="{c}">{esc(s)}</tspan>')
        col += len(s)
    return f'<text y="{num(y)}"{fs}{attrs}>{"".join(spans)}</text>'


def runs_len(runs) -> int:
    return sum(len(s) for s, _ in runs)


def bold_runs(src: str, normal: str = "t", strong: str = "t b") -> list:
    parts = re.split(r"\*\*(.+?)\*\*", src)
    return [(p, strong if i % 2 else normal) for i, p in enumerate(parts) if p]


def wrap(runs, width: int) -> list:
    """Greedy word wrap of styled runs to `width` columns."""
    tokens = []
    for s, c in runs:
        for m in re.finditer(r"\S+\s*|\s+", s):
            tokens.append((m.group(0), c))
    lines, col = [[]], 0
    for tok, c in tokens:
        word = tok.rstrip(" ")
        if col and col + len(word) > width:
            lines.append([])
            col = 0
            if not word:
                continue
        lines[-1].append((tok, c))
        col += len(tok)
    out = []
    for line in lines:
        merged = []
        for s, c in line:
            if merged and merged[-1][1] == c:
                merged[-1] = (merged[-1][0] + s, c)
            else:
                merged.append((s, c))
        if merged:
            merged[-1] = (merged[-1][0].rstrip(" "), merged[-1][1])
        out.append(merged)
    return out


def wrap_even(runs, width: int) -> list:
    """Word wrap with lines of similar length (no lonely last word)."""
    lines = wrap(runs, width)
    if len(lines) > 1:
        for w in range(math.ceil(runs_len(runs) / len(lines)), width):
            tryout = wrap(runs, w)
            if len(tryout) == len(lines):
                return tryout
    return lines


def hex_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_hex(c) -> str:
    return "#" + "".join(f"{max(0, min(255, round(v))):02x}" for v in c)


def luminance(c) -> float:
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def is_yellow(color: str) -> bool:
    r, g, b = (v / 255 for v in hex_rgb(color))
    hue, _, sat = colorsys.rgb_to_hls(r, g, b)
    return 40 <= hue * 360 <= 65 and sat > 0.5


# Dark shapes drawn behind a kept-yellow logo so its cut-outs read dark, as
# on the real badge (24x24 icon units).
YELLOW_BACKINGS = {
    "JavaScript": '<rect x="1" y="1" width="22" height="22"/>',
    "HuggingFace": '<circle cx="12" cy="11.2" r="8.8"/>',
}


def legible(color: str, th: dict, bg_key: str = "panel", need: float = 3.0) -> str:
    """Brand colour nudged until it reads on the theme background (3:1)."""
    c, bg = hex_rgb(color), hex_rgb(th[bg_key])
    if contrast(c, bg) >= need:
        return rgb_hex(c)
    if max(c) - min(c) < 40:             # black / grey marks: use the text colour
        return th["text"]
    target = (255, 255, 255) if luminance(bg) < 0.5 else (0, 0, 0)
    for i in range(1, 41):
        t = i / 40
        m = tuple(a + (b - a) * t for a, b in zip(c, target))
        if contrast(m, bg) >= need:
            return rgb_hex(m)
    return th["text"]


# --------------------------------------------------------------------------
# Snake timing: the single source of every git-log animation time.
# --------------------------------------------------------------------------
class SnakeClock:
    """The snake feeds slowly and dashes across empty stretches, so most of
    the loop is spent where there is something to eat.

    Each step moves the head one cell along the route. A step onto a cell
    with contributions takes FEED seconds, a step within NEAR_CELLS cells of
    one takes NEAR seconds (it slows down on the way in and speeds up on
    the way out), and every other step takes DASH seconds.
    """
    FEED = 0.085
    NEAR = 0.04
    DASH = 0.012
    NEAR_CELLS = 2
    LEAD = 0.6       # snake fades in on the first cell
    SEGMENTS = 5
    LINGER = 0.3     # pause on the last cell before fading
    FADE = 0.5       # snake fade-out
    RESET = 0.7      # eaten cells light up again
    TAIL = 0.3       # quiet moment before the loop restarts

    def __init__(self, food: list[bool]):
        n = max(len(food), 1)
        food = list(food) or [False]
        # distance (in route cells) to the nearest cell with food
        far = n + self.NEAR_CELLS + 1
        dist, last = [far] * n, -far
        for i in range(n):
            if food[i]:
                last = i
            dist[i] = i - last
        last = n + far
        for i in reversed(range(n)):
            if food[i]:
                last = i
            dist[i] = min(dist[i], last - i)
        # the extra SEGMENTS-1 steps pull the tail onto the last cell
        self.times = [self.LEAD]
        for s in range(1, n + self.SEGMENTS - 1):
            if s >= n:
                step = self.NEAR
            elif food[s]:
                step = self.FEED
            elif dist[s] <= self.NEAR_CELLS:
                step = self.NEAR
            else:
                step = self.DASH
            self.times.append(self.times[-1] + step)
        self.cells = n
        self.move_end = self.times[-1]
        self.fade_end = self.move_end + self.LINGER + self.FADE
        self.reset_end = self.fade_end + self.RESET
        self.total = self.reset_end + self.TAIL

    def arrive(self, i: int) -> float:
        """When the head reaches route cell i."""
        return self.times[min(max(i, 0), len(self.times) - 1)]

    def kt(self, t: float) -> str:
        return f"{min(max(t / self.total, 0.0), 1.0):.5f}".rstrip("0").rstrip(".") or "0"

    def anim(self, attr: str, pairs: list) -> str:
        """SMIL <animate> from [(seconds, value), ...]."""
        times = ";".join(self.kt(t) for t, _ in pairs)
        vals = ";".join(str(v) for _, v in pairs)
        return (f'<animate attributeName="{attr}" values="{vals}" keyTimes="{times}" '
                f'dur="{num(self.total)}s" repeatCount="indefinite"/>')

    def eaten(self, i: int) -> str:
        a = self.arrive(i)
        return self.anim("opacity", [(0, 0), (a, 0), (a + self.FEED * 0.8, 0.85),
                                     (self.fade_end, 0.85), (self.reset_end, 0), (self.total, 0)])

    def visibility(self) -> str:
        return self.anim("opacity", [(0, 0), (self.LEAD * 0.8, 1), (self.move_end + self.LINGER, 1),
                                     (self.fade_end, 0), (self.total, 0)])

    def motion(self, route: list, k: int) -> str:
        """animateTransform for segment k (0 = head), lagging k cells behind."""
        last = len(route) - 1
        steps = last + self.SEGMENTS - 1
        frames = [(0.0, route[0])]
        for s in range(steps + 1):
            frames.append((self.arrive(s), route[max(0, min(s - k, last))]))
        frames.append((self.total, route[last]))
        keep = [frames[0]]
        for i in range(1, len(frames) - 1):
            (t0, p0), (t1, p1), (t2, p2) = frames[i - 1], frames[i], frames[i + 1]
            same_speed = abs((t1 - t0) - (t2 - t1)) < 1e-9
            same_move = (round(p1[0] - p0[0], 2), round(p1[1] - p0[1], 2)) == \
                        (round(p2[0] - p1[0], 2), round(p2[1] - p1[1], 2))
            if not (same_speed and same_move):
                keep.append(frames[i])
        keep.append(frames[-1])
        vals = ";".join(f"{num(x)},{num(y)}" for _, (x, y) in keep)
        times = ";".join(self.kt(t) for t, _ in keep)
        return (f'<animateTransform attributeName="transform" type="translate" values="{vals}" '
                f'keyTimes="{times}" dur="{num(self.total)}s" repeatCount="indefinite"/>')


# --------------------------------------------------------------------------
# Card
# --------------------------------------------------------------------------
class Card:
    def __init__(self, theme: str, data: dict, icons: dict, portrait: list[str], fonts: dict):
        self.name = theme
        self.th = THEMES[theme]
        self.data = data
        self.icons = icons
        self.portrait = portrait
        self.fonts = fonts
        self.out: list[str] = []
        self.defs: list[str] = []
        self.keyframes: list[str] = []
        self.y = 0.5

    def add(self, s: str) -> None:
        self.out.append(s)

    # ---- window chrome ----------------------------------------------------
    def window(self, cmd: str, caption: str, body) -> None:
        th, y = self.th, self.y
        start = len(self.out)
        body_h = math.ceil(body(y + TITLE_H))   # whole pixels keep strokes crisp
        h = TITLE_H + body_h
        chrome = [
            f'<rect x="0.5" y="{num(y)}" width="959" height="{num(h)}" rx="10" fill="{th["page"]}"/>',
            f'<path d="M0.5 {num(y + TITLE_H)}V{num(y + 10)}a10 10 0 0 1 10-10h939a10 10 0 0 1 10 10'
            f'V{num(y + TITLE_H)}z" fill="{th["panel"]}"/>',
            f'<path d="M0.5 {num(y + TITLE_H)}H959.5" stroke="{th["border"]}"/>',
        ]
        cy = y + TITLE_H / 2
        for i, col in enumerate(th["dots"]):
            edge = "" if th["dot_edge"] == "none" else f' stroke="{th["dot_edge"]}"'
            chrome.append(f'<circle cx="{22 + 20 * i}" cy="{num(cy)}" r="6" fill="{col}"{edge}/>')
        # bash-style prompt: user@host:path$ command
        base = cy + 4.5
        chrome.append(text(84, base, [(PROMPT_USER, "k b"), (":", "d"), ("~", "a b"),
                                      ("$ ", "d"), (cmd, "t")]))
        # caption in an outlined tag at the right end of the bar
        tag_w = len(caption) * cw(11) + 16
        chrome.append(f'<rect x="{num(RIGHT - tag_w + .5)}" y="{num(cy - 10.5)}" width="{num(tag_w - 1)}" '
                      f'height="21" rx="10.5" fill="none" stroke="{th["border"]}"/>')
        chrome.append(text(RIGHT - tag_w / 2, cy + 4, caption, 11, "d", attrs=' text-anchor="middle"'))
        self.out[start:start] = chrome
        self.add(f'<rect x="0.5" y="{num(y)}" width="959" height="{num(h)}" rx="10" '
                 f'fill="none" stroke="{th["border"]}"/>')
        self.y = y + h + GAP

    # ---- 1. boot screen ----------------------------------------------------
    def bios(self, top: float) -> float:
        th, d = self.th, self.data
        start = len(self.out)
        px0, px1 = 12, W - 12            # inset panel that holds the screen
        top += 12

        # firmware line + a checkpoint loading counter
        hy = top + 26
        self.add(text(LEFT, hy, FIRMWARE, 12, "a b"))
        label = "INIT model.ckpt "
        frames = [f"{v:3d}%" for v in range(0, 101, 5)]
        fx = RIGHT - runs_len([(label, ""), (frames[-1], ""), (" READY", "")]) * cw(12)
        t0, step = 0.15, 0.06
        for i, f in enumerate(frames[:-1]):
            self.add(text(fx, hy, [(label, "d"), (f, "t")], 12,
                          attrs=f' class="pf" style="animation:fr {num(step)}s linear {num(t0 + i * step)}s"'))
        done = t0 + (len(frames) - 1) * step
        self.add(text(fx, hy, [(label, "d"), (frames[-1], "t"), (" READY", "k b")], 12,
                      attrs=f' style="animation:up .01s linear {num(done)}s both"'))
        self.add(f'<path d="M{px0} {num(top + 39.5)}H{px1}" stroke="{th["border"]}"/>')

        # function-key menu; the open entry is bold and underlined
        x, ny = LEFT, top + 62
        c12 = cw(12)
        for i, item in enumerate(MENU):
            key = f"F{i + 1}"
            on = i == 0
            self.add(text(x, ny, [(key, "a b" if on else "d"), (" ", "t"), (item, "t b" if on else "d")], 12))
            if on:
                ux = x + (len(key) + 1) * c12
                self.add(f'<rect x="{num(ux)}" y="{num(ny + 4)}" width="{num(len(item) * c12)}" height="2" class="a"/>')
            x += (len(key) + len(item) + 4) * c12
        self.add(text(RIGHT - len("ESC EXIT") * c12, ny, [("ESC", "d b"), (" EXIT", "d")], 12))
        self.add(f'<path d="M{LEFT} {num(top + 75.5)}H{RIGHT}" stroke="{th["border"]}" stroke-dasharray="1 3"/>')

        # left: portrait screen, as tall as the art needs at this width
        bx, by, bw = LEFT, top + 92, PORTRAIT_W
        bh = self.portrait_box(bx, by, bw, PORTRAIT_MAX_H)

        # right: dot-matrix name, hanging from the top of the screen
        rx0 = bx + bw + 32
        avail = RIGHT - rx0
        cols_big = len(NAME_BIG) * 6 - 1
        big = min(14.0, math.floor(avail / cols_big))
        cols_small = len(NAME_SMALL) * 6 - 1
        small = min(round(big * 0.56, 1), math.floor(avail / cols_small))
        y_big = by + 4
        letters = self.dot_matrix(rx0, y_big, NAME_BIG, big, "db", 0.45, 0.09)
        y_small = y_big + 7 * big + 16
        self.dot_matrix(rx0, y_small, NAME_SMALL, small, "ds", 0.45 + letters * 0.09 + 0.1, 0.05)
        name_bottom = y_small + 7 * small

        # right: status lines typed one after another
        st = d["stats"]
        push = st["last_push"]
        lines = [
            ("[ROLE]", "k", [(TITLE, "t")]),
            ("[NOTE]", "a", [(TAGLINE, "t")]),
            ("[STAT]", "l", [("contrib(12mo)=", "d"), (f"{st['total']:,}", "t b"),
                             ("  streak=", "d"), (f"{st['current']}d", "t b"),
                             ("  best=", "d"), (f"{st['longest']}d", "t b")]),
            ("[PUSH]", "l", ([("latest push -> ", "d"), (push["repo"], "t b"), (f" ({push['when']})", "d")]
                             if push else [("no public pushes yet", "d")])),
        ]
        width = int(avail // cw())
        wrapped = [(tag, tag_cls, wrap_even(body, width - len(tag) - 1)) for tag, tag_cls, body in lines]
        n_lines = sum(len(w) for _, _, w in wrapped)
        # The signal readout under the portrait and the shell prompt share a
        # baseline. The status lines stand on that prompt, the name hangs from
        # the top, and a dotted rule splits the room left between them.
        cap_y = by + bh + 26
        stat_lh = LH + 2
        first = cap_y - 30 - (n_lines - 1) * stat_lh
        if first < name_bottom + 34:                 # short portrait: grow downwards
            first = name_bottom + 34
            cap_y = first + (n_lines - 1) * stat_lh + 30
        rule_y = round((name_bottom + first - 14) / 2) + 0.5
        if first - name_bottom >= 56:
            self.add(f'<path d="M{num(rx0)} {num(rule_y)}H{RIGHT}" stroke="{th["border"]}" stroke-dasharray="1 3"/>')
        y = first
        t = 2.0
        for tag, tag_cls, wlines in wrapped:
            for j, line in enumerate(wlines):
                runs = ([(tag, tag_cls + " b"), (" ", "t")] if j == 0 else [(" " * (len(tag) + 1), "t")]) + line
                n = runs_len(runs)
                dur = max(0.25, n * 0.022)
                self.add(text(rx0, y, runs))
                self.add(f'<rect class="cv" x="{num(rx0 - 1)}" y="{num(y - 15)}" width="{num(n * cw() + 2)}" '
                         f'height="21" fill="{th["boot"]}" '
                         f'style="animation:ty {num(dur)}s steps({n}) {num(t)}s both"/>')
                t += dur + 0.12
                y += stat_lh
            t += 0.2
        # shell prompt with a blinking block cursor
        y += 30 - stat_lh
        prompt = [(PROMPT_USER, "k b"), (":", "d"), ("~", "a b"), ("$", "d")]
        self.add(f'<g style="animation:up .01s linear {num(t)}s both">'
                 + text(rx0, y, prompt)
                 + f'<rect x="{num(rx0 + (runs_len(prompt) + 1) * cw())}" y="{num(y - 12)}" '
                   f'width="{num(cw())}" height="15" class="a" '
                   f'style="animation:bk .96s linear infinite"/></g>')
        # signal readout under the portrait
        rows = self.portrait or [""]
        size = f"{max(len(r) for r in rows)}x{len(rows)}"
        cap = [("CAM0 ", "d"), (size, "t"), (" SIGNAL ", "d"), ("LOCKED", "k b")]
        lx = bx + (bw - runs_len(cap) * cw(12)) / 2
        self.add(text(lx, cap_y, cap, 12, attrs=' style="animation:up .3s linear 1.9s both"'))

        bottom = max(cap_y, y) + 22
        self.out[start:start] = [
            f'<rect x="{px0 + .5}" y="{num(top + .5)}" width="{px1 - px0 - 1}" height="{num(bottom - top - 1)}" '
            f'rx="8" fill="{th["boot"]}" stroke="{th["border"]}"/>']
        return bottom + 12 - (top - 12)

    def portrait_box(self, x: float, y: float, w: float, max_h: float) -> float:
        """Portrait screen `w` wide and as tall as the art needs (at most
        `max_h`, at least square). Returns its height."""
        th = self.th
        rows = self.portrait or ["NO SIGNAL"]
        ncols = max(len(r) for r in rows) or 1
        # Block art (the placeholder) fills the whole 1.3 em line and tiles as
        # it is. An ASCII ramp portrait gets 1.2 em rows, its glyphs stretched
        # to fill them, in bold with a heavier outline so the dense end of the
        # ramp reads as solid tone. `asc` is the row top to baseline before
        # the stretch; `edge` is the outline width in em.
        blocks = any("\u2500" <= c <= "\u259f" for r in rows for c in r)
        if blocks or not self.portrait:
            lh, stretch, asc, weight, edge = BLOCK_LH, 1.0, 0.95, "", 0.04
        else:
            lh, stretch, asc, weight, edge = PORTRAIT_LH, PORTRAIT_LH / RAMP_INK, RAMP_INK, " b", 0.08
        pad = 12
        fs = min((w - 2 * pad) / (ncols * ADV), (max_h - 2 * pad) / (len(rows) * lh))
        tw, tht = ncols * ADV * fs, len(rows) * lh * fs
        h = math.ceil(max(tht + 2 * pad, w))
        tx, ty = x + (w - tw) / 2, y + (h - tht) / 2
        self.add(f'<rect x="{num(x + .5)}" y="{num(y + .5)}" width="{num(w - 1)}" height="{num(h - 1)}" '
                 f'rx="8" fill="{th["screen"]}" stroke="{th["border"]}"/>')
        spans = []
        for i, row in enumerate(rows):
            if row.strip():
                base = i * lh / stretch * fs + asc * fs
                spans.append(f'<tspan x="0" y="{num(base)}">{esc(row)}</tspan>')
        place = f"translate({num(tx)} {num(ty)})"
        if stretch != 1:
            place += f" scale(1 {stretch:.4f})"

        def art(cls: str, attrs: str = "") -> str:
            cls = f' class="{cls}"' if cls else ""
            return (f'<text{cls} font-size="{num(fs)}" transform="{place}"{attrs}>'
                    f'{"".join(spans)}</text>')
        # the outline in the ink colour also closes the anti-aliasing seams
        # between neighbouring glyphs
        self.add(art("ink" + weight, f' stroke="{th["ink"]}" stroke-width="{num(round(fs * edge, 2))}"'))
        # reveal top-down, one text row per step
        self.add(f'<rect class="cvy" x="{num(x + 2)}" y="{num(y + 2)}" width="{num(w - 4)}" height="{num(h - 4)}" '
                 f'fill="{th["screen"]}" style="animation:ry 1.3s steps({len(rows)}) .3s both"/>')
        # then a scan band sweeps down now and again. It is clipped to the
        # glyphs, so it only brightens ink and never paints the blank parts.
        band = 32
        self.defs.append(f'<clipPath id="scr">{art(weight.strip())}</clipPath>'
                         f'<linearGradient id="band" x1="0" y1="0" x2="0" y2="1">'
                         f'<stop offset="0" stop-color="{th["scan"]}" stop-opacity="0"/>'
                         f'<stop offset="1" stop-color="{th["scan"]}" stop-opacity="{th["scan_peak"]}"/></linearGradient>')
        self.keyframes.append(f"@keyframes sb{{0%{{transform:translateY(0)}}70%,100%{{transform:translateY({num(h + band)}px)}}}}")
        self.add(f'<g clip-path="url(#scr)"><rect class="scan" x="{num(x)}" y="{num(y - band)}" width="{num(w)}" '
                 f'height="{band}" fill="url(#band)" style="animation:sb 5.4s linear 1.8s infinite"/></g>')
        return h

    def dot_matrix(self, x: float, y: float, word: str, pitch: float, ref: str,
                   delay: float, stagger: float) -> int:
        """LED panel: faint unlit dots everywhere, lit dots spell `word`."""
        th = self.th
        size, r = pitch * 0.78, pitch * 0.22
        cols = len(word) * 6 - 1
        self.defs.append(
            f'<rect id="{ref}" width="{num(size)}" height="{num(size)}" rx="{num(r)}"/>'
            f'<pattern id="{ref}p" x="{num(x)}" y="{num(y)}" width="{num(pitch)}" height="{num(pitch)}" '
            f'patternUnits="userSpaceOnUse"><use href="#{ref}" fill="{th["accent"]}" '
            f'opacity="{th["unlit"]}"/></pattern>')
        self.add(f'<rect x="{num(x)}" y="{num(y)}" width="{num(cols * pitch)}" height="{num(7 * pitch)}" '
                 f'fill="url(#{ref}p)"/>')
        groups, n = [], 0
        for i, ch in enumerate(word):
            rows = GLYPHS.get(ch.upper(), GLYPHS[" "]).split("/")
            dots = []
            for ry, row in enumerate(rows):
                for rx, v in enumerate(row):
                    if v == "#":
                        dots.append(f'<use href="#{ref}" x="{num(x + (i * 6 + rx) * pitch)}" '
                                    f'y="{num(y + ry * pitch)}"/>')
            if dots:
                groups.append(f'<g style="animation:fl .45s linear {num(delay + n * stagger)}s both">'
                              f'{"".join(dots)}</g>')
                n += 1
        glow = ' filter="url(#glow)"' if th["glow"] else ""
        self.add(f'<g class="a"{glow}>{"".join(groups)}</g>')
        return n

    # ---- 2. about ---------------------------------------------------------
    def about(self, top: float) -> float:
        y = top + 34
        tx = LEFT + 22
        width = int((RIGHT - tx) // cw())
        for item in ABOUT:
            lines = wrap_even(bold_runs(item), width)
            self.add(f'<path d="M{LEFT + 4} {num(y - 9)}l6 4.5-6 4.5z" class="a"/>')
            for line in lines:
                self.add(text(tx, y, line))
                y += LH
            y += 6
        return y - top + 4

    # ---- 3. projects ------------------------------------------------------
    def projects(self, top: float) -> float:
        repos = self.data["repos"]
        y = top + 34
        if not repos:
            self.add(text(LEFT, y, "no public repositories yet", cls="d"))
            return 64
        total = int(INNER // cw())
        name_w = max(16, max(len(r["name"]) for r in repos) + 3)
        lang_w = max(len(r["language"] or "-") for r in repos)
        desc_w = total - name_w - lang_w - 3
        for r in repos:
            desc = r["description"]
            if len(desc) > desc_w:
                desc = desc[:desc_w - 1].rstrip(" ,.;:-—") + "…"
            self.add(text(LEFT, y, [(r["name"], "t b"), (" " * (name_w - len(r["name"])), "t"), (desc, "d")]))
            lang = r["language"] or "-"
            self.add(text(RIGHT - len(lang) * cw(), y, lang, cls="a"))
            y += 26
        return y - top + 2

    # ---- 4. stack ---------------------------------------------------------
    def stack(self, top: float) -> float:
        th = self.th
        per, gap, tile_h = 8, 10, 62
        tile_w = (INNER - (per - 1) * gap) / per
        y = top + 26
        for cat, items in self.icons.items():
            self.add(text(LEFT, y, cat, 11.5, "d"))
            self.add(f'<path d="M{num(LEFT + len(cat) * cw(11.5) + 10)} {num(y - 4.5)}H{RIGHT}" '
                     f'stroke="{th["border"]}" stroke-dasharray="2 4"/>')
            y += 12
            for idx, it in enumerate(items):
                row, col = divmod(idx, per)
                tx = LEFT + col * (tile_w + gap)
                ty = y + row * (tile_h + gap)
                self.tile(tx, ty, tile_w, tile_h, it)
            y += math.ceil(len(items) / per) * (tile_h + gap) + 20
        return y - top - 8

    def tile(self, x: float, y: float, w: float, h: float, it: dict) -> None:
        th = self.th
        self.add(f'<rect x="{num(x + .5)}" y="{num(y + .5)}" width="{num(w - 1)}" height="{num(h - 1)}" '
                 f'rx="8" fill="{th["panel"]}" stroke="{th["border"]}"/>')
        size = 26
        ix, iy = x + (w - size) / 2, y + 9
        s = size / 24
        name = it["name"]
        if it.get("glyph") == "database":
            # SQL is a language, not a product: a plain database glyph drawn
            # here instead of a vendor logo.
            col = legible(it.get("hex", "4479A1"), th)
            self.add(f'<g transform="translate({num(ix)} {num(iy)}) scale({num(s)})" fill="none" '
                     f'stroke="{col}" stroke-width="1.9"><ellipse cx="12" cy="5" rx="8" ry="3"/>'
                     f'<path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/></g>')
        elif it.get("missing") or not it.get("path"):
            # monogram: an acronym-like first word, else the initials
            first = name.split()[0]
            mono = first if first.isupper() and len(first) <= 3 else "".join(p[0] for p in name.split())[:3].upper()
            self.add(f'<rect x="{num(ix + 1)}" y="{num(iy + 1)}" width="{size - 2}" height="{size - 2}" rx="6" '
                     f'fill="none" stroke="{th["accent"]}" stroke-width="1.5"/>')
            fs = 11 if len(mono) <= 2 else 9
            self.add(text(ix + size / 2, iy + size / 2 + fs * 0.35, mono, fs, "a b",
                          attrs=' text-anchor="middle"'))
        else:
            brand = "#" + it.get("hex", "888888").lower()
            col = legible(brand, th)
            edge = ""
            if col != brand and is_yellow(brand):
                # Darkening a yellow badge turns it olive. Keep the brand
                # yellow, give it a thin darker rim, and put the dark marks
                # (the JS letters, the face) back behind its cut-outs.
                col = brand
                rim = rgb_hex(tuple(v * 0.55 for v in hex_rgb(brand)))
                edge = f' stroke="{rim}" stroke-width="1" stroke-linejoin="round" paint-order="stroke"'
                if name in YELLOW_BACKINGS:
                    self.add(f'<g transform="translate({num(ix)} {num(iy)}) scale({num(s)})" fill="#1f2328">'
                             f'{YELLOW_BACKINGS[name]}</g>')
            self.add(f'<path transform="translate({num(ix)} {num(iy)}) scale({num(s)})" fill="{col}"{edge} '
                     f'd="{it["path"]}"/>')
        self.add(text(x + w / 2, y + h - 12, name, 11, "t", attrs=' text-anchor="middle"'))

    # ---- 5. git log -------------------------------------------------------
    def gitlog(self, top: float) -> float:
        th = self.th
        days = self.data["calendar"]["days"]
        dates = [dt.date.fromisoformat(d[0]) for d in days]
        first = dates[0] - dt.timedelta(days=(dates[0].weekday() + 1) % 7)   # the Sunday before
        cells = []
        for (iso, level, count), day in zip(days, dates):
            week, dow = (day - first).days // 7, (day.weekday() + 1) % 7
            cells.append((week, dow, level, count, day))
        weeks = max(c[0] for c in cells) + 1
        label_w = 30
        pitch = min(16.0, math.floor((INNER - label_w) / weeks))
        cs = pitch - 4
        gw = weeks * pitch - (pitch - cs)
        gx = LEFT + (INNER - label_w - gw) / 2 + label_w
        gy = top + 40
        self.defs.append(f'<rect id="cell" width="{num(cs)}" height="{num(cs)}" rx="{num(cs * 0.22)}"/>')

        # month labels: at the first week that holds a new month
        marks, prev = [], None
        for week in range(weeks):
            col = [c for c in cells if c[0] == week]
            month = min(col, key=lambda c: c[1])[4].month
            if month != prev:
                marks.append((week, month))
                prev = month
        if len(marks) > 1 and marks[1][0] - marks[0][0] < 3:
            marks.pop(0)
        for week, month in marks:
            self.add(text(gx + week * pitch, gy - 10, MONTHS[month - 1], 10.5, "d"))
        for dow, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
            self.add(text(gx - 8, gy + dow * pitch + cs * 0.5 + 3.5, name, 10.5, "d",
                          attrs=' text-anchor="end"'))

        grid = []
        for week, dow, level, _, _ in cells:
            grid.append(f'<use href="#cell" x="{num(gx + week * pitch)}" y="{num(gy + dow * pitch)}" '
                        f'class="c{level}"/>')
        self.add("".join(grid))

        # the snake: boustrophedon, week by week (down, then up, ...)
        order = sorted(cells, key=lambda c: (c[0], c[1] if c[0] % 2 == 0 else -c[1]))
        route = [(gx + c[0] * pitch, gy + c[1] * pitch) for c in order]
        clock = SnakeClock([c[2] > 0 for c in order])
        snake = ['<g class="snake">']
        for i, c in enumerate(order):
            if c[2] > 0:
                x, y = route[i]
                snake.append(f'<use href="#cell" x="{num(x)}" y="{num(y)}" class="c0" opacity="0">'
                             f'{clock.eaten(i)}</use>')
        snake.append("<g>" + clock.visibility())
        for k in reversed(range(clock.SEGMENTS)):
            op = 1 - k * 0.16
            snake.append(f'<use href="#cell" class="a" opacity="{num(op)}">{clock.motion(route, k)}</use>')
        snake.append("</g></g>")
        self.add("".join(snake))

        # footer: total, streaks, legend
        st = self.data["stats"]
        fy = gy + 7 * pitch + 24
        self.add(text(LEFT, fy, [(f"{st['total']:,}", "t b"), (" contributions in the last year", "t")], 12))
        mid = [("current streak ", "d"), (f"{st['current']}d", "l b"), ("  ·  longest ", "d"),
               (f"{st['longest']}d", "t b")]
        self.add(text(LEFT + (INNER - runs_len(mid) * cw(12)) / 2, fy, mid, 12))
        lx = RIGHT - (len("more") * cw(11) + 6 + 5 * (cs + 3) + 6 + len("less") * cw(11))
        self.add(text(lx, fy, "less", 11, "d"))
        lx += len("less") * cw(11) + 6
        for lv in range(5):
            self.add(f'<use href="#cell" x="{num(lx + lv * (cs + 3))}" y="{num(fy - cs + 1)}" class="c{lv}"/>')
        self.add(text(lx + 5 * (cs + 3) + 3, fy, "more", 11, "d"))
        self.snake_seconds = clock.total
        return fy - top + 22

    # ---- assembly ---------------------------------------------------------
    def style(self) -> str:
        th = self.th
        faces = "".join(
            f"@font-face{{font-family:'Boot Mono';font-weight:{w};"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2')}}"
            for w, b64 in self.fonts.items())
        levels = "".join(f".c{i}{{fill:{c}}}" for i, c in enumerate(th["levels"]))
        return (
            faces
            + "svg{font-size:13px}"
            + "text{font-family:'Boot Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;white-space:pre}"
            + f".t{{fill:{th['text']}}}.d{{fill:{th['dim']}}}.a{{fill:{th['accent']}}}"
            + f".k{{fill:{th['ok']}}}.l{{fill:{th['live']}}}.ink{{fill:{th['ink']}}}"
            + ".b{font-weight:700}" + levels
            + ".pf{opacity:0}"
            + ".cv{transform-box:fill-box;transform-origin:100% 50%}"
            + ".cvy{transform-box:fill-box;transform-origin:50% 100%}"
            + "@keyframes fr{from,to{opacity:1}}"
            + "@keyframes up{from{opacity:0}to{opacity:1}}"
            + "@keyframes ty{from{transform:scaleX(1)}to{transform:scaleX(0)}}"
            + "@keyframes ry{from{transform:scaleY(1)}to{transform:scaleY(0)}}"
            + "@keyframes bk{0%,55%{opacity:1}56%,100%{opacity:0}}"
            + "@keyframes fl{0%{opacity:0}30%{opacity:.9}42%{opacity:.35}58%,100%{opacity:1}}"
            + "".join(self.keyframes)
            + "@media (prefers-reduced-motion:reduce){*{animation:none!important}"
              ".cv,.cvy,.scan,.snake{display:none}}"
        )

    def render(self) -> str:
        self.window("./boot --verbose", "profile", self.bios)
        self.window("cat about.md", "about me", self.about)
        self.window("ls --sort=time repos/", "recent work", self.projects)
        self.window("tree stack/", "tech stack", self.stack)
        self.window("git log --since=12.months | heatmap", "last 12 months", self.gitlog)
        h = math.ceil(self.y - GAP + 0.5)
        if self.th["glow"]:
            self.defs.append('<filter id="glow" x="-5%" y="-15%" width="110%" height="130%">'
                             '<feGaussianBlur stdDeviation="2.2" result="b"/>'
                             '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')
        title = f"{FULL_NAME} — {TITLE}"
        desc = ("A BIOS boot screen and terminal windows: about me, recent projects, "
                "tech stack and a contribution graph with a snake. Updated daily.")
        notes = ("<!-- Built by scripts/build_profile.py; edit that, not this file. "
                 "Font: Boot Mono, a subset of IBM Plex Mono, SIL Open Font License 1.1 "
                 "(assets/fonts/OFL.txt). Brand logos: Simple Icons (CC0 1.0); marks belong to "
                 "their owners. JavaScript logo (c) 2011 Christopher Williams, MIT. GNU Bash logo "
                 "(c) 2016 ol' dirty bashnerds, MIT. Git Logo by Jason Long, CC BY 3.0. Apache Spark "
                 "logo, Apache License 2.0. Full texts: scripts/ICONS_LICENSE.md. -->")
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" '
            f'role="img" aria-labelledby="ttl dsc" xml:space="preserve">'
            f'<title id="ttl">{esc(title)}</title><desc id="dsc">{esc(desc)}</desc>{notes}'
            f'<style>{self.style()}</style><defs>{"".join(self.defs)}</defs>'
            + "".join(self.out) + "</svg>\n"
        )


# --------------------------------------------------------------------------
def portrait_path(theme: str) -> Path:
    """scripts/portrait-<theme>.txt, or the shared portrait.txt if it is missing."""
    themed = SCRIPTS / f"portrait-{theme}.txt"
    return themed if themed.is_file() else PORTRAIT_FILE


def read_portrait(theme: str) -> list[str]:
    try:
        text = portrait_path(theme).read_text(encoding="utf-8")
    except OSError:
        return []
    return trim_portrait(text)


def trim_portrait(text: str) -> list[str]:
    rows = text.replace("\t", "    ").splitlines()
    rows = [r.rstrip() for r in rows]
    while rows and not rows[-1]:
        rows.pop()
    while rows and not rows[0]:
        rows.pop(0)
    # centre the ink, not the file: drop the left margin shared by every row
    lead = min((len(r) - len(r.lstrip(" ")) for r in rows if r), default=0)
    rows = [r[lead:] for r in rows]
    width = max((len(r) for r in rows), default=0)
    return [r.ljust(width) for r in rows]


def write_data(cal: dict, repos: dict, stats: dict) -> None:
    payload = {
        "user": USER,
        "stats": stats,
        "calendar": cal,
        "repos": repos,
    }
    out = json.dumps(payload, indent=2, ensure_ascii=False)
    # one calendar day per line
    out = re.sub(r'\[\s+("\d{4}-\d{2}-\d{2}"),\s+(\d+),\s+(\d+)\s+\]', r"[\1, \2, \3]", out)
    DATA_FILE.write_text(out + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    now = dt.datetime.now(dt.timezone.utc)
    today = now.date()
    saved = load_saved()

    try:
        cal = fetch_calendar()
        cal["fetched"] = today.isoformat()
        print(f"calendar: {len(cal['days'])} days, {cal['total']} contributions")
    except Exception as exc:  # noqa: BLE001 - any failure means "use the cache"
        cal = saved.get("calendar") or {}
        if not cal.get("days"):
            cal = empty_calendar(today)
            cal["fetched"] = None
        print(f"warning: calendar fetch failed ({exc}); using saved data "
              f"from {cal.get('fetched')}", file=sys.stderr)

    try:
        repos = {"fetched": today.isoformat(), "items": fetch_repos()}
        print(f"repos: {len(repos['items'])} kept")
    except Exception as exc:  # noqa: BLE001
        repos = saved.get("repos") or {"fetched": None, "items": []}
        print(f"warning: repos fetch failed ({exc}); using saved data "
              f"from {repos.get('fetched')}", file=sys.stderr)

    current, longest = streaks(cal["days"])
    items = repos["items"]
    last_push = None
    if items:
        newest = max(items, key=lambda r: r["pushed_at"])
        last_push = {"repo": newest["name"], "date": newest["pushed_at"][:10],
                     "when": when_label(newest["pushed_at"], today)}
    stats = {"total": cal["total"], "current": current, "longest": longest, "last_push": last_push}
    data = {"today": today.isoformat(), "calendar": cal, "repos": items, "stats": stats}

    icons = json.loads(ICONS_FILE.read_text(encoding="utf-8"))
    fonts = {w: base64.b64encode(p.read_bytes()).decode("ascii") for w, p in FONT_FILES.items()}

    ASSETS.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        card = Card(theme, data, icons, read_portrait(theme), fonts)
        svg = card.render()
        path = ASSETS / f"profile-{theme}.svg"
        path.write_text(svg, encoding="utf-8", newline="\n")
        print(f"wrote {path.relative_to(ROOT)} ({len(svg.encode('utf-8')) / 1024:.0f} KB, "
              f"snake loop {card.snake_seconds:.1f}s)")

    stored_stats = dict(stats)
    if last_push:
        stored_stats["last_push"] = {"repo": last_push["repo"], "date": last_push["date"]}
    write_data(cal, repos, stored_stats)
    print(f"wrote {DATA_FILE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
