"""Reel Florida TikTok photo-carousel maker (@fishing4513).

    python3 make_slides.py slides.json out/<slug>/

Style (agreed with Mohammed): 1080x1350 slides, Poppins, soft white-to-aqua gradient, deep teal wave band
at the bottom, ONE tip per slide, number badge, swipe arrow + @fishing4513 pill on the band.
Slides: cover -> one slide per tip -> fixed Reel Florida app CTA.

slides.json:
{
  "slug": "seatrout-popping-cork",
  "species": "Speckled trout",                       # used in the kicker ("SPECKLED TROUT TIP 2/5")
  "cover": {"top": "Want more", "bottom": "speckled trout?", "img": "redfish"},   # or "icon" if no true photo
  "tips": [
    {"title": "Find sandy potholes", "body": "Trout wait on the edges of sand holes in 3-6 ft grass flats.",
     "img": "baits/live_shrimp.jpg"},              # optional real photo of that exact species/bait
    {"title": "Go at first light", "body": "...", "icon": "clock"}   # or a drawn icon if no true photo
  ]
}
Icons: clock, tide, pin, wind, temp, check, cork.  Limits: cover lines <= 18 chars, title <= 30, body <= 110.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
AS = os.path.join(HERE, "assets")
W, H = 1080, 1350
FD = "/usr/share/fonts/truetype/google-fonts/"
BOLD, MED, REG = FD + "Poppins-Bold.ttf", FD + "Poppins-Medium.ttf", FD + "Poppins-Regular.ttf"
TEAL, TEAL_D, INK, GREY, WHITE, CORAL = (0, 128, 138), (6, 78, 90), (17, 24, 39), (55, 65, 81), (255, 255, 255), (235, 95, 60)
BAND_Y = 1150  # top of the wave band
_f = {}


def font(p, s):
    if (p, s) not in _f:
        _f[(p, s)] = ImageFont.truetype(p, s)
    return _f[(p, s)]


def wrap(d, text, f, maxw):
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw or not cur:
            cur = t
        else:
            out.append(cur)
            cur = w
    return out + ([cur] if cur else [])


def text_block(d, text, f, maxw, lh):
    lines = wrap(d, text, f, maxw)
    return lines, lh * len(lines)


def draw_lines(d, lines, f, y, lh, fill):
    for i, l in enumerate(lines):
        d.text(((W - d.textlength(l, font=f)) / 2, y + i * lh), l, font=f, fill=fill)


# ---------- background ----------
def base():
    yy = np.linspace(0, 1, H)[:, None]
    g = np.array([255, 255, 255]) * (1 - yy) + np.array([206, 240, 242]) * yy
    img = Image.fromarray(np.repeat(g[:, None, :], W, axis=1).reshape(H, W, 3).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(img)
    pts = [(x, BAND_Y + 22 * math.sin(x / 95) + 10 * math.sin(x / 37)) for x in range(0, W + 1, 6)]
    d.polygon(pts + [(W, H), (0, H)], fill=(120, 205, 210))  # light under-wave
    pts = [(x, BAND_Y + 34 + 20 * math.sin(x / 110 + 1.6)) for x in range(0, W + 1, 6)]
    d.polygon(pts + [(W, H), (0, H)], fill=TEAL_D)
    return img


def handle_pill(d, cx, cy):
    f = font(BOLD, 34)
    tw = d.textlength("@fishing4513", font=f)
    d.rounded_rectangle([cx - tw / 2 - 28, cy - 30, cx + tw / 2 + 28, cy + 30], radius=30, fill=WHITE)
    d.text((cx - tw / 2, cy - 23), "@fishing4513", font=f, fill=TEAL_D)


def swipe_arrow(d, cx, cy):
    """hand-drawn style curved white arrow pointing right"""
    pts = [(cx - 120 + k * 4, cy + 18 * math.sin((k * 4) / 240 * math.pi) * -1) for k in range(61)]
    d.line(pts, fill=WHITE, width=9, joint="curve")
    ex, ey = pts[-1]
    d.line([(ex - 30, ey - 24), (ex + 2, ey), (ex - 32, ey + 20)], fill=WHITE, width=9, joint="curve")


def band(img, swipe=True, label=None):
    d = ImageDraw.Draw(img)
    if swipe:
        if label:
            f = font(BOLD, 38)
            tw = d.textlength(label, font=f)
            x0 = W / 2 - (tw + 190) / 2
            d.text((x0, 1188), label, font=f, fill=WHITE)
            swipe_arrow(d, x0 + tw + 150, 1212)
            handle_pill(d, W / 2, 1290)
            return
        handle_pill(d, W / 2 - 90, 1275)
        if False:
            pass
        else:
            swipe_arrow(d, W / 2 + 200, 1272)
    else:
        handle_pill(d, W / 2, 1275)


# ---------- images ----------
def load(name):
    cands = [os.path.join(AS, name), os.path.join(AS, "fish", name), os.path.join(AS, "baits", name)] + \
            [os.path.join(AS, s, name + e) for s in ("fish", "baits") for e in (".png", ".jpg", ".webp")]
    p = next((c for c in cands if os.path.isfile(c)), None)
    if not p:
        raise FileNotFoundError("asset not found: " + name)
    im = Image.open(p).convert("RGBA")
    cut = (np.array(im.getchannel("A")) < 10).mean() > 0.15
    return im, cut


def fit(im, mw, mh):
    s = min(mw / im.width, mh / im.height)
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)


def rounded(im, r=34):
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=r, fill=255)
    im = im.copy()
    im.putalpha(Image.fromarray(np.minimum(np.array(im.getchannel("A")), np.array(m))))
    return im


def paste_shadow(img, lay, x, y, cut):
    a = lay.getchannel("A")
    sh = Image.new("RGBA", (lay.width + 120, lay.height + 120), (0, 0, 0, 0))
    sa = Image.new("L", sh.size, 0)
    sa.paste(a.point(lambda v: int(v * (0.30 if cut else 0.35))), (60, 60 + 18))
    sh.putalpha(sa.filter(ImageFilter.GaussianBlur(22)))
    img.alpha_composite(sh, (int(x - 60), int(y - 60)))
    img.alpha_composite(lay, (int(x), int(y)))


def photo(img, name, cy, mw, mh):
    im, cut = load(name)
    lay = fit(im, mw, mh)
    if not cut:
        lay = rounded(lay)
    paste_shadow(img, lay, W / 2 - lay.width / 2, cy - lay.height / 2, cut)


# ---------- drawn icons (teal, in a circle) ----------
def icon(img, kind, cy, r=210):
    d = ImageDraw.Draw(img)
    cx = W / 2
    d.ellipse([cx - r - 10, cy - r - 10 + 14, cx + r + 10, cy + r + 10 + 14], fill=(178, 222, 226))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=WHITE, outline=TEAL, width=14)
    k = r / 210
    L = lambda pts, w=16: d.line([(cx + x * k, cy + y * k) for x, y in pts], fill=TEAL_D, width=int(w * k), joint="curve")
    if kind == "clock":
        for i in range(12):
            a = i * math.pi / 6
            L([(math.sin(a) * 140, -math.cos(a) * 140), (math.sin(a) * 160, -math.cos(a) * 160)], 10)
        L([(0, 0), (0, 100)], 18); L([(0, 0), (0, -130)], 12)
        d.ellipse([cx - 16, cy - 16, cx + 16, cy + 16], fill=CORAL)
    elif kind == "tide":
        for j, yy in enumerate((-40, 20, 80)):
            L([(x, yy + 18 * math.sin(x / 22)) for x in range(-130, 131, 6)], 14)
        L([(0, -80), (0, -160)], 14); L([(-30, -130), (0, -162), (30, -130)], 14)
    elif kind == "pin":
        d.ellipse([cx - 80 * k, cy - 150 * k, cx + 80 * k, cy + 10 * k], fill=CORAL)
        d.polygon([(cx - 70 * k, cy - 40 * k), (cx + 70 * k, cy - 40 * k), (cx, cy + 120 * k)], fill=CORAL)
        d.ellipse([cx - 32 * k, cy - 102 * k, cx + 32 * k, cy - 38 * k], fill=WHITE)
        L([(-140, 150), (140, 150)], 10)
    elif kind == "wind":
        L([(-130, -60), (60, -60)] + [(60 + 40 * math.sin(a), -100 + 40 * math.cos(a)) for a in np.linspace(math.pi, -math.pi / 2, 12)])
        L([(-130, 10), (100, 10)] + [(100 + 30 * math.sin(a), -20 + 30 * math.cos(a)) for a in np.linspace(math.pi, -math.pi / 2, 10)])
        L([(-130, 80), (40, 80)] + [(40 + 35 * math.sin(a), 115 - 35 * math.cos(a)) for a in np.linspace(math.pi, -math.pi / 2, 10)])
    elif kind == "temp":
        d.rounded_rectangle([cx - 30 * k, cy - 150 * k, cx + 30 * k, cy + 60 * k], radius=30 * k, outline=TEAL_D, width=int(14 * k))
        d.ellipse([cx - 60 * k, cy + 30 * k, cx + 60 * k, cy + 150 * k], fill=CORAL)
        d.rectangle([cx - 14 * k, cy - 60 * k, cx + 14 * k, cy + 60 * k], fill=CORAL)
        for yy in (-110, -70, -30):
            L([(45, yy), (80, yy)], 8)
    elif kind == "cork":
        L([(0, -170), (0, -60)], 6)
        d.ellipse([cx - 70 * k, cy - 80 * k, cx + 70 * k, cy + 40 * k], fill=CORAL)
        d.rectangle([cx - 70 * k, cy - 22 * k, cx + 70 * k, cy - 4 * k], fill=WHITE)
        L([(0, 40), (0, 120)], 6)
        L([(-150, -20 + 12 * math.sin(0)), (-90, -30), (90, -30), (150, -20)], 8)
        for s in (-1, 1):
            d.arc([cx + s * 100 * k - 40 * k, cy - 120 * k, cx + s * 100 * k + 40 * k, cy - 40 * k], 200 if s < 0 else -20, 340 if s < 0 else 160, fill=TEAL, width=int(8 * k))
    else:  # check
        L([(-90, 0), (-25, 70), (100, -80)], 30)


EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"


def emoji(img, ch, cy, r=210):
    """A colour emoji in the same white circle as the drawn icons."""
    d = ImageDraw.Draw(img)
    cx = W / 2
    d.ellipse([cx - r - 10, cy - r - 10 + 14, cx + r + 10, cy + r + 10 + 14], fill=(178, 222, 226))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=WHITE, outline=TEAL, width=14)
    if not os.path.exists(EMOJI_FONT):
        raise SystemExit("Noto Color Emoji font missing: use a drawn icon or a photo for this slide instead")
    t = Image.new("RGBA", (180, 180), (0, 0, 0, 0))
    ImageDraw.Draw(t).text((90, 90), ch, font=ImageFont.truetype(EMOJI_FONT, 109), embedded_color=True, anchor="mm")
    t = t.crop(t.getbbox())
    s = int(r * 1.15)
    t = t.resize((s, int(s * t.height / t.width)), Image.LANCZOS)
    img.alpha_composite(t, (int(cx - t.width / 2), int(cy - t.height / 2)))


def visual(img, item, cy, r):
    """Photo, emoji or drawn icon for a slide; every tip must have one that matches it."""
    if item.get("img"):
        return False
    if item.get("emoji"):
        emoji(img, item["emoji"], cy, r)
    elif item.get("icon"):
        icon(img, item["icon"], cy, r)
    else:
        raise SystemExit(f"slide '{item.get('title', 'cover')}' has no img, emoji or icon: every slide needs a matching picture")
    return True


# ---------- slides ----------
def cover(spec, n_tips):
    img = base()
    d = ImageDraw.Draw(img)
    c = spec["cover"]
    kf = font(MED, 38)
    k = "FLORIDA FISHING TIPS"
    d.text(((W - d.textlength(k, font=kf)) / 2, 110), k, font=kf, fill=TEAL)
    f = font(BOLD, 104)
    l1, h1 = text_block(d, c["top"], f, 980, 118)
    l2, h2 = text_block(d, c["bottom"], f, 980, 118)
    y = 190
    draw_lines(d, l1, f, y, 118, INK)
    draw_lines(d, l2, f, y + h1, 118, TEAL)
    top = y + h1 + h2 + 30
    if c.get("img"):
        photo(img, c["img"], (top + BAND_Y - 20) / 2, 960, min(560, BAND_Y - 60 - top))
    else:
        visual(img, c, (top + BAND_Y - 20) / 2, 200)
    band(img, True, f"Swipe for {n_tips} tips")
    return img


def tip_slide(spec, i, tip, n):
    img = base()
    d = ImageDraw.Draw(img)
    kf = font(MED, 36)
    k = f"{spec.get('species', 'Fishing').upper()} TIP  {i}/{n}"
    d.text(((W - d.textlength(k, font=kf)) / 2, 90), k, font=kf, fill=TEAL)
    tf, bf = font(BOLD, 70), font(MED, 44)
    tl, th = text_block(d, tip["title"], tf, 940, 84)
    bl, bh = text_block(d, tip.get("body", ""), bf, 900, 60) if tip.get("body") else ([], 0)
    vis_h = 440 if tip.get("img") else 400
    badge = 110
    total = vis_h + 40 + badge + 30 + th + (24 + bh if bl else 0)
    y = 150 + max(0, (BAND_Y - 40 - 150 - total) / 2)
    if tip.get("img"):
        photo(img, tip["img"], y + vis_h / 2, 900, vis_h)
    else:
        visual(img, tip, y + vis_h / 2, 190)
    d = ImageDraw.Draw(img)
    y += vis_h + 40
    d.ellipse([W / 2 - badge / 2, y, W / 2 + badge / 2, y + badge], fill=TEAL)
    nf = font(BOLD, 50)
    s = f"{i:02d}"
    d.text((W / 2 - d.textlength(s, font=nf) / 2, y + 22), s, font=nf, fill=WHITE)
    y += badge + 30
    draw_lines(d, tl, tf, y, 84, INK)
    y += th + 24
    draw_lines(d, bl, bf, y, 60, GREY)
    band(img, True)
    return img


CTAS = {
    # Ending slides take turns (Mohammed's rule). Both show the real app screenshot.
    "catch": ("Caught one?", "Post your catch in the Reel Florida app"),
    "bite": ("Today's bite score", "+ the best time to fish your spot. Opens in your browser, nothing to download"),
}


def cta_slide(kind="catch"):
    head, sub = CTAS[kind]
    img = base()
    d = ImageDraw.Draw(img)
    f = font(BOLD, 92 if len(head) <= 12 else 80)
    d.text(((W - d.textlength(head, font=f)) / 2, 90), head, font=f, fill=INK)
    sf = font(MED, 46 if kind == "catch" else 40)
    lh = 60 if kind == "catch" else 54
    lines = wrap(d, sub, sf, 980)
    draw_lines(d, lines, sf, 210, lh, TEAL_D)
    top = 210 + lh * len(lines) + 30
    scr = rounded(fit(Image.open(os.path.join(AS, "app_screen.jpg")).convert("RGBA"), 700, BAND_Y - top - 250), 40)
    paste_shadow(img, scr, W / 2 - scr.width / 2, top, False)
    d = ImageDraw.Draw(img)
    by = top + scr.height + 30
    bf = font(BOLD, 52)
    t = "LINK IN BIO"
    tw = d.textlength(t, font=bf)
    d.rounded_rectangle([W / 2 - tw / 2 - 70, by, W / 2 + tw / 2 + 70, by + 110], radius=55, fill=TEAL)
    d.text((W / 2 - tw / 2, by + 22), t, font=bf, fill=WHITE)
    ff = font(BOLD, 44)
    fl = "Follow for more tips"
    d.text(((W - d.textlength(fl, font=ff)) / 2, by + 128), fl, font=ff, fill=TEAL_D)
    band(img, False)
    return img


def main(spec_path, out_dir):
    spec = json.load(open(spec_path))
    tips = spec["tips"]
    assert 3 <= len(tips) <= 7, "use 3-7 tips"
    os.makedirs(out_dir, exist_ok=True)
    slides = [cover(spec, len(tips))] + [tip_slide(spec, i + 1, t, len(tips)) for i, t in enumerate(tips)] + [cta_slide(spec.get("cta", "catch"))]
    paths = []
    for k, s in enumerate(slides, 1):
        p = os.path.join(out_dir, f"{k:02d}.jpg")
        s.convert("RGB").save(p, quality=93)
        paths.append(p)
    sheet = Image.new("RGB", (len(slides) * 360, 450), WHITE)
    for k, s in enumerate(slides):
        sheet.paste(s.convert("RGB").resize((360, 450)), (k * 360, 0))
    sheet.save(os.path.join(out_dir, "contact_sheet.png"))
    print("\n".join(paths))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
