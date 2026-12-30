"""Montage de la vidéo de présentation GridGuard.

Assemble les captures réelles (capture.py), des images fixes et des animations en une timeline,
rend chaque image en 1920 x 1080 à 30 i/s (Pillow), encode en H.264 (ffmpeg, en parallèle)
et ajoute la bande son synthétisée (audio.py).

Usage :
  python render.py <captures> plan                       affiche la timeline
  python render.py <captures> frames <dossier> 3,12.5    images PNG de contrôle aux instants donnés
  python render.py <captures> video <sortie.mp4> [workers]
"""
import bisect
import json
import math
import subprocess
import sys
import wave
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import audio  # noqa: E402

sys.modules.setdefault("render", sys.modules[__name__])  # shots.py importe ce module : une seule copie

W, H, FPS = 1920, 1080, 25
VW, VH = 1536, 864  # fenêtre du navigateur en pixels CSS (captures en 2880 x 1620)
IMG = Path(__file__).parent.parent / "img"
REC: Path | None = None

INK, PANEL = (23, 33, 43), (14, 21, 28)
GREEN, YELLOW, ORANGE, RED = (62, 155, 95), (242, 194, 48), (232, 116, 42), (179, 38, 30)
WHITE, MUTED, SOFT = (255, 255, 255), (150, 165, 178), (200, 210, 218)
VIG = [GREEN, YELLOW, ORANGE, RED]
NB = "\u00a0"


# ---------------------------------------------------------------- outils
def cl(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def eio(x):
    x = cl(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def eo(x):
    return 1 - (1 - cl(x)) ** 3


def back(x):
    x, c = cl(x), 1.6
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def fade(t, t0, t1, fi=0.4, fo=0.35):
    """Opacité d'un élément visible de t0 à t1 (fondus d'entrée et de sortie)."""
    if t < t0 or t > t1:
        return 0.0
    return eio((t - t0) / fi) * (1 - eio((t - (t1 - fo)) / fo) if fo else 1)


FONTS = {"black": "seguibl.ttf", "bold": "segoeuib.ttf", "semi": "seguisb.ttf", "reg": "segoeui.ttf",
         "light": "segoeuil.ttf", "slight": "segoeuisl.ttf"}


@lru_cache(None)
def font(kind, size):
    return ImageFont.truetype(f"C:/Windows/Fonts/{FONTS[kind]}", size)


@lru_cache(1024)
def text(s, kind, size, color=WHITE, track=0):
    f = font(kind, size)
    asc, desc = f.getmetrics()
    w = int(math.ceil(f.getlength(s) + track * max(0, len(s) - 1))) + 6
    im = Image.new("RGBA", (max(w, 1), asc + desc + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if track:
        x = 0.0
        for ch in s:
            d.text((x, 0), ch, font=f, fill=color + (255,))
            x += f.getlength(ch) + track
    else:
        d.text((0, 0), s, font=f, fill=color + (255,))
    return im


def wrap(s, kind, size, maxw):
    f, lines, cur = font(kind, size), [], ""
    for word in s.split(" "):
        t = (cur + " " + word).strip()
        if f.getlength(t) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    return lines + ([cur] if cur else [])


LUTS = {}


def put(dst, im, x, y, a=1.0, anchor="lt"):
    """Colle une image RGBA avec une opacité a ; anchor : l/m/r puis t/m/b."""
    if a <= 0.004:
        return
    w, h = im.size
    x -= {"l": 0, "m": w / 2, "r": w}[anchor[0]]
    y -= {"t": 0, "m": h / 2, "b": h}[anchor[1]]
    mask = im.getchannel("A")
    if a < 0.996:
        q = int(a * 64)
        if q not in LUTS:
            LUTS[q] = [v * q // 64 for v in range(256)]
        mask = mask.point(LUTS[q])
    dst.paste(im, (int(round(x)), int(round(y))), mask)


def rounded(im, r):
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), r, fill=255)
    out = im.convert("RGBA")
    out.putalpha(m)
    return out


def with_shadow(im, blur=18, off=(0, 10), alpha=110):
    pad = blur * 3
    out = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, alpha))
    sh.putalpha(im.getchannel("A").point(lambda v: v * alpha // 255))
    out.paste(sh, (pad + off[0], pad + off[1]), sh)
    out = out.filter(ImageFilter.GaussianBlur(blur))
    out.alpha_composite(im, (pad, pad))
    return out, pad


@lru_cache(None)
def bg_dark():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((x - W * 0.5) / W) ** 2 + ((y - H * 0.42) / H) ** 2)
    k = (np.clip(d / 0.78, 0, 1) ** 1.3)[..., None]
    arr = np.array([26, 38, 49]) * (1 - k) + np.array([8, 13, 18]) * k
    arr += np.random.default_rng(1).normal(0, 1.1, arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


@lru_cache(None)
def bg_light(w=2880, h=1620):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    k = ((x / w) * 0.4 + (y / h) * 0.6)[..., None]
    arr = np.array([241, 245, 243]) * (1 - k) + np.array([222, 230, 226]) * k
    arr += np.random.default_rng(2).normal(0, 0.9, arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


@lru_cache(None)
def black():
    return Image.new("RGB", (W, H), (6, 10, 14))


# ---------------------------------------------------------------- identité visuelle
OUTER = [((15, 3), (22, 3), (27, 7.5), (27, 14.5)), ((27, 14.5), (27, 21.5), (21, 27), (14, 27)),
         ((14, 27), (7, 27), (3, 22), (3, 15)), ((3, 15), (3, 8), (8, 3), (15, 3))]
INNER = [((15.5, 8), (19.5, 8), (22.5, 10.6), (22.5, 14.8)), ((22.5, 14.8), (22.5, 19), (19, 22), (14.6, 22)),
         ((14.6, 22), (10.2, 22), (8, 19), (8, 15)), ((8, 15), (8, 11), (11.3, 8), (15.5, 8))]


def bez(segs, n=40):
    pts = []
    for p0, p1, p2, p3 in segs:
        for i in range(n):
            t = i / n
            m = 1 - t
            pts.append(tuple(m ** 3 * a + 3 * m * m * t * b + 3 * m * t * t * c + t ** 3 * d
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    return pts + [segs[-1][3]]


OUTER_P, INNER_P = bez(OUTER), bez(INNER)


@lru_cache(256)
def glyph(size, po=1.0, pi=1.0, pd=1.0):
    """Le logo (deux isolignes et un point) tracé progressivement : po, pi, pd dans [0, 1]."""
    S = size * 3
    k = S / 30
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    wd = max(1, int(1.6 * k))
    for pts, p, col in ((OUTER_P, po, YELLOW), (INNER_P, pi, ORANGE)):
        if p > 0.01:
            n = max(2, int(len(pts) * min(1, p)))
            seg = [(x * k, y * k) for x, y in pts[:n]]
            d.line(seg, fill=col + (255,), width=wd, joint="curve")
            for x, y in (seg[0], seg[-1]):
                d.ellipse((x - wd / 2, y - wd / 2, x + wd / 2, y + wd / 2), fill=col + (255,))
    if pd > 0.01:
        r = 3.2 * k * pd
        d.ellipse((15 * k - r, 15 * k - r, 15 * k + r, 15 * k + r), fill=RED + (255,))
    return im.resize((size, size), Image.LANCZOS)


@lru_cache(None)
def iso_texture():
    """Isolignes concentriques autour du logo, façon carte de pertes."""
    S = 2400
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, k in enumerate(np.geomspace(9, 130, 24)):
        a = math.radians(i * 9)
        col = (YELLOW, ORANGE, RED)[i % 3]
        pts = [(S / 2 + ((x - 15) * math.cos(a) - (y - 15) * math.sin(a)) * k,
                S / 2 + ((x - 15) * math.sin(a) + (y - 15) * math.cos(a)) * k) for x, y in OUTER_P]
        d.line(pts, fill=col + (int(95 * (1 - i / 26)),), width=3, joint="curve")
    return im.filter(ImageFilter.GaussianBlur(0.7))


@lru_cache(8)
def iso_rgb(cx, cy):
    n = int(2400 * 0.86)
    layer = iso_texture().resize((n, n), Image.BILINEAR)
    img = bg_dark().copy()
    img.paste(layer, (int(cx - n / 2), int(cy - n / 2)), layer)  # paste rogne ce qui dépasse
    return img


@lru_cache(96)
def _bgi(q, cx, cy):
    return Image.blend(bg_dark(), iso_rgb(cx, cy), q / 32)


def bgi(a, cx=W / 2, cy=H / 2):
    """Fond sombre avec les isolignes à l'opacité a (images mises en cache)."""
    return _bgi(int(round(cl(a) * 32)), cx, cy).copy()


def vig_band(dst, cx, y, width, k=1.0, h=8, gap=6, a=1.0):
    if k <= 0.01:
        return
    seg = (width - 3 * gap) / 4
    tot = width * k
    x = cx - tot / 2
    d = ImageDraw.Draw(dst)
    for i, col in enumerate(VIG):
        s0 = i * (seg + gap) * k
        x0 = x + s0
        x1 = x0 + seg * k
        c = tuple(int(dst.getpixel((int(cl(x0, 0, W - 1)), int(cl(y, 0, H - 1))))[j] * (1 - a) + col[j] * a) for j in range(3))
        d.rectangle((x0, y, x1, y + h), fill=c)


# ---------------------------------------------------------------- curseur, clics, légendes
@lru_cache(None)
def cursor_sprite():
    s = 4
    pts = [(0, 0), (0, 23), (5.6, 17.8), (9.4, 26.6), (13.2, 25), (9.4, 16.4), (16.8, 16.4)]
    big = Image.new("RGBA", (34 * s, 40 * s), (0, 0, 0, 0))
    P = [(6 * s + x * s, 5 * s + y * s) for x, y in pts]
    sh = Image.new("RGBA", big.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon([(x + 1.5 * s, y + 2.5 * s) for x, y in P], fill=(0, 0, 0, 120))
    sh = sh.filter(ImageFilter.GaussianBlur(2.5 * s))
    d = ImageDraw.Draw(big)
    d.polygon(P, fill=(255, 255, 255, 255))
    d.line(P + [P[0]], fill=(18, 22, 26, 255), width=int(1.7 * s), joint="curve")
    sh.alpha_composite(big)
    return sh.resize((34, 40), Image.LANCZOS)  # pointe en (6, 5)


@lru_cache(None)
def ripples():
    out = []
    for i in range(16):
        k = i / 15
        r = 7 + 30 * eo(k)
        s = 3
        im = Image.new("RGBA", (90 * s, 90 * s), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        c = 45 * s
        a = 1 - k
        d.ellipse((c - r * s, c - r * s, c + r * s, c + r * s), fill=(255, 255, 255, int(70 * a)),
                  outline=YELLOW + (int(255 * a),), width=int(3.2 * s))
        out.append(im.resize((90, 90), Image.LANCZOS))
    return out


@lru_cache(256)
def caption_img(title, sub):
    pad, maxw = 30, 1080
    tl = wrap(title, "semi", 40, maxw)
    sl = wrap(sub, "reg", 27, maxw) if sub else []
    tw = max([font("semi", 40).getlength(x) for x in tl] + [font("reg", 27).getlength(x) for x in sl])
    w = int(tw + 2 * pad + 22)
    h = int(24 + 52 * len(tl) + (6 + 38 * len(sl) if sl else 0) + 20)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 14, fill=PANEL + (236,))
    d.rounded_rectangle((pad - 8, 26, pad - 2, h - 26), 3, fill=GREEN + (255,))
    y = 20
    for x in tl:
        d.text((pad + 14, y), x, font=font("semi", 40), fill=WHITE)
        y += 52
    y += 6
    for x in sl:
        d.text((pad + 14, y), x, font=font("reg", 27), fill=SOFT)
        y += 38
    return with_shadow(im, 14, (0, 8), 120)


def caption(dst, t, t0, t1, title, sub=None, pos="bl"):
    a = fade(t, t0, t1, 0.35, 0.3)
    if a <= 0:
        return
    im, pad = caption_img(title, sub)
    dy = (1 - eo((t - t0) / 0.45)) * 26
    x = 60 - pad if pos[1] == "l" else W - 60 - im.width + pad
    y = H - 60 - im.height + pad + dy if pos[0] == "b" else 60 - pad + dy
    put(dst, im, x, y, a)


@lru_cache(32)
def chapter_img(label):
    num, name = label.split(" ", 1)
    f = font("semi", 22)
    w = int(f.getlength(num) + f.getlength(name) + 58)
    im = Image.new("RGBA", (w, 44), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, 43), 22, fill=PANEL + (205,))
    d.text((20, 8), num, font=f, fill=YELLOW)
    d.text((20 + f.getlength(num) + 16, 8), name, font=f, fill=WHITE)
    return im


def chapter(dst, label, a=1.0):
    im = chapter_img(label)
    put(dst, im, W - 40, H - 40, a * 0.95, "rb")


def highlight(dst, box, a, label=None, spot=True):
    x, y, w, h = box
    x, y, w, h = x - 10, y - 10, w + 20, h + 20
    if spot:
        m = Image.new("L", (W, H), int(105 * a))
        ImageDraw.Draw(m).rounded_rectangle((x, y, x + w, y + h), 12, fill=0)
        dst.paste(black(), (0, 0), m)
    s = 2
    ov = Image.new("RGBA", (int(w + 16) * s, int(h + 16) * s), (0, 0, 0, 0))
    ImageDraw.Draw(ov).rounded_rectangle((8 * s, 8 * s, (w + 8) * s, (h + 8) * s), 12 * s,
                                         outline=YELLOW + (255,), width=4 * s)
    ov = ov.resize((int(w + 16), int(h + 16)), Image.LANCZOS)
    put(dst, ov, x - 8, y - 8, a)
    if label:
        f = font("semi", 26)
        tw = int(f.getlength(label)) + 30
        tag = Image.new("RGBA", (tw, 44), (0, 0, 0, 0))
        td = ImageDraw.Draw(tag)
        td.rounded_rectangle((0, 0, tw - 1, 43), 8, fill=YELLOW + (255,))
        td.text((15, 6), label, font=f, fill=INK)
        ty = y - 54 if y - 54 > 70 else y + h + 10
        put(dst, tag, cl(x, 20, W - tw - 20), ty, a)


# ---------------------------------------------------------------- caméra
def cam_target(t, vw=VW, vh=VH, pad=1.12, zmax=1.9):
    if t == "full":
        return (vw / 2, vh / 2, 1.0)
    x, y, w, h = t
    z = cl(min(vw / (w * pad), vh / (h * pad)), 1.0, zmax)
    return (x + w / 2, y + h / 2, z)


def cam_at(keys, t):
    cur = keys[0][1]
    for tk, r, md in keys[1:]:
        if t <= tk:
            break
        k = eio((t - tk) / md) if md > 0 else 1.0
        cur = (cur[0] + (r[0] - cur[0]) * k, cur[1] + (r[1] - cur[1]) * k, cur[2] * (r[2] / cur[2]) ** k)
    return cur


def view(c, vw=VW, vh=VH):
    cx, cy, z = c
    z = max(z, 1.0)  # l'interpolation géométrique peut donner 0,9999999 : jamais plus large que la source
    w, h = vw / z, vh / z
    return max(0.0, cl(cx - w / 2, 0, vw - w)), max(0.0, cl(cy - h / 2, 0, vh - h)), w, h


# ---------------------------------------------------------------- captures
class Rec:
    def __init__(self, name):
        raw = (REC / name / "index.json").read_bytes()
        try:
            j = json.loads(raw.decode("utf-8"))
        except UnicodeDecodeError:  # capture.py écrit avec l'encodage Windows par défaut
            j = json.loads(raw.decode("cp1252"))
        self.name = name
        t0 = j["frames"][0]
        self.rel = [t - t0 for t in j["frames"]]
        self.len = self.rel[-1]
        self.cues, self.marks, self.clicks, self.keys, self.success = {}, {}, [], [], []
        pos = []
        for e in j["events"]:
            t, k = e["t"] - t0, e["type"]
            if k == "pos":
                pos.append((t, e["x"], e["y"]))
            elif k == "click":
                self.clicks.append((t, e["x"], e["y"]))
            elif k == "key":
                self.keys.append(t)
            elif k == "success":
                self.success.append(t)
            elif k == "cue":
                self.cues.setdefault(e["name"], t)
            elif k == "mark":
                self.marks[e["name"]] = (t, tuple(e["box"]))
        pos.sort()
        self.pt = np.array([p[0] for p in pos])
        self.px = np.array([p[1] for p in pos])
        self.py = np.array([p[2] for p in pos])

    def c(self, name, off=0.0):
        return self.cues[name] + off

    def m(self, name):
        return self.marks[name][1]

    def mt(self, name, off=0.0):
        return self.marks[name][0] + off

    def index(self, t):
        return max(0, bisect.bisect_right(self.rel, t) - 1)

    def cursor(self, t):
        return float(np.interp(t, self.pt, self.px)), float(np.interp(t, self.pt, self.py))


@lru_cache(4)
def load_frame(name, i, half=False):
    im = Image.open(REC / name / "f" / f"{i:06d}.jpg")
    if half:  # décodage JPEG à mi-résolution (1440 x 810), 4 fois plus rapide, suffisant sans zoom fort
        im.draft("RGB", (im.width // 2, im.height // 2))
    return im.convert("RGB")


RECS = {}


def rec(name):
    if name not in RECS:
        RECS[name] = Rec(name)
    return RECS[name]


# ---------------------------------------------------------------- plans
class Shot:
    def __init__(self, dur, trans="fade", xf=0.5, caps=(), chapter=None, sfx=(), whoosh=None):
        self.dur, self.trans = dur, trans
        self.xf = 0.0 if trans == "cut" else xf
        self.caps = [c if c[1] is not None else (c[0], dur - 0.25) + tuple(c[2:]) for c in caps]
        self.chapter, self.sfx, self.whoosh = chapter, list(sfx), whoosh
        self.start = 0.0
        self.section = None

    def render(self, t):
        img = self.draw(t)
        for c in self.caps:
            caption(img, t, *c)
        if self.chapter:
            chapter(img, self.chapter)
        return img

    def events(self):
        out = list(self.sfx)
        out += [(c[0] + 0.05, "pop") for c in self.caps]
        return out


class Graphic(Shot):
    def __init__(self, fn, dur, **kw):
        super().__init__(dur, **kw)
        self.fn = fn

    def draw(self, t):
        return self.fn(t)


class Clip(Shot):
    """Extrait [a, b] (secondes de capture) ; cam, caps, hl et extra en temps de capture."""

    def __init__(self, r, a, b, cam=(), caps=(), hl=(), speed=None, extra=(), cursor=True, **kw):
        speed = speed or (1.4 if r == "app" else 1.0)  # captures de l'app accélérées : vidéo entre 4 et 7 min
        self.r, self.a, self.speed = rec(r), a, speed
        loc = lambda x: (x - a) / speed  # noqa: E731
        super().__init__((b - a) / speed, caps=[(loc(c[0]), None if c[1] is None else loc(c[1])) + tuple(c[2:]) for c in caps], **kw)
        keys = [(0.0, cam_target("full"), 0.0)]
        for k in cam:
            tgt = k[1] if not isinstance(k[1], str) or k[1] == "full" else self.r.m(k[1])
            pad = k[3] if len(k) > 3 else 1.12
            zmax = k[4] if len(k) > 4 else 1.9
            keys.append((max(0.0, loc(k[0])), cam_target(tgt, pad=pad, zmax=zmax), k[2] if len(k) > 2 else 0.9))
        if len(keys) > 1 and keys[1][0] == 0.0:
            keys = [(0.0, keys[1][1], 0.0)] + keys[2:]
        self.keys = keys
        self.hl = [(loc(h[0]), loc(h[1]), self.r.m(h[2]) if isinstance(h[2], str) else h[2]) + tuple(h[3:]) for h in hl]
        self.extra = [(loc(t), n) for t, n in extra]
        self.cur = cursor

    def draw(self, t):
        ts = self.a + t * self.speed
        idx = self.r.index(ts)
        x0, y0, w, h = view(cam_at(self.keys, t))
        key = (idx, round(x0, 1), round(y0, 1), round(w, 1))
        if getattr(self, "_key", None) != key:  # source et cadrage inchangés : on réutilise l'image redimensionnée
            fr = load_frame(self.r.name, idx, VW / w <= 1.3)
            s = fr.width / VW
            self._img = fr.resize((W, H), Image.BILINEAR if w * s >= W * 1.2 else Image.BICUBIC, box=(x0 * s, y0 * s, (x0 + w) * s, (y0 + h) * s))
            self._key = key
        img = self._img.copy()
        sc = W / w

        def out(x, y):
            return (x - x0) * sc, (y - y0) * sc

        for hl in self.hl:
            a = fade(t, hl[0], hl[1], 0.35, 0.3)
            if a > 0:
                bx, by, bw, bh = hl[2]
                ox, oy = out(bx, by)
                highlight(img, (ox, oy, bw * sc, bh * sc), a, hl[3] if len(hl) > 3 else None, hl[4] if len(hl) > 4 else True)
        if self.cur:
            press = False
            for tc, cx, cy in self.r.clicks:
                dt = ts - tc
                if 0 <= dt < 0.55:
                    ox, oy = out(cx, cy)
                    put(img, ripples()[min(15, int(dt / 0.55 * 16))], ox, oy, 1.0, "mm")
                    press = press or dt < 0.12
            x, y = out(*self.r.cursor(ts))
            sp = cursor_sprite()
            if press:
                sp = sp.resize((30, 35), Image.BILINEAR)
            put(img, sp, x - 6, y - 5)
        return img

    def events(self):
        out = super().events()
        loc = lambda x: (x - self.a) / self.speed  # noqa: E731
        vis = lambda t: 0 <= t < self.dur - 0.05  # noqa: E731
        if self.cur:
            out += [(loc(t), "click") for t, _, _ in self.r.clicks if vis(loc(t))]
            out += [(loc(t), "key") for t in self.r.keys if vis(loc(t))]
        out += [(loc(t) + 0.05, "chime") for t in self.r.success if vis(loc(t))]
        out += [e for e in self.extra if vis(e[0])]
        for (t0, a, _), (t1, b, md) in zip(self.keys, self.keys[1:]):
            if md > 0 and abs(math.log(b[2] / a[2])) > 0.2:
                out.append((t1, "whoosh_soft"))
        return out


@lru_cache(8)
def still_canvas(path, maxw=0.84, maxh=0.80):
    C = bg_light().copy()
    im = Image.open(IMG / path).convert("RGB")
    s = min(2880 * maxw / im.width, 1620 * maxh / im.height)
    im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    card, pad = with_shadow(rounded(im, 22), 34, (0, 22), 70)
    x, y = (2880 - im.width) // 2, (1620 - im.height) // 2
    C.paste(card, (x - pad, y - pad), card)
    return C, (x, y, im.width, im.height)


class Still(Shot):
    """Image fixe sur fond clair ; cam : [(t, (fx, fy, fw, fh) relatif à l'image | 'full', durée)]."""

    def __init__(self, path, dur, cam=(), hl=(), **kw):
        super().__init__(dur, **kw)
        self.path = path
        _, (px, py, pw, ph) = still_canvas(path)
        u = 2880 / VW

        def box(f):
            return ((px + f[0] * pw) / u, (py + f[1] * ph) / u, f[2] * pw / u, f[3] * ph / u)

        keys = [(0.0, cam_target("full"), 0.0)]
        for k in cam:
            keys.append((k[0], cam_target("full" if k[1] == "full" else box(k[1])), k[2] if len(k) > 2 else 1.2))
        if len(keys) > 1 and keys[1][0] == 0:
            keys = [(0.0, keys[1][1], 0.0)] + keys[2:]
        self.keys = keys
        self.hl = [(h[0], h[1], box(h[2])) + tuple(h[3:]) for h in hl]

    def draw(self, t):
        C, _ = still_canvas(self.path)
        # léger travelling continu en plus des recadrages
        c = cam_at(self.keys, t)
        c = (c[0], c[1], c[2] * (1 + 0.012 * t))
        x0, y0, w, h = view(c)
        s = 2880 / VW
        img = C.resize((W, H), Image.BILINEAR if w * s >= W * 1.2 else Image.BICUBIC, box=(x0 * s, y0 * s, (x0 + w) * s, (y0 + h) * s))
        sc = W / w
        for hl in self.hl:
            a = fade(t, hl[0], hl[1], 0.35, 0.3)
            if a > 0:
                bx, by, bw, bh = hl[2]
                highlight(img, ((bx - x0) * sc, (by - y0) * sc, bw * sc, bh * sc), a, hl[3] if len(hl) > 3 else None, False)
        return img


# ---------------------------------------------------------------- animations
def g_intro(t):
    img = bgi(0.55 * eio(t / 2.5), cy=H / 2 - 30)
    po, pi, pd = eio((t - 0.35) / 1.3), eio((t - 0.85) / 1.1), back((t - 1.85) / 0.45)
    m = eio((t - 2.6) / 0.9)
    f = font("black", 150)
    wm = f.getlength("GridGuard")
    size = int(300 - 110 * m)
    group = 190 + 44 + wm
    left = W / 2 - group / 2
    gx = W / 2 + (left + 95 - W / 2) * m
    gy = H / 2 - 30 + (-40) * m
    put(img, glyph(size, round(po, 3), round(pi, 3), round(pd, 3)), gx, gy, 1.0, "mm")
    x = left + 190 + 44
    for i, ch in enumerate("GridGuard"):
        k = eo((t - 3.05 - i * 0.06) / 0.5)
        put(img, text(ch, "black", 150), x, gy + 12 + (1 - k) * 30, k, "lm")
        x += f.getlength(ch)
    k = fade(t, 4.3, 99)
    put(img, text("Détection de la fraude électrique en temps réel", "slight", 46, SOFT), W / 2, gy + 150 + (1 - k) * 16, k, "mt")
    vig_band(img, W / 2, gy + 235, 560, eio((t - 4.9) / 0.9))
    k = fade(t, 6.4, 99)
    put(img, text("Plateforme Big Data décisionnelle · ONEE · Casablanca", "reg", 30, MUTED), W / 2, H - 150, k, "mt")
    k = fade(t, 7.0, 99)
    put(img, text("Projet Processus décisionnel & Big Data — EMSI", "reg", 26, (120, 135, 148)), W / 2, H - 100, k, "mt")
    return img


def label(img, s, x, y, a, color=YELLOW, anchor="lt"):
    put(img, text(s, "semi", 26, color, track=5), x, y, a, anchor)


def g_problem(t):
    img = bgi(0.22)
    x0 = 200
    # 1. le coût
    a = fade(t, 0.2, 7.3, 0.5, 0.45)
    if a:
        k = eo((t - 0.2) / 0.7)
        label(img, "LE CONSTAT", x0, 300, a, ORANGE)
        put(img, text(f"≈{NB}1{NB}milliard de DH", "black", 120), x0 - (1 - k) * 40, 350, a)
        for i, line in enumerate(["perdus chaque année par l'ONEE en pertes non techniques,", "dont la fraude au compteur électrique."]):
            kk = fade(t, 1.6 + i * 0.25, 7.3, 0.5, 0.45)
            put(img, text(line, "slight", 44, SOFT), x0, 530 + i * 62 + (1 - eo((t - 1.6 - i * 0.25) / 0.5)) * 14, kk)
    # 2. le hasard
    a = fade(t, 7.3, 14.6, 0.5, 0.45)
    if a:
        k = eo((t - 7.3) / 0.7)
        label(img, "DES CONTRÔLES AU HASARD", x0, 250, a, ORANGE)
        put(img, text("1 contrôle sur 11", "black", 120), x0 - (1 - k) * 40, 300, a)
        put(img, text(f"trouve réellement une fraude (≈{NB}9{NB}%) lorsque", "slight", 44, SOFT), x0, 470, fade(t, 8.0, 14.6, 0.5, 0.45))
        put(img, text("les compteurs sont choisis au hasard.", "slight", 44, SOFT), x0, 532, fade(t, 8.2, 14.6, 0.5, 0.45))
        d = ImageDraw.Draw(img)
        for i in range(11):
            kk = fade(t, 8.6 + i * 0.09, 14.6, 0.3, 0.45)
            if kk <= 0:
                continue
            x, y = x0 + i * 128, 680
            hit = i == 6 and t > 10.2
            col = RED if hit else tuple(int(30 + (90 - 30) * kk) for _ in range(3))
            d.rounded_rectangle((x, y, x + 96, y + 96), 16, outline=col if not hit else None, fill=col if hit else None, width=4)
            d.polygon([(x + 54, y + 18), (x + 34, y + 54), (x + 50, y + 54), (x + 42, y + 80), (x + 64, y + 42), (x + 48, y + 42)],
                      fill=WHITE if hit else (70, 84, 96))
        if t > 10.2:
            r = 60 + 70 * eo((t - 10.2) / 0.9)
            ring = Image.new("RGBA", (360, 360), (0, 0, 0, 0))
            ImageDraw.Draw(ring).ellipse((180 - r, 180 - r, 180 + r, 180 + r), outline=RED + (int(220 * (1 - eo((t - 10.2) / 0.9))),), width=5)
            put(img, ring, x0 + 6 * 128 + 48, 728, a, "mm")
    # 3. la question
    a = fade(t, 14.6, 99, 0.5)
    if a:
        k = eo((t - 14.6) / 0.7)
        label(img, "LA QUESTION DE CHAQUE SEMAINE", x0, 260, a, YELLOW)
        put(img, text("Avec 50 visites possibles,", "black", 96), x0 - (1 - k) * 40, 310, a)
        k2 = eo((t - 14.9) / 0.7)
        put(img, text(f"quels compteurs contrôler{NB}?", "black", 96), x0 - (1 - k2) * 40, 430, fade(t, 14.9, 99, 0.5))
        kk = fade(t, 17.0, 99, 0.6)
        put(img, glyph(64), x0 + 32, 660, kk, "mm")
        put(img, text("GridGuard classe chaque jour plus de 42 000 compteurs", "semi", 44, (150, 214, 172)), x0 + 90, 632 + (1 - eo((t - 17) / 0.6)) * 14, kk)
        put(img, text("par risque de fraude, et dit pourquoi.", "semi", 44, (150, 214, 172)), x0 + 90, 692 + (1 - eo((t - 17.2) / 0.6)) * 14, fade(t, 17.2, 99, 0.6))
    return img


def icon(kind, col, size=72):
    s = 3
    S = size * s
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = col + (255,)
    if kind == "detect":
        return glyph(size)
    if kind == "prio":
        for i, w in enumerate((1.0, 0.72, 0.46)):
            y = S * (0.2 + i * 0.27)
            d.rounded_rectangle((S * 0.08, y, S * 0.08 + S * 0.84 * w, y + S * 0.15), S * 0.05, fill=c)
    if kind == "explain":
        d.line((S * 0.12, S * 0.1, S * 0.12, S * 0.9), fill=c, width=int(S * 0.05))
        for i, w in enumerate((0.8, 0.55, 0.35)):
            y = S * (0.18 + i * 0.25)
            d.rectangle((S * 0.2, y, S * 0.2 + S * 0.7 * w, y + S * 0.14), fill=c)
    if kind == "govern":
        P = [(S * 0.5, S * 0.06), (S * 0.88, S * 0.2), (S * 0.84, S * 0.56), (S * 0.5, S * 0.94), (S * 0.16, S * 0.56), (S * 0.12, S * 0.2)]
        d.line(P + [P[0]], fill=c, width=int(S * 0.07), joint="curve")
        d.line([(S * 0.33, S * 0.5), (S * 0.46, S * 0.63), (S * 0.68, S * 0.38)], fill=c, width=int(S * 0.08), joint="curve")
    return im.resize((size, size), Image.LANCZOS)


@lru_cache(64)
def tile(w, h, title, body, col, kind, tsize=40, bsize=27):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 16, fill=(30, 43, 55, 255), outline=(52, 67, 81, 255), width=2)
    d.rounded_rectangle((0, 0, w - 1, 10), 5, fill=col + (255,))
    d.rectangle((0, 6, w - 1, 10), fill=(30, 43, 55, 255))
    d.rectangle((0, 0, w - 1, 5), fill=col + (255,))
    y = 40
    if kind:
        im.alpha_composite(icon(kind, col), (34, y))
        y += 100
    d.text((34, y), title, font=font("semi", tsize), fill=WHITE)
    y += int(tsize * 1.4)
    for line in wrap(body, "reg", bsize, w - 68):
        d.text((34, y), line, font=font("reg", bsize), fill=SOFT)
        y += int(bsize * 1.42)
    return im


def g_value(t):
    img = bgi(0.18)
    label(img, "VALEUR AJOUTÉE", 126, 120, fade(t, 0.2, 99))
    put(img, text("Ce que GridGuard apporte", "semi", 62), 126 - (1 - eo((t - 0.2) / 0.7)) * 30, 160, fade(t, 0.2, 99))
    pillars = [("Détecter", "Un score de risque recalculé en temps réel pour chaque compteur, au plus 12 alertes par jour.", "detect"),
               ("Prioriser", "La tournée de contrôles de la semaine, ajustée à la capacité des équipes.", "prio"),
               ("Expliquer", "Les raisons du score et une note de visite rédigée par une IA locale.", "explain"),
               ("Gouverner", "Qualité des données, lignage, accès par rôle et droit à l'effacement.", "govern")]
    for i, (ti, body, kind) in enumerate(pillars):
        k = eo((t - 1.0 - i * 0.4) / 0.6)
        put(img, tile(390, 360, ti, body, VIG[i], kind), 126 + i * 426, 290 + (1 - k) * 40, k)
    kpis = [(lambda v: f"{int(v * 76)}{NB}%", "des 100 clients les plus suspects", "sont réellement fraudeurs"),
            (lambda v: f"×{NB}{v * 8.8:.1f}".replace(".", ","), "de fraudes trouvées", "par rapport au hasard"),
            (lambda v: f"{v * 0.8:.2f}".replace(".", ","), "AUC du modèle", "Spark MLlib (GBT)")]
    d = ImageDraw.Draw(img)
    for i, (fmt, l1, l2) in enumerate(kpis):
        a = fade(t, 5.6 + i * 0.3, 99, 0.5)
        if a <= 0:
            continue
        cx = 126 + 278 + i * 556
        v = eio((t - 5.6 - i * 0.3) / 1.4)
        put(img, text(fmt(v), "black", 84, WHITE), cx, 720, a, "mt")
        put(img, text(l1, "reg", 28, SOFT), cx, 838, a, "mt")
        put(img, text(l2, "reg", 28, MUTED), cx, 878, a, "mt")
        if i:
            d.line((cx - 278, 740, cx - 278, 900), fill=(52, 67, 81), width=2)
    return img


def g_card(num, title, sub):
    def f(t):
        img = bgi(0.3, cx=W * 0.72)
        k1, k2, k3 = eo((t - 0.25) / 0.6), eo((t - 0.4) / 0.6), eo((t - 0.55) / 0.6)
        x0 = 200
        put(img, text(f"{num:02d}", "black", 210, GREEN), x0 - (1 - k1) * 50, 250, k1)
        vig_band(img, x0 + 160, 545, 320, k2)
        put(img, text(title, "semi", 92), x0 - (1 - k2) * 50, 580, k2)
        put(img, text(sub, "slight", 40, SOFT), x0 - (1 - k3) * 50, 715, k3)
        return img
    return f


def g_extras(t):
    img = bgi(0.18)
    label(img, "CE QUI FAIT LA DIFFÉRENCE", 126, 110, fade(t, 0.2, 99))
    put(img, text("Fonctionnalités complémentaires", "semi", 62), 126 - (1 - eo((t - 0.2) / 0.7)) * 30, 150, fade(t, 0.2, 99))
    items = [("4 rôles métier", "Analyste, Enquêteur, Data engineer, Responsable RGPD : chacun ne voit que ce dont il a besoin."),
             ("Pseudonymisation", "Les clients sont identifiés par un hachage ; nom et adresse ne s'affichent qu'aux rôles autorisés."),
             ("IA générative locale", "La note de visite est rédigée par Llama 3.2 via Ollama, sans envoyer de données à l'extérieur."),
             ("Boucle de rétroaction", "Chaque résultat de contrôle saisi rejoint le réentraînement hebdomadaire du modèle."),
             ("Mode démonstration", "Si le pipeline est arrêté, l'interface bascule sur des données simulées, signalées comme telles."),
             ("Sobre en ressources", "16 services Docker orchestrés pour tenir dans une machine de 8 Go de RAM.")]
    cols = [GREEN, YELLOW, ORANGE, RED, YELLOW, GREEN]
    for i, (ti, body) in enumerate(items):
        k = eo((t - 0.9 - i * 0.35) / 0.6)
        x = 126 + (i % 3) * 568
        y = 290 + (i // 3) * 330 + (1 - k) * 40
        put(img, tile(530, 290, ti, body, cols[i], None, 38, 28), x, y, k)
    return img


def g_recap(t):
    img = bgi(0.2)
    label(img, "EN RÉSUMÉ", 126, 110, fade(t, 0.2, 99))
    put(img, text("GridGuard en chiffres", "semi", 62), 126 - (1 - eo((t - 0.2) / 0.7)) * 30, 150, fade(t, 0.2, 99))
    nums = [(lambda v: f"{int(v * 42):d}{NB}000+", "compteurs scorés en continu"),
            (lambda v: f"≈{NB}{int(v * 2):d}{NB}000", "événements par seconde (Kafka)"),
            (lambda v: f"<{NB}{max(1, int(round(v * 10)))}{NB}s", "pour rescorer tous les compteurs"),
            (lambda v: f"×{NB}{v * 8.8:.1f}".replace(".", ","), "de fraudes trouvées qu'au hasard"),
            (lambda v: f"{v * 99.94:.2f}{NB}%".replace(".", ","), "des relevés passent les contrôles qualité"),
            (lambda v: f"{int(v * 71)}{NB}s", "pour un effacement RGPD sur 12 tables")]
    for i, (fmt, lab) in enumerate(nums):
        a = fade(t, 0.8 + i * 0.3, 99, 0.5)
        if a <= 0:
            continue
        v = eio((t - 0.8 - i * 0.3) / 1.3)
        x = 126 + (i % 3) * 568
        y = 290 + (i // 3) * 250
        ImageDraw.Draw(img).rectangle((x, y + 8, x + 6, y + 150), fill=VIG[i % 4])
        put(img, text(fmt(v), "black", 80), x + 34, y - 4, a)
        put(img, text(lab, "reg", 28, SOFT), x + 34, y + 112, a)
    a = fade(t, 6.2, 99, 0.6)
    put(img, text("Détecter · Prioriser · Expliquer · Gouverner", "semi", 46), W / 2, 850 + (1 - eo((t - 6.2) / 0.6)) * 14, a, "mt")
    vig_band(img, W / 2, 935, 420, eio((t - 6.6) / 0.8))
    return img


@lru_cache(None)
def emsi_card():
    im = Image.open(IMG / "emsi.png").convert("RGB")
    im = im.resize((300, int(300 * im.height / im.width)), Image.LANCZOS)
    return rounded(im, 12)


def g_end(t):
    img = bgi(0.35 * (1 - eio((t - 6.5) / 1.2)), cy=H / 2 - 120)
    k = eo(t / 0.8)
    f = font("black", 110)
    wm = f.getlength("GridGuard")
    left = W / 2 - (140 + 36 + wm) / 2
    put(img, glyph(140), left + 70, 300, k, "mm")
    put(img, text("GridGuard", "black", 110), left + 176, 312 - (1 - k) * 20, k, "lm")
    vig_band(img, W / 2, 400, 420, eio((t - 0.3) / 0.8))
    a = fade(t, 0.8, 99, 0.5)
    put(img, text("Réalisé par AMRANI Ismail et LAMZOURI Ishak", "semi", 40), W / 2, 470, a, "mt")
    put(img, text("Encadré par Mme Fadwa FATHI", "semi", 32, SOFT), W / 2, 530, fade(t, 0.95, 99, 0.5), "mt")
    put(img, text("5IIR AI/DATA · Groupe 3 · EMSI Centre · 2026–2027", "reg", 28, SOFT), W / 2, 588, fade(t, 1.1, 99, 0.5), "mt")
    put(img, text("Projet Processus décisionnel & Big Data", "reg", 28, MUTED), W / 2, 632, fade(t, 1.25, 99, 0.5), "mt")
    put(img, emsi_card(), W / 2, 712, fade(t, 1.5, 99, 0.6), "mt")
    out = 1 - eio((t - 6.6) / 1.3)
    if out < 1:
        img = Image.blend(black(), img, out)
    return img


# ---------------------------------------------------------------- timeline
CARDS = [("Bulletin de vigilance", "L'interface principale : le réseau en un coup d'œil"),
         ("Pipeline en direct", "Le flux de données, du compteur au tableau de bord"),
         ("Alertes", "Les anomalies détectées en temps réel"),
         ("Tournée de contrôles", "Les compteurs à visiter cette semaine"),
         ("Dossier client", "Comprendre, décider, enregistrer le résultat"),
         ("Exploration", "Analyser les pertes dans un cube OLAP"),
         ("Gouvernance", "Qualité, lignage, accès et droit à l'effacement"),
         ("Sous le capot", "L'architecture et les outils de la plateforme")]


def card(n):
    g = Graphic(g_card(n, *CARDS[n - 1]), 2.7, trans="slide", xf=0.55, whoosh="whoosh")
    g.section = {5: ("pause musicale", 1), 6: ("reprise", 2)}.get(n)  # respiration au milieu de la vidéo
    return g


def chap(n):
    return f"{n:02d} {CARDS[n - 1][0]}"


def build():
    import shots
    tl = [Graphic(g_intro, 11.5, trans="cut", sfx=[(0.1, "riser"), (1.95, "impact")])]
    tl[0].section = ("intro", 0)
    tl.append(Graphic(g_problem, 22.5, xf=0.8, whoosh="whoosh_soft", sfx=[(0.3, "pop"), (7.5, "pop"), (10.2, "ping"), (14.8, "pop"), (17.0, "chime")]))
    tl[-1].section = ("problem", 1)
    tl.append(Graphic(g_value, 15.5, xf=0.6, whoosh="whoosh_soft", sfx=[(1.0 + i * 0.4, "pop") for i in range(4)] + [(5.6, "chime")]))
    tl[-1].section = ("value", 2)
    tl += shots.modules(card, chap)
    tl.append(Graphic(g_extras, 14.0, trans="slide", xf=0.55, whoosh="whoosh", sfx=[(0.9 + i * 0.35, "pop") for i in range(6)]))
    tl[-1].section = ("extras", 1)
    tl.append(Graphic(g_recap, 12.5, xf=0.6, whoosh="whoosh_soft", sfx=[(0.8 + i * 0.3, "pop") for i in range(6)] + [(6.2, "chime")]))
    tl[-1].section = ("recap", 2)
    tl.append(Graphic(g_end, 8.0, xf=0.7, whoosh="whoosh_soft", sfx=[(0.2, "impact")]))
    tl[-1].section = ("end", -1)
    t = 0.0
    for i, s in enumerate(tl):
        if i:
            t -= s.xf
        s.start = t
        t += s.dur
    return tl, t


TL, TOTAL, STARTS = None, 0.0, []


def init(rec_dir):
    global REC, TL, TOTAL, STARTS
    REC = Path(rec_dir)
    TL, TOTAL = build()
    STARTS = [s.start for s in TL]


def frame_at(T):
    i = max(0, bisect.bisect_right(STARTS, T) - 1)
    cur = TL[i]
    img = cur.render(min(T - cur.start, cur.dur - 1e-3))
    if i and T < cur.start + cur.xf:
        prev = TL[i - 1]
        b = prev.render(min(T - prev.start, prev.dur - 1e-3))
        k = (T - cur.start) / cur.xf
        if cur.trans == "slide":
            e = eo(k)
            s = 1 - 0.05 * e
            base = Image.blend(b, black(), 0.55 * e).resize((int(W * s), int(H * s)), Image.BILINEAR)
            canvas = black().copy()
            canvas.paste(base, ((W - base.width) // 2, (H - base.height) // 2))
            y = int(H * (1 - e))
            if y < H:
                canvas.paste(img.crop((0, 0, W, H - y)), (0, y))
            img = canvas
        else:
            img = Image.blend(b, img, eio(k))
    return img


def sfx_events():
    ev = []
    for s in TL:
        if s.whoosh and s.start > 0:
            ev.append((max(0.0, s.start - 0.12), s.whoosh))
        ev += [(s.start + t, n) for t, n in s.events() if t >= 0]
    ev.sort()
    out = []
    for t, n in ev:  # pas deux fois le même bruitage à moins de 60 ms
        if not any(n == m and abs(t - u) < 0.06 for u, m in out[-6:]):
            out.append((t, n))
    return out


def sections():
    out = []
    for s in TL:
        if s.section:
            out.append((s.start, s.section[1]))
    return out


def render_chunk(job):
    i0, i1, path = job
    if path.exists() and subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-c", "copy", "-f", "null", "-"], capture_output=True).returncode == 0:
        return path  # morceau déjà rendu lors d'un essai précédent
    p = subprocess.Popen([FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-threads", "2", "-pix_fmt", "yuv420p",
                          "-g", "60", str(path)], stdin=subprocess.PIPE)
    for i in range(i0, i1):
        p.stdin.write(frame_at(i / FPS).tobytes())
    p.stdin.close()
    assert p.wait() == 0, path
    return path


def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


FFMPEG = ffmpeg()


def main():
    init(sys.argv[1])
    mode = sys.argv[2]
    if mode == "plan":
        for s in TL:
            name = s.__class__.__name__
            what = getattr(s, "path", None) or (f"{s.r.name} {s.a:.1f}-{s.a + s.dur * s.speed:.1f}" if name == "Clip" else s.fn.__name__ if name == "Graphic" else "")
            print(f"{s.start:7.2f} {s.dur:6.2f} {name:8} {what} {s.chapter or ''}")
        print(f"total {TOTAL:.1f} s = {int(TOTAL // 60)} min {TOTAL % 60:.0f} s")
        return
    if mode == "frames":
        out = Path(sys.argv[3])
        out.mkdir(parents=True, exist_ok=True)
        for x in sys.argv[4].split(","):
            frame_at(float(x)).save(out / f"t{float(x):07.2f}.jpg", quality=90)
        return
    out = Path(sys.argv[3])
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    tmp = out.parent / (out.stem + "_parts")
    tmp.mkdir(parents=True, exist_ok=True)
    n = int(TOTAL * FPS)
    step = FPS * 12
    jobs = [(a, min(n, a + step), tmp / f"part{a // step:03d}.mp4") for a in range(0, n, step)]
    print(f"{n} images, {len(jobs)} morceaux, {workers} processus", flush=True)
    pool = Pool(workers, initializer=init, initargs=(sys.argv[1],))
    results = pool.imap(render_chunk, jobs)  # la vidéo se rend pendant que la bande son est calculée
    wav = tmp / "audio.wav"
    if not wav.exists():
        mus = audio.music(sections(), TOTAL)
        mix = audio.mix(TOTAL, mus, sfx_events())
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(audio.SR)
            w.writeframes((mix * 32767).astype(np.int16).tobytes())
    print("bande son prête", flush=True)
    for k, p in enumerate(results):
        print(f"  {k + 1}/{len(jobs)} {p.name}", flush=True)
    pool.close()
    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{j[2].as_posix()}'\n" for j in jobs), encoding="utf-8")
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(wav),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
    print("ok", out, flush=True)


if __name__ == "__main__":
    main()
