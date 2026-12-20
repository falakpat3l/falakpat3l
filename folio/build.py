"""Build the GitHub profile: images and README.md.

What it does:
  1. Reads folio/profile.json (all the words, links and code excerpts).
  2. Draws the header, link buttons, section labels and project rows as PNGs,
     once for light mode and once for dark mode, into assets/folio/.
     Most have a wide version (computers) and a narrow one (phones).
  3. Writes README.md, which picks the right image for the screen and theme.
  4. Removes old images in assets/folio that the build no longer makes.

Run it from the repo folder after editing profile.json, a font or the photo:
    pip install pillow
    python3 folio/build.py

The look follows falakpatel.com: "dark" (near-black with mint #6fd6c4) in dark
mode and "light" (cool clinic white with teal #0a6b62) in light mode, Cormorant
Garamond for words and IBM Plex Mono for the small labels, and section numbers
in large italic in the warm accent colour.
Like the site, it stays plain: no code editor, no logo on the page (the ફ logo
is only the site's tab icon).

Fonts live in folio/fonts with their SIL Open Font Licence files.
"""

import json
import re
from functools import lru_cache
from html import escape as _escape
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FOLIO = ROOT / "folio"
FONTS = FOLIO / "fonts"
OUT = ROOT / "assets" / "folio"
GITHUB = "https://github.com/falakpat3l/"

# Everything is drawn at 4x and saved at 2x: lines and curves come out smooth,
# and text stays sharp on high-resolution screens.
S = 4
SAVE = 2

PAGE = 744    # width of the wide images (computers)
NARROW = 340  # width of the narrow images (phones)
WIDE_FROM = 1012  # GitHub's breakpoint: from this screen width up, the wide images show

# The two themes of falakpatel.com: "light" and "dark".
THEMES = {
    "light": {"name": "light", "bg": "#f3f7f6", "surface": "#e8efed", "code": "#fbfdfc",
              "line": "#d3dfdc", "line2": "#b9cbc7", "fg": "#0c1a1b", "muted": "#4b5f60",
              "dim": "#7d9190", "accent": "#0a6b62", "on_accent": "#ffffff", "warm": "#c8402a",
              "k": "#0a6b62", "s": "#c8402a", "c": "#7d9190", "n": "#c8402a", "t": "#0a6b62", "f": "#0c1a1b"},
    "dark": {"name": "dark", "bg": "#070b0b", "surface": "#0e1515", "code": "#0b1111",
             "line": "#1a2525", "line2": "#263434", "fg": "#e4eeec", "muted": "#95a8a6",
             "dim": "#728786", "accent": "#6fd6c4", "on_accent": "#04201c", "warm": "#ff8a6a",
             "k": "#6fd6c4", "s": "#ff8a6a", "c": "#728786", "n": "#ff8a6a", "t": "#6fd6c4", "f": "#e4eeec"},
}

def mix(a, b, amount):
    """Blend colour a towards colour b (amount 0 to 1). Colours are '#rrggbb'."""
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(ca, cb))


# ---------------------------------------------------------------- fonts and text

@lru_cache(maxsize=None)
def font(style, size, weight=400):
    """style: "serif", "italic" or "mono". size is in screen pixels.
    Cormorant Garamond runs small, so serif text is drawn 18% larger and one
    step heavier than asked; IBM Plex Mono comes as two files (400 and 500)."""
    if style == "mono":
        f = ImageFont.truetype(str(FONTS / ("IBMPlexMono-Medium.ttf" if weight >= 500 else "IBMPlexMono-Regular.ttf")), round(size * S))
        return f
    name = {"serif": "CormorantGaramond.ttf", "italic": "CormorantGaramond-Italic.ttf"}[style]
    f = ImageFont.truetype(str(FONTS / name), round(size * 1.18 * S))
    f.set_variation_by_axes([min(700, weight + 100)])  # variable font, one axis: weight
    return f


def escape(text):
    """Make text safe inside HTML or XML (keeps apostrophes readable)."""
    return _escape(text, quote=False).replace('"', "&quot;")


def wrap(draw, text, fnt, width):
    """Split text into lines that fit the given width (in drawing pixels)."""
    lines, line = [], ""
    for word in text.split():
        test = f"{line} {word}".strip()
        if draw.textlength(test, font=fnt) <= width:
            line = test
        else:
            if line:
                lines.append(line)
            line = word
    return lines + [line] if line else lines


def canvas(w, h):
    """A transparent image of w x h screen pixels."""
    img = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def save(img, name, written):
    """Save at 2x and return the size in screen pixels."""
    OUT.mkdir(parents=True, exist_ok=True)
    w, h = img.width // S, img.height // S
    small = img.resize((w * SAVE, h * SAVE), Image.LANCZOS)
    if not name.startswith("header"):
        # Flat colours and text: 256 colours look the same and the file is about a third the size.
        # (The header keeps full colour for the photo.)
        small = small.quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    small.save(OUT / name, optimize=True)
    written.add(name)
    return w, h


# ---------------------------------------------------------------- small line icons

def icon(d, kind, x, y, size, colour):
    """Line icons on a 24-unit grid, like the ones on falakpatel.com. (x, y) is the top left."""
    k = size / 24
    w = max(1, round(1.6 * k))

    def P(px, py):
        return (x + px * k, y + py * k)

    def line(*pts):
        d.line([P(*p) for p in pts], fill=colour, width=w, joint="curve")

    def arc(cx, cy, rx, ry, a0, a1, steps=24):
        import math
        return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
                 cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / steps))) for i in range(steps + 1)]

    if kind == "web":
        d.ellipse((*P(2.5, 2.5), *P(21.5, 21.5)), outline=colour, width=w)
        line(*arc(12, 12, 4.2, 9.5, -90, 90))
        line(*arc(12, 12, 4.2, 9.5, 90, 270))
        line((2.5, 12), (21.5, 12))
    elif kind == "linkedin":
        d.rounded_rectangle((*P(2.5, 2.5), *P(21.5, 21.5)), radius=3 * k, outline=colour, width=w)
        line((7.5, 10.5), (7.5, 16.5))
        d.ellipse((*P(6.6, 6.5), *P(8.4, 8.3)), fill=colour)
        line((11.5, 16.5), (11.5, 10.5))
        line(*arc(14, 13.2, 2.5, 2.7, 180, 360, 12), (16.5, 16.5))
    elif kind == "scholar":
        line((12, 4.2), (2.2, 9), (12, 13.8), (21.8, 9), (12, 4.2))
        line((6.4, 11.4), *arc(12, 16, 5.6, 3, 180, 0), (17.6, 11.4))
    elif kind == "x":
        line((5, 4.5), (19, 19.5))
        line((19, 4.5), (5, 19.5))
    elif kind == "linktree":
        line((12, 21.5), (12, 2.5))
        line((6, 8.5), (12, 13), (18, 8.5))
        line((5, 13.5), (19, 13.5))
    elif kind == "heart":
        import math
        pts = []
        for i in range(64):
            t = 2 * math.pi * i / 64
            pts.append(P(12 + 0.62 * 16 * math.sin(t) ** 3 / 1.6,
                         11 - 0.62 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 1.6))
        d.polygon(pts, fill=colour)


# ---------------------------------------------------------------- header

def round_photo(diameter):
    """The photo cut into a circle, diameter in drawing pixels."""
    src = Image.open(FOLIO / PROFILE["photo"]).convert("RGB")
    side = min(src.size)
    src = src.crop(((src.width - side) // 2, (src.height - side) // 2,
                    (src.width + side) // 2, (src.height + side) // 2))
    photo = src.resize((diameter, diameter), Image.LANCZOS).convert("RGBA")
    mask = Image.new("L", (diameter * 4, diameter * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, diameter * 4 - 1, diameter * 4 - 1), fill=255)
    photo.putalpha(mask.resize((diameter, diameter), Image.LANCZOS))
    return photo


def top_bar(img, d, w, t, h):
    """The site's top bar, kept plain: just the address."""
    d.text((20 * S, h * S // 2), PROFILE["site"], font=font("mono", 12.5, 500), fill=t["fg"], anchor="lm")
    d.line((0, h * S, w * S, h * S), fill=t["line"], width=S)


def draw_header(theme, narrow):
    t = THEMES[theme]
    p = PROFILE
    w = NARROW if narrow else PAGE
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    bar = 48 if not narrow else 46

    if not narrow:
        photo_d, px, tx = 128, 40, 40 + 128 + 42
        tw = (w - tx - 36) * S
        name_f, role_f, bio_f = font("serif", 37), font("serif", 17.5), font("serif", 14.5)
        ital_f = font("italic", 37)
        lab_f, val_f = font("mono", 11), font("serif", 13.5)
        bio_lines = wrap(probe, p["bio"], bio_f, tw)
        y_name = bar + 56
        y_role = y_name + 36
        y_bio = y_role + 30
        y_creds = y_bio + len(bio_lines) * 23 + 14
        h = y_creds + len(p["creds"]) * 22 + 30
    else:
        photo_d = 92
        tw = (w - 48) * S
        name_f, ital_f = font("serif", 27), font("italic", 27)
        role_f, bio_f = font("serif", 15.5), font("serif", 13.5)
        lab_f, val_f = font("mono", 10.5), font("serif", 13)
        bio_lines = wrap(probe, p["bio"], bio_f, tw)
        y_photo = bar + 30
        y_name = y_photo + photo_d + 46
        y_role = y_name + 30
        y_bio = y_role + 28
        y_creds = y_bio + len(bio_lines) * 21 + 16
        lab_w = max(probe.textlength(k, font=lab_f) for k, _ in p["creds"]) + 14 * S
        cred_rows = [wrap(probe, v, val_f, (w - 48) * S - lab_w) for _, v in p["creds"]]
        h = y_creds + sum(len(r) for r in cred_rows) * 20 + 4 * len(cred_rows) + 24

    img, d = canvas(w, h)
    d.rounded_rectangle((0, 0, w * S - 1, h * S - 1), radius=12 * S, fill=t["bg"], outline=t["line2"], width=S)
    top_bar(img, d, w, t, bar)

    # The round photo, with a thin accent ring like on the website.
    photo = round_photo(photo_d * S)
    if not narrow:
        y_photo = bar + (h - bar - photo_d) // 2
        cx = px + photo_d // 2
    else:
        cx = w // 2
    cy = y_photo + photo_d // 2
    ring = (photo_d / 2 + 5) * S
    d.ellipse((cx * S - ring, cy * S - ring, cx * S + ring, cy * S + ring), outline=t["accent"], width=round(1.25 * S))
    img.alpha_composite(photo, (cx * S - photo_d * S // 2, cy * S - photo_d * S // 2))

    # Name, upright, as on the site.
    parts = [(p["name"], name_f, t["fg"])]
    total = sum(d.textlength(s, font=f) for s, f, _ in parts)
    if total > (w - (tx if not narrow else 24) - 24) * S:
        raise SystemExit("The name is too wide for the header. Make it shorter in profile.json.")
    x = tx * S if not narrow else w * S / 2 - total / 2
    for s, f, c in parts:
        d.text((x, y_name * S), s, font=f, fill=c, anchor="ls")
        x += d.textlength(s, font=f)

    if not narrow:
        d.text((tx * S, y_role * S), p["role"], font=role_f, fill=t["fg"], anchor="ls")
        for i, line in enumerate(bio_lines):
            d.text((tx * S, (y_bio + i * 23) * S), line, font=bio_f, fill=t["muted"], anchor="ls")
        for i, (k, v) in enumerate(p["creds"]):
            y = (y_creds + i * 22) * S
            d.text((tx * S, y), k, font=lab_f, fill=t["dim"], anchor="ls")
            d.text((tx * S + 78 * S, y), v, font=val_f, fill=t["muted"], anchor="ls")
    else:
        d.text((w * S / 2, y_role * S), p["role"], font=role_f, fill=t["fg"], anchor="ms")
        for i, line in enumerate(bio_lines):
            d.text((w * S / 2, (y_bio + i * 21) * S), line, font=bio_f, fill=t["muted"], anchor="ms")
        # The facts as a small table, centred as a block.
        block = lab_w + max(d.textlength(l, font=val_f) for r in cred_rows for l in r)
        x0 = w * S / 2 - block / 2
        y = y_creds
        d.line((24 * S, (y - 22) * S, w * S - 24 * S, (y - 22) * S), fill=t["line"], width=S)
        for (k, _), rows in zip(p["creds"], cred_rows):
            d.text((x0, y * S), k, font=lab_f, fill=t["dim"], anchor="ls")
            for line in rows:
                d.text((x0 + lab_w, y * S), line, font=val_f, fill=t["muted"], anchor="ls")
                y += 20
            y += 4
    return img


# ---------------------------------------------------------------- buttons, labels, rows

def draw_pill(label, kind, theme, colour=None):
    """A rounded outlined button with a line icon and a monospace label, like the site's links."""
    t = THEMES[theme]
    f = font("mono", 12.5)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    h, ic = 34, 15
    w = int(12 + ic + 8 + probe.textlength(label, font=f) / S + 15) + 2
    img, d = canvas(w, h)
    d.rounded_rectangle((S, S, (w - 1) * S, (h - 1) * S), radius=(h // 2 - 1) * S, outline=t["line2"], width=S)
    icon(d, kind, 12 * S, (h - ic) * S / 2, ic * S, colour or t["fg"])
    d.text(((12 + ic + 8) * S, h * S / 2), label, font=f, fill=t["fg"], anchor="lm")
    return img


def draw_label(number, text, count, theme, w):
    """Section heading like the site's: a large italic number in the warm colour, then the name."""
    t = THEMES[theme]
    h = 46
    img, d = canvas(w, h)
    nf, tf, cf = font("italic", 22, 500), font("serif", 22, 500), font("mono", 11)
    y = 30 * S
    x = 6 * S
    d.text((x, y), number, font=nf, fill=t["warm"], anchor="ls")
    x += d.textlength(number, font=nf) + 10 * S
    d.text((x, y), text, font=tf, fill=t["fg"], anchor="ls")
    x += d.textlength(text, font=tf) + 16 * S
    cw = d.textlength(count, font=cf)
    end = w * S - 6 * S - cw - 14 * S
    if end > x:
        d.line((x, y - 5 * S, end, y - 5 * S), fill=t["line2"], width=S)
    d.text((w * S - 6 * S, y), count, font=cf, fill=t["dim"], anchor="rs")
    return img


def state_colour(t, state):
    return {"active": t["accent"], "proto": t["warm"], "done": t["dim"]}[state]


def draw_row(p, theme, w, narrow):
    """One project as a row of the site's project list: name, line, version tag and status."""
    t = THEMES[theme]
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    name_f = font("mono", 13.5 if narrow else 14, 500)
    text_f = font("serif", 13.5 if narrow else 14.5)
    tag_f, st_f = font("mono", 11), font("mono", 10.5 if narrow else 11)
    pad = 16 if narrow else 20
    nx = pad + 14
    tag_w = probe.textlength(p["tag"], font=tag_f) + 16 * S
    if narrow:
        lines = wrap(probe, p["text"], text_f, (w - nx - pad) * S)
        h = 18 + 18 + len(lines) * 20 + 22 + 14
    else:
        lines = wrap(probe, p["text"], text_f, (w - nx - pad) * S)
        h = 18 + 22 + len(lines) * 21 + 16
    if probe.textlength(p["title"], font=name_f) + tag_w + 20 * S > (w - nx - pad) * S:
        raise SystemExit(f"Project '{p['id']}': the name is too long. Shorten it in profile.json.")
    img, d = canvas(w, h)
    m = 3  # a little air above and below, so stacked rows sit evenly apart
    d.rounded_rectangle((S, m * S, (w - 1) * S, (h - m) * S), radius=10 * S, fill=t["code"], outline=t["line2"], width=S)
    col = state_colour(t, p["state"])
    y_name = (m + 25) * S
    # A small dot shows the state: blue for active, amber for a prototype, grey for finished work.
    r = 3.5 * S
    cx, cy = (pad + 3) * S, y_name - 5 * S
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col)
    d.text((nx * S, y_name), p["title"], font=name_f, fill=t["fg"], anchor="ls")
    # Version tag: an outlined chip on the right.
    tx1 = (w - pad) * S
    tag_col = t["accent"] if p["state"] == "active" else t["warm"] if p["state"] == "proto" else t["muted"]
    d.rounded_rectangle((tx1 - tag_w, y_name - 15 * S, tx1, y_name + 5 * S), radius=5 * S,
                        outline=mix(tag_col, t["code"], 0.55), width=S, fill=mix(tag_col, t["code"], 0.92))
    d.text((tx1 - tag_w / 2, y_name - 5 * S), p["tag"], font=tag_f, fill=tag_col, anchor="mm")
    if narrow:
        y = y_name + 22 * S
        for line in lines:
            d.text((nx * S, y), line, font=text_f, fill=t["muted"], anchor="ls")
            y += 20 * S
        d.text((nx * S, y + 1 * S), p["status"], font=st_f, fill=mix(t["dim"], t["muted"], 0.5), anchor="ls")
    else:
        y = y_name + 23 * S
        for line in lines:
            d.text((nx * S, y), line, font=text_f, fill=t["muted"], anchor="ls")
            y += 21 * S
        # The status sits on the name's line, just left of the tag.
        name_end = nx * S + d.textlength(p["title"], font=name_f)
        st_x = tx1 - tag_w - 12 * S
        if st_x - d.textlength(p["status"], font=st_f) < name_end + 24 * S:
            raise SystemExit(f"Project '{p['id']}': the status is too long. Shorten it in profile.json.")
        d.text((st_x, y_name), p["status"], font=st_f, fill=mix(t["dim"], t["muted"], 0.5), anchor="rs")
    return img


# ---------------------------------------------------------------- README

# ---------------------------------------------------------------- pulse line

def monitor_line(W=1000, beat_w=76.5, step_up=26, step_down=28):
    """The same shape the website draws: narrow heartbeats spread across the left half,
    walking steps across the right half, from the left edge to the right edge.
    Returns the path, where the colour changes (x), and those points as fractions of
    the path's length, so the pen's head can change colour at the right moment."""
    beat = [("q", 7.5, -12, 15, 0), ("h", 8), ("l", 3, 9), ("l", 4.5, -66), ("l", 4.5, 80),
            ("l", 3.5, -23), ("h", 12), ("q", 13, -20, 26, 0)]
    split = W * 0.52
    n = max(1, int((split - 10) // (beat_w * 1.25)))
    gap = (split - 10 - n * beat_w) / n
    cmds = [("M", 0, 78)]
    pos = 5 + gap / 2
    for _ in range(n):
        cmds.append(("H", pos))
        cmds += beat
        pos += beat_w + gap
    start = split + 6
    m = max(1, int((W - 30 - start) // (step_up + step_down)))
    cmds.append(("H", start))
    for _ in range(m):
        cmds += [("v", -46), ("h", step_up), ("v", 46), ("h", step_down)]
    cmds.append(("H", W))

    # Walk the path once to measure it
    x = y = 0.0
    pts = []
    for c in cmds:
        k = c[0]
        if k == "M": x, y = c[1], c[2]; pts.append((x, y)); continue
        if k == "H": seg = [(c[1], y)]
        elif k == "h": seg = [(x + c[1], y)]
        elif k == "v": seg = [(x, y + c[1])]
        elif k == "l": seg = [(x + c[1], y + c[2])]
        else:
            cx, cy, ex, ey = x + c[1], y + c[2], x + c[3], y + c[4]
            seg = [((1-t)**2*x + 2*(1-t)*t*cx + t*t*ex, (1-t)**2*y + 2*(1-t)*t*cy + t*t*ey)
                   for t in [i / 12 for i in range(1, 13)]]
        pts += seg
        x, y = seg[-1]
    run, total = [0.0], 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        total += ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        run.append(total)
    def frac(xc):
        for (px, _), r in zip(pts, run):
            if px >= xc: return r / total
        return 1.0
    ca, cb = split - 12, split + 10
    fmt = lambda v: f"{v:.1f}".rstrip("0").rstrip(".")
    d = " ".join(c[0] + " ".join(fmt(v) for v in c[1:]) if c[0] in "MHhvlq" else "" for c in cmds)
    d = d.replace("M0 78", "M0 78")
    return d, ca / W, cb / W, frac(ca), frac(cb)


PULSE, INK_A, INK_B, HEAD_A, HEAD_B = monitor_line()


def pulse_svg(theme):
    """The website's pulse line as an animated SVG: two heartbeats (medicine, green)
    that turn into walking steps (machine, orange). It runs like a hospital monitor
    that never stops: a bright pen writes the line from left to right, a small gap
    just ahead of it clears the last pass, and at the end it starts again at the
    left, so the line never goes blank. It fills the README from edge to edge."""
    t = THEMES[theme]
    a, w = t["accent"], t["warm"]
    t_ = "6s"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 120" width="1000" height="120" role="img" aria-label="A pulse line: two heartbeats that turn into walking steps">
<style>
.base{{stroke:{t['line2']};stroke-width:1;stroke-dasharray:2 6}}
.line{{fill:none;stroke:url(#ink);stroke-width:2.6;stroke-linejoin:round;stroke-linecap:round;stroke-dasharray:1 2;animation:pen {t_} linear infinite}}
.old{{animation-name:tail}}
.head{{fill:{a};offset-path:path("{PULSE}");offset-rotate:0deg;animation:head {t_} linear infinite}}
@keyframes pen{{from{{stroke-dashoffset:1}}to{{stroke-dashoffset:0}}}}
@keyframes tail{{from{{stroke-dashoffset:-.03}}to{{stroke-dashoffset:-1.03}}}}
@keyframes head{{0%{{offset-distance:0%;fill:{a}}}{HEAD_A*100:.1f}%{{fill:{a}}}{HEAD_B*100:.1f}%{{fill:{w}}}100%{{offset-distance:100%;fill:{w}}}}}
@media (prefers-reduced-motion:reduce){{.line{{animation:none}}.head{{display:none}}}}
</style>
<defs><linearGradient id="ink" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="1000" y2="0"><stop offset="0" stop-color="{a}"/><stop offset="{INK_A:.4f}" stop-color="{a}"/><stop offset="{INK_B:.4f}" stop-color="{w}"/><stop offset="1" stop-color="{w}"/></linearGradient></defs>
<line class="base" x1="0" y1="78" x2="1000" y2="78"/>
<path class="line" pathLength="1" d="{PULSE}"/>
<path class="line old" pathLength="1" d="{PULSE}"/>
<circle class="head" r="4.5"/>
</svg>
"""


def picture(stub, alt, size, narrow_size=None, url=None, ext="png", extra=""):
    """HTML that shows the light or dark image to match the viewer's theme, and the wide or
    narrow one to match the screen. Width only: on a small screen the picture then shrinks
    without being squashed."""
    a = f"assets/folio/{stub}"
    if narrow_size:
        tag = (f'<picture>'
               f'<source media="(min-width: {WIDE_FROM}px) and (prefers-color-scheme: dark)" srcset="{a}-wide-dark.{ext}" width="{size[0]}" />'
               f'<source media="(min-width: {WIDE_FROM}px)" srcset="{a}-wide-light.{ext}" width="{size[0]}" />'
               f'<source media="(prefers-color-scheme: dark)" srcset="{a}-narrow-dark.{ext}" />'
               f'<img src="{a}-narrow-light.{ext}" alt="{escape(alt)}" width="{narrow_size[0]}"{extra} /></picture>')
    else:
        tag = (f'<picture><source media="(prefers-color-scheme: dark)" srcset="{a}-dark.{ext}" />'
               f'<img src="{a}-light.{ext}" alt="{escape(alt)}" width="{size[0]}"{extra} /></picture>')
    return f'<a href="{escape(url)}">{tag}</a>' if url else tag


def check_files(p):
    """Stop early if something profile.json needs is not there."""
    missing = [f"assets/icons/{icon}-{theme}.svg" for icon, _, _ in p["about"] for theme in THEMES
               if not (ROOT / "assets" / "icons" / f"{icon}-{theme}.svg").exists()]
    needed = [FOLIO / p["photo"]] + [FONTS / n for n in (
        "CormorantGaramond.ttf", "CormorantGaramond-Italic.ttf", "IBMPlexMono-Regular.ttf", "IBMPlexMono-Medium.ttf")]
    missing += [str(f.relative_to(ROOT)) for f in needed if not f.exists()]
    if missing:
        raise SystemExit("Missing files:\n  " + "\n  ".join(sorted(set(missing))))


def main():
    p = PROFILE
    check_files(p)
    written = set()
    html = ["<!-- Made by folio/build.py from folio/profile.json. Edit those, then run: python3 folio/build.py -->", ""]

    # The website's pulse line, animated: heartbeats (medicine) into walking steps (machine).
    # The file name carries a version: GitHub keeps showing an old picture at the same
    # address for a long time, so a new name makes every viewer get the new line at once.
    for theme in THEMES:
        name = f"pulse-v4-{theme}.svg"
        (OUT / name).write_text(pulse_svg(theme), encoding="utf-8")
        written.add(name)
    html.append('<p align="center">' + picture("pulse-v4", "A pulse line: heartbeats that turn into walking steps", ("100%", None), ext="svg") + "</p>")
    html.append("")

    # Header: off by default, since the website already shows the photo, name and
    # facts. Set "header": true in profile.json to bring it back.
    if p.get("header"):
        for theme in THEMES:
            wide = save(draw_header(theme, False), f"header-wide-{theme}.png", written)
            narrow = save(draw_header(theme, True), f"header-narrow-{theme}.png", written)
        facts = ". ".join(f"{k}: {v}" for k, v in p["creds"])
        html.append('<p align="center">' + picture("header", f'{p["name"]}. {p["role"]}. {p["bio"]} {facts}.', wide, narrow) + "</p>")
        html.append("")

    # Links as small outlined buttons.
    pills = []
    for s in p["social"]:
        for theme in THEMES:
            size = save(draw_pill(s["label"], s["icon"], theme), f'link-{s["icon"]}-{theme}.png', written)
        pills.append(picture(f'link-{s["icon"]}', s["title"], size, url=s["url"]))
    html.append('<p align="center">\n  ' + "\n  ".join(pills) + "\n</p>")
    html.append("")

    # Projects, as rows of the site's project list.
    for no, section in enumerate(p["sections"], 1):
        stub = "label-" + section["label"].lower().replace(" ", "-")
        count = section.get("count") or f'{len(section["projects"])} projects'
        for theme in THEMES:
            wide = save(draw_label(f"{no:02d}", section["label"], count, theme, PAGE), f"{stub}-wide-{theme}.png", written)
            narrow = save(draw_label(f"{no:02d}", section["label"], count, theme, NARROW), f"{stub}-narrow-{theme}.png", written)
        rows = [picture(stub, section["label"], wide, narrow)]
        for proj in section["projects"]:
            for theme in THEMES:
                wide = save(draw_row(proj, theme, PAGE, False), f'row-{proj["id"]}-wide-{theme}.png', written)
                narrow = save(draw_row(proj, theme, NARROW, True), f'row-{proj["id"]}-narrow-{theme}.png', written)
            url = proj.get("url") or GITHUB + proj["repo"]
            alt = f'{proj["title"]} ({proj["tag"]}, {proj["status"]}): {proj["text"]}'
            rows.append(picture(f'row-{proj["id"]}', alt, wide, narrow, url=url))
        html.append('<p align="center">' + "<br />\n".join(rows) + "</p>")
        html.append("")

    # The Sponsor button (works once GitHub Sponsors is on).
    if p.get("sponsor"):
        for theme in THEMES:
            size = save(draw_pill("sponsor", "heart", theme, colour="#bf3989"), f"sponsor-{theme}.png", written)
        html.append('<p align="center">' + picture("sponsor", "Sponsor me on GitHub", size, url=p["sponsor"]) + "</p>")
        html.append("")

    # The longer story stays as plain text, folded away.
    html.append("<details>\n<summary>More about me</summary>\n")
    for icon_name, head, text in p["about"]:
        html.append(
            f'- <picture><source media="(prefers-color-scheme: dark)" srcset="assets/icons/{icon_name}-dark.svg">'
            f'<img src="assets/icons/{icon_name}-light.svg" width="16" alt=""></picture> **{head}:** {text}'
        )
    html.append(f"\n**Tools:** {p['tools']}\n\n</details>")

    (ROOT / "README.md").write_text("\n".join(html) + "\n", encoding="utf-8")

    # Remove images an older build made that nothing uses now.
    for old in OUT.iterdir():
        if old.is_file() and old.name not in written and old.suffix in (".png", ".svg"):
            old.unlink()
    print(f"Wrote README.md and {len(written)} images in assets/folio/")


PROFILE = json.loads((FOLIO / "profile.json").read_text(encoding="utf-8"))

if __name__ == "__main__":
    main()
