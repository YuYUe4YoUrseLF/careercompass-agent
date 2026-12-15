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
BG = "#F5F1EA"
INK = "#1F2937"
MUTED = "#6B7280"
FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-{w}.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-{w}.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJKsc-{w}.otf",
    "/System/Library/Fonts/PingFang.ttc",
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
    # placeholder: soft circle with the first character of the IP name
    scale = 3
    im = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r, g, b = _hex(main)
    d.ellipse(
        (0, 0, size * scale - 1, size * scale - 1),
        fill=(r, g, b, 60),
        outline=(r, g, b, 255),
        width=6 * scale,
    )
    ch = glyph[:1]
    f = font(int(size * 0.45) * scale, "Bold")
    tw = d.textlength(ch, font=f)
    d.text(((size * scale - tw) / 2, size * scale * 0.22), ch, font=f, fill=(r, g, b, 255))
    return im.resize((size, size), Image.LANCZOS)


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
    """``result`` is :func:`careercompass.graph.session.result_payload` output."""
    role, ip = result["role"], result["ip"]
    track = role["track_color"]
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    # banner
    d.rounded_rectangle((60, 60, W - 60, 220), radius=36, fill=track)
    _center(d, 92, "转职成功！", font(78, "Bold"), "white")
    # IP art
    art = ip_image(ip["id"], ip.get("glyph", ip["name"][:1]), ip["main_color"], 470)
    im.paste(art, ((W - art.width) // 2, 255), art)
    y = 755
    _center(d, y, role["name"], font(64, "Bold"), INK)
    y += 96
    tag = f"{role['track_name']}  ·  {ip['name']}"
    _center(d, y, tag, font(34), track)
    y += 64
    _center(d, y, f"「{ip['catchphrase']}」", font(36), MUTED)
    y += 80
    _center(
        d, y, f"职业基因码  {result['gene_code']}    契合度 {result['fit_percent']}%", font(40, "Bold"), INK
    )
    # dimension bars
    y += 85
    bar_w, cx = 300, W // 2
    for dim in result["dimensions"]:
        name, neg, pos = DIMENSION_LABELS[dim["id"]]
        v = float(dim["value"])
        d.text((70, y - 4), neg, font=font(30), fill=MUTED)
        tw = d.textlength(pos, font=font(30))
        d.text((W - 70 - tw, y - 4), pos, font=font(30), fill=MUTED)
        d.rounded_rectangle((cx - bar_w, y + 6, cx + bar_w, y + 30), radius=12, fill="#E5DED3")
        x2 = cx + int(bar_w * v)
        if abs(x2 - cx) >= 6:
            d.rounded_rectangle(
                (min(cx, x2), y + 6, max(cx, x2), y + 30), radius=min(12, abs(x2 - cx) // 2), fill=track
            )
        d.line((cx, y, cx, y + 36), fill=INK, width=3)
        y += 58
    # skills
    y += 14
    f = font(32, "Bold")
    chips = ip["skills"]
    widths = [d.textlength(s, font=f) + 60 for s in chips]
    x = (W - (sum(widths) + 30 * (len(chips) - 1))) / 2
    for s, w in zip(chips, widths, strict=True):
        d.rounded_rectangle((x, y, x + w, y + 64), radius=32, outline=track, width=4, fill="white")
        d.text((x + 30, y + 12), s, font=f, fill=INK)
        x += w + 30
    # one-line verdict
    y += 100
    for line in _wrap(d, result["knowledge"]["summary"], font(34), W - 200):
        _center(d, y, line, font(34), INK)
        y += 52
    # footer
    url = repo_url or poster_repo_url()
    qr = _qr(url, 170) if url else None
    fy = H - 205
    d.line((60, fy - 30, W - 60, fy - 30), fill="#D6CEC2", width=2)
    if qr:
        im.paste(qr, (W - 60 - 170, fy))
    d.text((70, fy + 5), "码途转职所 CareerCompass", font=font(44, "Bold"), fill=INK)
    d.text((70, fy + 72), "计算机专业求职方向测评 Agent", font=font(30), fill=MUTED)
    d.text((70, fy + 122), "结果仅供参考，不构成职业建议", font=font(26), fill=MUTED)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()
