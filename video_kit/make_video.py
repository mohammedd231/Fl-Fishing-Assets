"""Reel Florida tip-video maker (@fishing4513).
Animated 1080x1920 TikTok video: hook -> 3 tips -> fixed app CTA. Voice = ElevenLabs mp3 of the hook+tips,
plus the fixed CTA voice in assets/cta_voice.mp3. Sound effects only, NO music.

    python3 make_video.py spec.json tips_voice.mp3 out.mp4 [--preview t1 t2 ...]

spec.json (see README.md for the full schema and visual types):
{
  "slug": "snook-incoming-tide",
  "hook": {"top": "Snook ignoring", "bottom": "your bait?", "fish": "snook"},
  "tips": [ {"label": "TIP #1", "title": "...", "sub": "...", "visual": {"type": "tide", "label": "Incoming tide"}}, ... x3 ],
  "voice_sections": ["hook line", "tip 1 line", "tip 2 line", "tip 3 line"]
}
"""
import json
import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
AS = os.path.join(HERE, "assets")
W, H, FPS, SR = 1080, 1920, 30, 44100
WHITE, CORAL, CORAL_D, GREEN, RED = (255, 255, 255), (255, 122, 92), (235, 95, 60), (46, 204, 113), (239, 68, 68)
INK, TEAL_D, WIRE = (6, 45, 50), (8, 70, 80), (92, 64, 44)
FONT_DIR = "/usr/share/fonts/truetype/google-fonts/"
BOLD, MED = FONT_DIR + "Poppins-Bold.ttf", FONT_DIR + "Poppins-Medium.ttf"
random.seed(4)
_fonts = {}


def font(path, size):
    k = (path, size)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(path, size)
    return _fonts[k]


def wrap(d, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if d.textlength(t, font=f) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


def rounded(im, r):
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=r, fill=255)
    im = im.convert("RGBA")
    im.putalpha(Image.fromarray(np.minimum(np.array(im.getchannel("A")), np.array(m))))
    return im

# ---------- easing ----------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def prog(t, s, d):
    return clamp((t - s) / d)


def ease_out(x):
    return 1 - (1 - x) ** 3


def ease_io(x):
    return 3 * x * x - 2 * x ** 3


def back(x, s=1.7):
    x -= 1
    return x * x * ((s + 1) * x + s) + 1

# ---------- background ----------
yy = np.linspace(0, 1, H)[:, None]
grad = np.array([18, 140, 150]) * (1 - yy) + np.array([4, 38, 48]) * yy
BASE = Image.fromarray(np.repeat(grad[:, None, :], W, axis=1).reshape(H, W, 3).astype(np.uint8))
BUB = [dict(x=random.uniform(40, W - 40), y0=random.uniform(0, H), r=random.uniform(4, 14), sp=random.uniform(60, 160), ph=random.uniform(0, 6)) for _ in range(40)]


def background(t):
    img = BASE.copy()
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for k in range(5):
        cx = 150 + k * 210 + 60 * math.sin(t * 0.4 + k)
        d.polygon([(cx - 40, 0), (cx + 40, 0), (cx + 260, H), (cx + 60, H)], fill=(255, 255, 255, int(18 + 10 * math.sin(t * 0.8 + k * 1.3))))
    for b in BUB:
        y = (b["y0"] - b["sp"] * t) % (H + 40) - 20
        x = b["x"] + 12 * math.sin(t * 2 + b["ph"])
        d.ellipse([x - b["r"], y - b["r"], x + b["r"], y + b["r"]], outline=(255, 255, 255, 110), width=2)
    ov = ov.filter(ImageFilter.GaussianBlur(1.2))
    img.paste(ov, (0, 0), ov)
    return img

# ---------- text ----------
_tc = {}


def text_layer(txt, size, color=WHITE, maxw=960, bold=True):
    k = (txt, size, color, maxw, bold)
    if k in _tc:
        return _tc[k]
    f = font(BOLD if bold else MED, size)
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    lines = wrap(tmp, txt, f, maxw)
    lh = int(size * 1.18)
    w = int(max(tmp.textlength(l, font=f) for l in lines)) + 20
    lay = Image.new("RGBA", (w, lh * len(lines) + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i, l in enumerate(lines):
        x = (w - d.textlength(l, font=f)) / 2
        d.text((x + 3, 14 + i * lh), l, font=f, fill=(0, 0, 0, 90))
        d.text((x, 10 + i * lh), l, font=f, fill=color)
    _tc[k] = lay
    return lay


def paste_scaled(img, lay, cx, cy, s, a):
    w, h = max(1, int(lay.width * s)), max(1, int(lay.height * s))
    l2 = lay.resize((w, h), Image.LANCZOS) if (w, h) != lay.size else lay.copy()
    if a < 1:
        l2.putalpha(l2.getchannel("A").point(lambda v: int(v * a)))
    img.paste(l2, (int(cx - w / 2), int(cy - h / 2)), l2)


def pop_text(img, txt, size, cy, t, start, color=WHITE, end=None, bold=True, maxw=960, cx=W / 2):
    if t < start or (end is not None and t > end + 0.25):
        return
    p = prog(t, start, 0.35)
    a = clamp(p * 2.5) * (1 - (prog(t, end, 0.25) if end is not None and t > end else 0))
    paste_scaled(img, text_layer(txt, size, color, maxw, bold), cx, cy, 0.6 + 0.4 * back(p), a)


def pill(img, txt, cy, t, start, end=None, fill=CORAL_D, size=46):
    if t < start or (end is not None and t > end + 0.25):
        return
    f = font(BOLD, size)
    tw = ImageDraw.Draw(img).textlength(txt, font=f)
    lay = Image.new("RGBA", (int(tw + 90), size + 50), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle([0, 0, lay.width - 1, lay.height - 1], radius=lay.height // 2, fill=fill)
    d.text((45, 25 - size * 0.12), txt, font=f, fill=WHITE)
    p = prog(t, start, 0.35)
    a = clamp(p * 2.5) * (1 - (prog(t, end, 0.25) if end is not None and t > end else 0))
    paste_scaled(img, lay, W / 2, cy, 0.5 + 0.5 * back(p), a)


def check(d, cx, cy, r, p, ok=True):
    if p <= 0:
        return
    rr = r * back(p)
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=GREEN if ok else RED)
    lw = max(2, int(rr * 0.2))
    if ok:
        d.line([(cx - rr * 0.45, cy), (cx - rr * 0.1, cy + rr * 0.35), (cx + rr * 0.5, cy - rr * 0.35)], fill=WHITE, width=lw, joint="curve")
    else:
        k = rr * 0.38
        d.line([(cx - k, cy - k), (cx + k, cy + k)], fill=WHITE, width=lw)
        d.line([(cx - k, cy + k), (cx + k, cy - k)], fill=WHITE, width=lw)


def shadow_paste(img, lay, x, y, rad=36, alpha=90):
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x + 10, y + 24, x + lay.width + 10, y + lay.height + 24], radius=rad, fill=(0, 0, 0, alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(20))
    img.paste(sh, (0, 0), sh)
    img.paste(lay, (int(x), int(y)), lay)


def finger(d, x, y, pressed=False):
    rr = 34 * (0.85 if pressed else 1)
    d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=WHITE, outline=(0, 0, 0), width=4)


def ripples(d, px, py, t0, t):
    for k in range(3):
        rp = ((t - t0) * 1.2 + k / 3) % 1
        r = 50 + 110 * rp
        d.ellipse([px - r, py - r, px + r, py + r], outline=CORAL, width=max(1, int(10 * (1 - rp))))

# ---------- images ----------
_img = {}


def load_asset(name):
    """'redfish' -> assets/fish/redfish.(png|jpg); 'baits/live_shrimp.jpg' -> that file."""
    if name in _img:
        return _img[name]
    cands = [os.path.join(AS, name), os.path.join(AS, "fish", name), os.path.join(AS, "baits", name)] + [os.path.join(AS, sub, name + ext) for sub in ("fish", "baits") for ext in (".png", ".jpg")]
    path = next((c for c in cands if os.path.isfile(c)), None)
    if path is None:
        raise FileNotFoundError(f"asset not found: {name}")
    im = Image.open(path).convert("RGBA")
    a = np.array(im.getchannel("A"))
    cutout = (a < 10).mean() > 0.15
    _img[name] = (im, cutout)
    return _img[name]


def fit(im, maxw, maxh):
    s = min(maxw / im.width, maxh / im.height)
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)


_fit = {}


def fitted(name, maxw, maxh, radius=36):
    k = (name, maxw, maxh)
    if k not in _fit:
        im, cut = load_asset(name)
        im = fit(im, maxw, maxh)
        _fit[k] = (im if cut else rounded(im, radius), cut)
    return _fit[k]


def swim(img, name, x, y, t, angle=0.0, width=760):
    f, cut = fitted(name, width, 420)
    if not cut:
        return False
    f2 = f.rotate(angle + 2.5 * math.sin(t * 9), resample=Image.BICUBIC, expand=True)
    img.paste(f2, (int(x - f2.width / 2), int(y - f2.height / 2)), f2)
    return True


def card(img, name, cx, cy, t, start, maxw=820, maxh=640):
    if t < start:
        return
    lay, cut = fitted(name, maxw, maxh)
    p = prog(t, start, 0.45)
    s = 0.6 + 0.4 * back(p)
    bob = 10 * math.sin(t * 2.2)
    l2 = lay.resize((max(1, int(lay.width * s)), max(1, int(lay.height * s))), Image.LANCZOS)
    x, y = cx - l2.width / 2, cy - l2.height / 2 + bob
    if cut:
        img.paste(l2, (int(x), int(y)), l2)
    else:
        shadow_paste(img, l2, x, y)

# ---------- tip visuals: each draws into the area around y=1000 for scene time t in [s0, s1) ----------
VY = 1000


def v_fish(img, d, v, t, s0, s1):
    name = v["name"]
    if fitted(name, 760, 420)[1]:
        fx = W / 2 + 60 * math.sin((t - s0) * 1.4)
        swim(img, name, fx, VY + 20 * math.sin(t * 2), t, angle=4 * math.sin(t * 1.3))
    else:
        card(img, name, W / 2, VY, t, s0 + 0.3)
    if v.get("label"):
        pop_text(img, v["label"], 50, VY + 300, t, s0 + 0.6, bold=False)


def v_photo(img, d, v, t, s0, s1):
    card(img, v["src"], W / 2, VY - 20, t, s0 + 0.3, 820, 600)
    if v.get("caption"):
        pop_text(img, v["caption"], 54, VY + 340, t, s0 + 0.7, color=CORAL)


def v_compare(img, d, v, t, s0, s1):
    dur = s1 - s0
    for side, (key, ok) in enumerate((("bad", False), ("good", True))):
        cx = W * (0.28 if side == 0 else 0.72)
        st = s0 + 0.4 + side * dur * 0.3
        if t < st:
            continue
        p = prog(t, st, 0.45)
        r = 120 * back(p)
        if v.get(key + "_img"):
            card(img, v[key + "_img"], cx, VY - 80, t, st, 420, 380)
            d = ImageDraw.Draw(img)
            check(d, cx + 150, VY - 230, 54, p, ok)
        else:
            check(d, cx, VY - 60, 120, p, ok)
        lay = text_layer(v[key], 50, WHITE, 440, True)
        paste_scaled(img, lay, cx, VY + 190, 1, clamp(p * 2))
        d = ImageDraw.Draw(img)


def v_tide(img, d, v, t, s0, s1):
    p = ease_out(prog(t, s0 + 0.2, 0.6))
    x0, x1, y0, y1 = 140, W - 140, VY - 300, VY + 260
    box = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    bd = ImageDraw.Draw(box)
    bd.rounded_rectangle([0, 0, box.width - 1, box.height - 1], radius=40, fill=(255, 255, 255, int(235 * p)))
    level = 0.65 - 0.35 * ease_io(prog(t, s0 + 0.6, max(1.0, (s1 - s0) * 0.6)))
    if v.get("direction") == "out":
        level = 0.3 + 0.35 * ease_io(prog(t, s0 + 0.6, max(1.0, (s1 - s0) * 0.6)))
    pts = [(x, box.height * level + 18 * math.sin(x / 60 + t * 3)) for x in range(0, box.width + 1, 8)]
    bd.polygon(pts + [(box.width, box.height), (0, box.height)], fill=(25, 129, 154, int(255 * p)))
    box = rounded(box, 40)
    img.paste(box, (x0, y0), box)
    d = ImageDraw.Draw(img)
    if p >= 1:  # arrow
        ax, ay = W / 2, y0 + 120
        up = v.get("direction", "in") != "out"
        bob = 12 * math.sin(t * 5)
        tip = ay - 60 + bob if up else ay + 60 + bob
        d.line([(ax, ay + 60 + bob), (ax, ay - 60 + bob)], fill=CORAL_D, width=16)
        d.polygon([(ax - 40, tip + (30 if up else -30)), (ax + 40, tip + (30 if up else -30)), (ax, tip - (20 if up else -20))], fill=CORAL_D)
    if v.get("label"):
        pop_text(img, v["label"], 58, y1 + 90, t, s0 + 0.7, color=WHITE)


def v_clock(img, d, v, t, s0, s1):
    p = back(prog(t, s0 + 0.2, 0.5))
    if p <= 0:
        return
    cx, cy, r = W / 2, VY - 40, 250 * p
    d.ellipse([cx - r - 14, cy - r - 14, cx + r + 14, cy + r + 14], fill=CORAL_D)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=WHITE)
    for k in range(12):
        a = k * math.pi / 6
        d.line([(cx + math.sin(a) * r * 0.82, cy - math.cos(a) * r * 0.82), (cx + math.sin(a) * r * 0.92, cy - math.cos(a) * r * 0.92)], fill=INK, width=8)
    hour = float(v.get("hour", 6))
    spin = ease_out(prog(t, s0 + 0.5, 1.4))
    ha = (hour % 12) / 12 * 2 * math.pi * spin + 2 * math.pi * 2 * spin
    ma = 2 * math.pi * 12 * spin
    d.line([(cx, cy), (cx + math.sin(ha) * r * 0.5, cy - math.cos(ha) * r * 0.5)], fill=INK, width=18)
    d.line([(cx, cy), (cx + math.sin(ma) * r * 0.75, cy - math.cos(ma) * r * 0.75)], fill=INK, width=10)
    d.ellipse([cx - 16, cy - 16, cx + 16, cy + 16], fill=CORAL_D)
    if v.get("label"):
        pop_text(img, v["label"], 58, VY + 330, t, s0 + 0.8, color=WHITE)


def v_pin(img, d, v, t, s0, s1):
    x0, y0, x1, y1 = 120, VY - 330, W - 120, VY + 250
    p = ease_out(prog(t, s0 + 0.15, 0.5))
    if p <= 0:
        return
    m = Image.new("RGBA", (x1 - x0, y1 - y0), (120, 200, 210, 255))
    md = ImageDraw.Draw(m)
    # land with mangrove bumps on the left and bottom
    md.polygon([(0, 0), (260, 0), (300, 140), (240, 300), (330, 470), (260, m.height), (0, m.height)], fill=(214, 200, 160))
    for k in range(9):
        bx, by = 220 + 30 * math.sin(k), 40 + k * 62
        md.ellipse([bx - 50, by - 34, bx + 50, by + 34], fill=(46, 125, 70))
    for k in range(6):
        y = 80 + k * 90
        md.arc([420 + (k % 2) * 120, y, 520 + (k % 2) * 120, y + 30], 200, 340, fill=(255, 255, 255), width=4)
    m = rounded(m, 40)
    m.putalpha(m.getchannel("A").point(lambda a: int(a * p)))
    img.paste(m, (x0, y0), m)
    d = ImageDraw.Draw(img)
    px, py = x0 + v.get("x", 0.42) * (x1 - x0), y0 + v.get("y", 0.5) * (y1 - y0)
    st = s0 + 0.7
    if t > st:
        q = prog(t, st, 0.45)
        drop = (1 - ease_out(q)) * -500
        if q >= 1:
            ripples(d, px, py, st + 0.45, t)
        y = py + drop
        d.ellipse([px - 52, y - 170, px + 52, y - 66], fill=CORAL_D)
        d.polygon([(px - 44, y - 104), (px + 44, y - 104), (px, y)], fill=CORAL_D)
        d.ellipse([px - 22, y - 140, px + 22, y - 96], fill=WHITE)
    if v.get("label"):
        pop_text(img, v["label"], 58, y1 + 90, t, s0 + 0.9, color=WHITE)


def v_big(img, d, v, t, s0, s1):
    val = str(v["value"])
    num = "".join(ch for ch in val if ch.isdigit() or ch == ".")
    shown = val
    q = prog(t, s0 + 0.3, 1.0)
    if num and num.replace(".", "").isdigit() and "." not in num and "-" not in val and "–" not in val:
        shown = val.replace(num, str(int(round(int(num) * ease_out(q)))), 1)
    if t > s0 + 0.3:
        pop_text(img, shown, 230, VY - 60, t, s0 + 0.3, color=CORAL)
    if v.get("label"):
        pop_text(img, v["label"], 62, VY + 160, t, s0 + 0.8)


def v_hook(img, d, v, t, s0, s1):
    p = ease_out(prog(t, s0 + 0.2, 0.9))
    x = W / 2 + 30 * math.sin((t - s0) * 2)
    y = VY - 480 + 420 * p
    d.line([(W / 2, VY - 560), (x, y)], fill=(235, 245, 245), width=5)
    s = 2.4
    d.line([(x, y), (x, y + 130 * s / 2)], fill=(25, 25, 25), width=12)
    by = y + 130 * s / 2
    d.arc([x - 60 * s, by - 45 * s, x + 14 * s, by + 34 * s], 0, 180, fill=(25, 25, 25), width=12)
    d.line([(x - 60 * s, by), (x - 60 * s, by - 40 * s)], fill=(25, 25, 25), width=12)
    d.ellipse([x - 12, y - 12, x + 12, y + 12], outline=(25, 25, 25), width=6)
    if v.get("bait"):
        card(img, v["bait"], W / 2 + 270, VY + 60, t, s0 + 0.9, 380, 300)
    if v.get("label"):
        pop_text(img, v["label"], 58, VY + 330, t, s0 + 0.8, color=WHITE)


def v_checklist(img, d, v, t, s0, s1):
    items = v["items"][:4]
    dur = s1 - s0
    y = VY - 250
    for i, it in enumerate(items):
        st = s0 + 0.4 + i * (dur - 0.8) / len(items)
        if t < st:
            break
        p = prog(t, st, 0.35)
        lay = text_layer(it, 56, WHITE, 720, True)
        check(ImageDraw.Draw(img), 170, y + 40, 44, p, True)
        a = clamp(p * 2)
        l2 = lay.copy()
        l2.putalpha(l2.getchannel("A").point(lambda v_: int(v_ * a)))
        img.paste(l2, (240 + int((1 - ease_out(p)) * 80), int(y + 40 - lay.height / 2)), l2)
        y += max(150, lay.height + 40)


VISUALS = {"fish": v_fish, "photo": v_photo, "compare": v_compare, "tide": v_tide, "clock": v_clock,
           "pin": v_pin, "big": v_big, "hook": v_hook, "checklist": v_checklist}
NO_CHECK = {"compare", "checklist"}

# ---------- CTA (fixed, matches assets/cta_voice.mp3) ----------
COLLAGE = rounded(fit(Image.open(os.path.join(AS, "catch_collage.jpg")).convert("RGBA"), 900, 900), 36)
SW = 470
SCREEN = rounded(fit(Image.open(os.path.join(AS, "app_screen.jpg")).convert("RGBA"), SW, 2000), 44)
PLUS_REL = (335 / 672, (1340 - 70) / (1451 - 70))
CTA_SAVE, CTA_CAUGHT, CTA_LEARN, CTA_LEN = 0.1, 2.72, 6.6, 10.11  # offsets inside cta_voice.mp3


def bookmark(d, cx, cy, s, fill):
    w, h = 120 * s, 160 * s
    pts = [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx, cy + h / 2 - 45 * s), (cx - w / 2, cy + h / 2)]
    d.polygon(pts, fill=fill)
    d.line(pts + [pts[0]], fill=WHITE, width=max(2, int(9 * s)), joint="curve")


def cta(img, t, C0, C1, C2):
    d = ImageDraw.Draw(img)
    if t < C1 + 0.3:
        end = C1 - 0.1
        pop_text(img, "Save this post", 96, 470, t, C0 + 0.05, end=end)
        p = prog(t, C0 + 0.15, 0.4)
        if p > 0 and t < end + 0.25:
            bookmark(d, W / 2, 760, 0.4 + 0.6 * back(p), CORAL if t > C0 + 0.8 else (10, 90, 100))
        pop_text(img, "Follow for more tips", 84, 1060, t, C0 + 1.0, color=CORAL, end=end)
        p = prog(t, C0 + 1.3, 0.35)
        if p > 0 and t < end + 0.25:
            following = t > C0 + 2.1
            label = "Following" if following else "+  Follow"
            f = font(BOLD, 58)
            tw = d.textlength(label, font=f) + (60 if following else 0)
            s = 0.5 + 0.5 * back(p)
            press = 0.9 if C0 + 1.95 < t < C0 + 2.1 else 1
            bw, bh = (tw + 130) * s * press, 120 * s * press
            bx, by = W / 2 - bw / 2, 1290 - bh / 2
            d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh / 2, fill=WHITE if following else CORAL_D, outline=WHITE, width=4)
            if s > 0.95:
                tx = W / 2 - tw / 2
                if following:
                    d.line([(tx + 6, 1290), (tx + 18, 1303), (tx + 40, 1276)], fill=GREEN, width=8, joint="curve")
                    tx += 60
                d.text((tx, 1250), label, font=f, fill=TEAL_D if following else WHITE)
            if C0 + 1.6 < t < C0 + 2.4:
                fp = ease_io(prog(t, C0 + 1.6, 0.35))
                finger(d, W * 0.8 + (W / 2 + 60 - W * 0.8) * fp, 1600 + (1320 - 1600) * fp, C0 + 1.95 < t < C0 + 2.1)
    elif t < C2 + 0.3:
        mid = C1 + (C2 - C1) * 0.42
        pop_text(img, "Caught one like this?", 84, 230, t, C1 + 0.05)
        pop_text(img, "Share it in the Reel Florida app", 52, 350, t, mid - 0.3, color=(255, 214, 200))
        p = prog(t, C1 + 0.2, 0.45)
        out = ease_io(prog(t, mid, 0.5))
        if p > 0 and out < 1:
            s = (0.6 + 0.4 * back(p)) * (1 - 0.4 * out)
            lay = COLLAGE.resize((int(COLLAGE.width * s), int(COLLAGE.height * s)), Image.LANCZOS)
            shadow_paste(img, lay, W / 2 - lay.width / 2, 960 - lay.height / 2 - out * 1300)
            pop_text(img, "Real catches from our anglers", 50, 1440 - out * 1300, t, C1 + 0.7, bold=False)
        p = ease_out(prog(t, mid + 0.1, 0.7))
        if p > 0:
            sx, sy = W / 2 - SW / 2, 470 + (1 - p) * 1500
            shadow_paste(img, SCREEN, sx, sy, rad=44)
            d = ImageDraw.Draw(img)
            px, py = sx + SW * PLUS_REL[0], sy + SCREEN.height * PLUS_REL[1]
            ft = mid + 0.9
            if t > ft:
                fp = ease_io(prog(t, ft, 0.7))
                fx0, fy0 = W * 0.85, sy + SCREEN.height * 0.55
                if t > ft + 0.7:
                    ripples(d, px, py, ft + 0.7, t)
                finger(d, fx0 + (px - fx0) * fp + 30, fy0 + (py - fy0) * fp + 40, ft + 0.7 < t < ft + 0.9)
    else:
        pop_text(img, "Learn from Florida anglers", 60, 220, t, C2 + 0.05)
        pop_text(img, "Let's build this community", 60, 320, t, C2 + 0.9, color=CORAL)
        sx, sy = W / 2 - SW / 2, 470
        shadow_paste(img, SCREEN, sx, sy, rad=44)
        d = ImageDraw.Draw(img)
        ripples(d, sx + SW * PLUS_REL[0], sy + SCREEN.height * PLUS_REL[1], C2, t)
        f = font(BOLD, 46)
        parts = ["Link in bio", "Sign in", "Tap +"]
        ws = [d.textlength(x, font=f) for x in parts]
        gap = 80
        x = (W - (sum(ws) + gap * 2)) / 2
        for i, ptxt in enumerate(parts):
            if t < C2 + 0.2 + i * 0.3:
                break
            d.text((x, 1530), ptxt, font=f, fill=CORAL if i == 2 else WHITE)
            x += ws[i]
            if i < 2:
                d.line([(x + 18, 1560), (x + gap - 18, 1560)], fill=WHITE, width=5)
                d.line([(x + gap - 30, 1549), (x + gap - 18, 1560), (x + gap - 30, 1571)], fill=WHITE, width=5)
                x += gap
        if t > C2 + 1.1:
            pul = 1 + 0.04 * math.sin(t * 6)
            f = font(BOLD, int(56 * pul))
            label = "Link in bio  ·  Free"
            tw = d.textlength(label, font=f)
            bw, bh = tw + 120, 120 * pul
            bx, by = W / 2 - bw / 2, 1700 - bh / 2
            d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh / 2, fill=CORAL_D)
            d.text((W / 2 - tw / 2, by + bh / 2 - 40 * pul), label, font=f, fill=WHITE)


def handle(img):
    d = ImageDraw.Draw(img)
    hf = font(BOLD, 34)
    tw = d.textlength("@fishing4513", font=hf)
    d.rounded_rectangle([W / 2 - tw / 2 - 26, 60, W / 2 + tw / 2 + 26, 120], radius=30, fill=TEAL_D, outline=WHITE, width=2)
    d.text((W / 2 - tw / 2, 68), "@fishing4513", font=hf, fill=WHITE)

# ---------- audio ----------
def decode(path):
    tmp = path + ".dec.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-ar", str(SR), "-ac", "1", tmp], check=True)
    _, x = wavfile.read(tmp)
    os.remove(tmp)
    return x.astype(np.float64) / 32768


def speech_spans(x, thr_db=-35, min_sil=0.15):
    """Returns list of (start, end) of speech in seconds, by 10 ms RMS frames."""
    hop = int(0.01 * SR)
    n = len(x) // hop
    rms = np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    loud = 20 * np.log10(rms / (np.abs(x).max() + 1e-9)) > thr_db
    spans, s = [], None
    for i, v in enumerate(loud):
        if v and s is None:
            s = i
        if not v and s is not None:
            spans.append([s, i])
            s = None
    if s is not None:
        spans.append([s, n])
    merged = []
    for a, b in spans:
        if merged and (a - merged[-1][1]) * 0.01 < min_sil:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    return [(a * 0.01, b * 0.01) for a, b in merged if (b - a) > 3]


def section_starts(spans, sections):
    """Start time of each voice section. Sections are joined with ' ... ' in the TTS prompt, so the
    section breaks are the longest pauses; pick the longest pause near the text-length estimate."""
    t0, t1 = spans[0][0], spans[-1][1]
    lens = [max(1, len(s)) for s in sections]
    tot = sum(lens)
    starts, acc = [t0], 0
    gaps = [(spans[i + 1][0], spans[i + 1][0] - spans[i][1]) for i in range(len(spans) - 1)]
    for L in lens[:-1]:
        acc += L
        exp = t0 + (t1 - t0) * acc / tot
        near = [g for g in gaps if abs(g[0] - exp) < 2.2 and g[0] > starts[-1] + 0.8]
        starts.append(max(near, key=lambda g: g[1] - 0.08 * abs(g[0] - exp))[0] if near else exp)
    return starts


def pop_snd():
    n = int(0.09 * SR); tt = np.arange(n) / SR
    return np.sin(2 * np.pi * np.cumsum(np.linspace(900, 420, n)) / SR) * np.exp(-tt * 38) * 0.55


RNG = np.random.default_rng(7)


def whoosh_snd(d=0.45):
    n = int(d * SR)
    x = RNG.standard_normal(n)
    out = np.zeros(n); y = 0.0
    for k in range(n):
        y += (0.02 + 0.25 * math.sin(math.pi * k / n)) * (x[k] - y)
        out[k] = y
    return out * np.sin(np.pi * np.arange(n) / n) * 1.6


def ding_snd(ok=True):
    n = int(0.7 * SR); tt = np.arange(n) / SR
    if ok:
        s = np.sin(2 * np.pi * 880 * tt) * np.exp(-tt * 6) + np.sin(2 * np.pi * 1320 * tt) * np.exp(-tt * 7)
        return s * 0.3
    return np.sign(np.sin(2 * np.pi * 140 * tt)) * np.exp(-tt * 9) * 0.18


def tap_snd():
    n = int(0.05 * SR); tt = np.arange(n) / SR
    return (RNG.standard_normal(n) * 0.5 + np.sin(2 * np.pi * 1800 * tt)) * np.exp(-tt * 120) * 0.6


def bubble_snd():
    n = int(0.06 * SR); tt = np.arange(n) / SR
    return np.sin(2 * np.pi * np.cumsum(np.linspace(600, 1500, n)) / SR) * np.exp(-tt * 50) * 0.12

# ---------- main ----------
def build(spec, voice_path, out, preview=None):
    sections = spec["voice_sections"]
    assert len(sections) == 4 and len(spec["tips"]) == 3, "need hook + 3 tips"
    VOFF = 0.15
    tv = decode(voice_path)
    cv = decode(os.path.join(AS, "cta_voice.mp3"))
    spans = speech_spans(tv)
    st = section_starts(spans, sections)
    speech_end = spans[-1][1]
    B = [0.0] + [VOFF + s - 0.12 for s in st[1:]]  # scene starts: hook, tip1, tip2, tip3
    CTA_AT = VOFF + speech_end + 0.45  # where cta_voice.mp3 starts
    C0, C1, C2 = CTA_AT + CTA_SAVE - 0.05, CTA_AT + CTA_CAUGHT - 0.05, CTA_AT + CTA_LEARN - 0.05
    DUR = CTA_AT + CTA_LEN + 1.2
    scenes = B + [C0]
    print("scene starts", [round(x, 2) for x in scenes], "duration", round(DUR, 2))
    hook = spec["hook"]

    def frame(t):
        img = background(t)
        d = ImageDraw.Draw(img)
        if t < scenes[1]:
            e = scenes[1] - 0.2
            pop_text(img, hook["top"], 92, 520, t, 0.1, end=e)
            pop_text(img, hook["bottom"], 92, 640, t, 0.45, color=CORAL, end=e)
            name = hook.get("fish")
            if name:
                if fitted(name, 760, 420)[1]:
                    fx = -250 + (W + 750) * ease_io(prog(t, 0.2, max(1.5, scenes[1] - 0.2)))
                    swim(img, name, fx, 1180, t)
                else:
                    card(img, name, W / 2, 1150, t, 0.3, 860, 600)
        elif t < C0:
            i = max(k for k in range(1, 4) if t >= scenes[k])
            s0, s1 = scenes[i], scenes[i + 1]
            tip = spec["tips"][i - 1]
            e = s1 - 0.25
            pill(img, tip.get("label", f"TIP #{i}"), 300, t, s0 + 0.05, end=e)
            pop_text(img, tip["title"], 80, 430, t, s0 + 0.25, end=e)
            if t <= e + 0.25:
                v = tip.get("visual", {})
                VISUALS[v.get("type", "photo")](img, ImageDraw.Draw(img), v, t, s0, s1)
            if tip.get("sub"):
                pop_text(img, tip["sub"], 54, 1540, t, s0 + (s1 - s0) * 0.35, end=e, bold=False)
            if tip.get("visual", {}).get("type") not in NO_CHECK and t <= e:
                check(ImageDraw.Draw(img), W / 2, 1710, 50, prog(t, s0 + (s1 - s0) * 0.6, 0.35))
        else:
            cta(img, t, C0, C1, C2)
        handle(img)
        return img

    if preview:
        for s in preview:
            frame(float(s)).convert("RGB").save(f"{out}_prev_{s}.png")
        return
    # video
    silent = out + ".silent.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    for k in range(int(DUR * FPS)):
        ff.stdin.write(frame(k / FPS).convert("RGB").tobytes())
    ff.stdin.close()
    ff.wait()
    # audio: voice + sound effects, no music
    N = int(DUR * SR)
    voice, sfx = np.zeros(N), np.zeros(N)

    def place(track, clip, t, g=1.0):
        i = int(t * SR); j = min(N, i + len(clip))
        if 0 <= i < N:
            track[i:j] += clip[: j - i] * g
    place(voice, tv / (np.abs(tv).max() + 1e-9) * 0.9, VOFF)
    place(voice, cv / (np.abs(cv).max() + 1e-9) * 0.9, CTA_AT)
    place(sfx, whoosh_snd(0.7), 0.2, 0.7)
    for tt_ in (0.1, 0.45):
        place(sfx, pop_snd(), tt_)
    for i in range(1, 4):
        s0, s1 = scenes[i], scenes[i + 1]
        typ = spec["tips"][i - 1].get("visual", {}).get("type")
        place(sfx, whoosh_snd(), s0 - 0.05, 0.7)
        place(sfx, pop_snd(), s0 + 0.05); place(sfx, pop_snd(), s0 + 0.25); place(sfx, pop_snd(), s0 + (s1 - s0) * 0.35)
        if typ not in NO_CHECK:
            place(sfx, ding_snd(True), s0 + (s1 - s0) * 0.6)
        if typ == "compare":
            place(sfx, ding_snd(False), s0 + 0.4); place(sfx, ding_snd(True), s0 + 0.4 + (s1 - s0) * 0.3)
        if typ == "checklist":
            n_ = len(spec["tips"][i - 1]["visual"]["items"][:4])
            for k in range(n_):
                place(sfx, ding_snd(True), s0 + 0.4 + k * (s1 - s0 - 0.8) / n_, 0.6)
        if typ == "pin":
            place(sfx, tap_snd(), s0 + 1.15)
        if typ == "clock":
            for k in range(12):
                place(sfx, tap_snd(), s0 + 0.5 + k * 0.11, 0.3)
    for tt_ in RNG.uniform(0, C0, 40):
        place(sfx, bubble_snd(), tt_)
    mid = C1 + (C2 - C1) * 0.42
    place(sfx, whoosh_snd(), C0 - 0.1, 0.7)
    for tt_ in (C0 + 0.05, C0 + 0.15, C0 + 1.0, C0 + 1.3, C1 + 0.05, C1 + 0.2, mid - 0.3, C2 + 0.05, C2 + 0.9, C2 + 1.1, C2 + 1.4):
        place(sfx, pop_snd(), tt_)
    place(sfx, tap_snd(), C0 + 2.0, 0.9); place(sfx, ding_snd(True), C0 + 2.1, 0.8)
    place(sfx, whoosh_snd(0.5), mid, 0.6)
    place(sfx, tap_snd(), mid + 1.6, 0.8)
    mix = voice + sfx * 0.22
    mix = mix / (np.abs(mix).max() + 1e-9) * 0.89
    wav = out + ".wav"
    wavfile.write(wav, SR, (mix * 32767).astype(np.int16))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-af", "loudnorm=I=-13:TP=-1.0:LRA=9", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-shortest", "-movflags", "+faststart", out], check=True)
    os.remove(silent); os.remove(wav)
    print("done", out)


if __name__ == "__main__":
    a = sys.argv[1:]
    prev = a[a.index("--preview") + 1:] if "--preview" in a else None
    build(json.load(open(a[0])), a[1], a[2], prev)
