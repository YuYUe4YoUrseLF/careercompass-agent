"""Result poster, 1080x1920 PNG (AGENTS.md B11.4), rendered with Pillow.

Fonts: Noto Sans CJK (system package ``fonts-noto-cjk``) or the file in ``CAREERCOMPASS_FONT``.
IP art: ``assets/ip/full/<ip>.png`` when present, otherwise a drawn placeholder card.
"""

from __future__ import annotations

import io
import logging
import os
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from careercompass.kb.schema import DIMENSION_LABELS

ROOT = Path(__file__).resolve().parents[2]
log = logging.getLogger("careercompass.poster")
W, H = 1080, 1920
BG = "#FFFFFF"
MIST = "#F5F5F7"
INK = "#1D1D1F"
MUTED = "#6E6E73"
LINE = "#D2D2D7"
FILL = "#E8E8ED"
FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-{w}.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-{w}.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJKsc-{w}.otf",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "C:/Windows/Fonts/msyh.ttc",
]


@lru_cache(maxsize=1)
def font_path() -> str | None:
    """First usable CJK font file, or None (posters then cannot render Chinese)."""
    custom = os.getenv("CAREERCOMPASS_FONT")
    paths = [custom] if custom else []
    paths += [p.format(w="Regular") for p in FONT_CANDIDATES]
    for p in paths:
        if p and Path(p).exists():
            return p
    return None


@lru_cache(maxsize=16)
def font(size: int, weight: str = "Regular") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    base = font_path()
    if base is None:
        log.warning("no CJK font available; poster text will not render correctly")
        return ImageFont.load_default(size)
    candidates = [base.replace("Regular", weight), base] if "Regular" in base else [base]
    for p in candidates:
        if Path(p).exists():
            try:
                # index 2 is Simplified Chinese in the Noto CJK collection
                return ImageFont.truetype(p, size, index=2 if p.endswith(".ttc") and "Noto" in p else 0)
            except OSError:
                continue
    return ImageFont.load_default(size)


def poster_repo_url() -> str | None:
    url = os.getenv("PUBLIC_REPO_URL", "").strip()
    return url if url.startswith(("http://", "https://")) and "<" not in url else None


def _hex(c: str) -> tuple[int, int, int]:
    return tuple(int(c[i : i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


def _center(d: ImageDraw.ImageDraw, y: int, text: str, f, fill: str) -> None:
    w = d.textlength(text, font=f)
    d.text(((W - w) / 2, y), text, font=f, fill=fill)


def _wrap(d: ImageDraw.ImageDraw, text: str, f, width: int, max_lines: int = 2) -> list[str]:
    """Greedy wrap, then rebalance so the last line is never a lone character; ellipsis if too long."""
    lines, cur = [], ""
    for ch in text:
        if d.textlength(cur + ch, font=f) > width:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    if len(lines) == 2 and len(lines[1]) <= 3:
        joined = lines[0] + lines[1]
        cut = (len(joined) + 1) // 2
        lines = [joined[:cut], joined[cut:]]
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and d.textlength(last + "…", font=f) > width:
            last = last[:-1]
        lines[-1] = last + "…"
    return lines


def ip_image(ip_id: str, glyph: str, main: str, size: int) -> Image.Image:
    p = ROOT / "assets" / "ip" / "full" / f"{ip_id}.png"
    if p.exists():
        im = Image.open(p).convert("RGBA")
        im.thumbnail((size, size))
        return im
    # placeholder: the glyph in ink on a softly tinted disc (same as the web token)
    scale = 3
    im = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r, g, b = _hex(main)
    mr, mg, mb = _hex(MIST)
    tint = tuple(round(c * 0.16 + m * 0.84) for c, m in zip((r, g, b), (mr, mg, mb), strict=True))
    d.ellipse((0, 0, size * scale - 1, size * scale - 1), fill=(*tint, 255))
    ch = glyph[:1]
    f = font(int(size * 0.42) * scale, "Bold")
    x0, y0, x1, y1 = d.textbbox((0, 0), ch, font=f)
    d.text(((size * scale - (x1 - x0)) / 2 - x0, (size * scale - (y1 - y0)) / 2 - y0), ch, font=f, fill=INK)
    return im.resize((size, size), Image.LANCZOS)


def _compass(d: ImageDraw.ImageDraw, x: int, y: int, r: int) -> None:
    """The product mark: a circle with a compass needle."""
    d.ellipse((x - r, y - r, x + r, y + r), outline=INK, width=max(2, r // 6))
    k = r * 0.55
    d.polygon(
        [(x + k, y - k), (x + k * 0.25, y + k * 0.25), (x - k, y + k), (x - k * 0.25, y - k * 0.25)], fill=INK
    )


def _qr(url: str, size: int) -> Image.Image | None:
    try:
        import qrcode
    except ImportError:  # pragma: no cover
        return None
    q = qrcode.QRCode(border=1, box_size=10)
    q.add_data(url)
    q.make(fit=True)
    return q.make_image(fill_color=INK, back_color="white").convert("RGB").resize((size, size), Image.NEAREST)


def render_poster(result: dict, repo_url: str | None = None) -> bytes:
    """``result`` is :func:`careercompass.graph.session.result_payload` output. Quiet layout: white page,
    one portrait, large type, hairlines; the track colour appears only as a small dot."""
    role, ip = result["role"], result["ip"]
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    # brand
    _compass(d, 96, 112, 22)
    d.text((132, 88), "职向", font=font(40, "Bold"), fill=INK)
    tw = d.textlength("你的方向", font=font(32))
    d.text((W - 80 - tw, 92), "你的方向", font=font(32), fill=MUTED)
    # portrait
    name_font = font(80, "Bold")
    name_lines = _wrap(d, role["name"], name_font, W - 160, max_lines=2)
    size = 340 if len(name_lines) == 1 else 260  # a two-line name takes the portrait's space
    art = ip_image(ip["id"], ip.get("glyph", ip["name"][:1]), ip["main_color"], size)
    im.paste(art, ((W - art.width) // 2, 220), art)
    y = 220 + size + 50
    for line in name_lines:
        _center(d, y, line, name_font, INK)
        y += 104
    y += 30
    # track dot + track name · IP name
    tag = f"{role['track_name']}  ·  {ip['name']}"
    tf = font(34)
    tw = d.textlength(tag, font=tf)
    x0 = (W - tw - 30) / 2
    d.ellipse((x0, y + 15, x0 + 16, y + 31), fill=role["track_color"])
    d.text((x0 + 30, y), tag, font=tf, fill=MUTED)
    y += 64
    _center(d, y, f"「{ip['catchphrase']}」", font(36), MUTED)
    # stats
    y += 86
    d.line((120, y, W - 120, y), fill=LINE, width=2)
    stats = [
        (f"{result['fit_percent']}%", "契合度"),
        (result["gene_code"], "风格代码"),
        (result["confidence"].replace("（经追问确定）", ""), "置信度"),
    ]
    col = (W - 240) / 3
    for i, (val, label) in enumerate(stats):
        cx = 120 + col * i + col / 2
        vf = font(58, "Bold")
        d.text((cx - d.textlength(val, font=vf) / 2, y + 36), val, font=vf, fill=INK)
        lf = font(28)
        d.text((cx - d.textlength(label, font=lf) / 2, y + 116), label, font=lf, fill=MUTED)
    y += 180
    d.line((120, y, W - 120, y), fill=LINE, width=2)
    # dimension bars: thin gray track, ink fill from the centre
    y += 56
    bar_w, cx = 260, W // 2
    for dim in result["dimensions"]:
        name, neg, pos = DIMENSION_LABELS[dim["id"]]
        v = float(dim["value"])
        nf = font(30, "Bold") if v < 0 else font(30)
        pf = font(30, "Bold") if v >= 0 else font(30)
        d.text((120, y - 6), neg, font=nf, fill=INK if v < 0 else MUTED)
        tw = d.textlength(pos, font=pf)
        d.text((W - 120 - tw, y - 6), pos, font=pf, fill=INK if v >= 0 else MUTED)
        d.rounded_rectangle((cx - bar_w, y + 12, cx + bar_w, y + 22), radius=5, fill=FILL)
        x2 = cx + int(bar_w * v)
        if abs(x2 - cx) >= 6:
            d.rounded_rectangle((min(cx, x2), y + 12, max(cx, x2), y + 22), radius=5, fill=INK)
        d.line((cx, y + 4, cx, y + 30), fill=LINE, width=2)
        y += 58
    # one-line summary, never running into the footer
    fy = H - 200
    y += 24
    room = max(1, (fy - 70 - y) // 54)
    for line in _wrap(d, result["knowledge"]["summary"], font(34), W - 240, max_lines=min(2, room)):
        _center(d, y, line, font(34), INK)
        y += 54
    # footer
    url = repo_url or poster_repo_url()
    qr = _qr(url, 150) if url else None
    d.line((80, fy - 36, W - 80, fy - 36), fill=LINE, width=2)
    if qr:
        im.paste(qr, (W - 80 - 150, fy - 4))
    d.text((80, fy), "职向 CareerCompass", font=font(40, "Bold"), fill=INK)
    d.text((80, fy + 62), "计算机职业方向测评与规划", font=font(30), fill=MUTED)
    d.text((80, fy + 110), "结果仅供参考，不构成职业建议", font=font(26), fill=MUTED)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()
