"""IP art pipeline (AGENTS.md B10.5).

* ``python scripts/process_assets.py prompts``   write assets/ip/PROMPTS.md (one image prompt per character)
* ``python scripts/process_assets.py process``   raw/<id>.png -> full/<id>.png (1024, transparent) + avatar/<id>.png (256)
                                                 and placeholder/<id>.svg for every character without art

Background removal uses ``rembg`` when installed (``uv pip install -e ".[assets]"``); otherwise a
colour-key fallback removes the plain #F5F5F7 studio background the prompts ask for.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from careercompass.kb.loader import default_kb  # noqa: E402

IP_DIR = ROOT / "assets" / "ip"
FULL, AVATAR, MAX_BYTES = 1024, 256, 400 * 1024
NEGATIVE = "text, letters, logo, watermark, realistic human, extra limbs, blurry, low quality, existing franchise character"
BG = (0xF5, 0xF5, 0xF7)


def write_prompts(out: Path = IP_DIR / "PROMPTS.md") -> Path:
    kb = default_kb()
    lines = [
        "# IP 生图 Prompt（AGENTS.md B10）",
        "",
        "风格：简约高级的 3D 角色形象（哑光材质、柔和配色、产品摄影式布光），纯色浅灰背景 #F5F5F7，1:1。负向提示：",
        "",
        f"```text\n{NEGATIVE}\n```",
        "",
        "**保持一致的做法：** 先生成 `ping`（NPC），选定一张后把它作为之后每个角色的风格参考图；"
        "模型支持固定种子时统一使用种子 `20261215`。每个角色生成 4 张候选，挑一张保存为 `assets/ip/raw/<id>.png`，"
        "然后运行 `python scripts/process_assets.py process`。",
        "",
        "**原图要求：** 边长不小于 1024 像素；背景是纯色浅灰 #F5F5F7，没有地面、没有投影（投影会被当成角色的一部分，"
        "导致缩放和对齐出错）；角色完整，不被画面边缘裁切。已经去好背景的透明 PNG 也可以直接放入 `raw/`。",
        "",
        "**挑选标准（B10.2）：** 约 2.5 头身、大眼睛、表情友好自信；主色和点缀色与设定一致；"
        "道具清楚可辨；没有文字、Logo 或与已有作品相似的造型。",
        "",
        "美术资产由 AI 生成并经人工筛选，许可见 `assets/ip/LICENSE.md`。",
        "",
    ]
    order = ["ping"] + [kb.roles[r].ip for r in kb.role_order]
    for iid in order:
        ip = kb.ips[iid]
        who = "NPC" if ip.role is None else kb.roles[ip.role].name
        lines += [f"## `{ip.id}` · {ip.name}（{who}）", "", f"```text\n{ip.image_prompt()}\n```", ""]
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def write_batch(out: Path) -> None:
    kb = default_kb()
    ids = ["ping", *(kb.roles[role].ip for role in kb.role_order)]
    with out.open("w", encoding="utf-8") as stream:
        for ip_id in ids:
            ip = kb.ips[ip_id]
            job = {
                "id": ip_id,
                "role": ip.role,
                "prompt": ip.image_prompt(),
                "negative_prompt": NEGATIVE,
                "output": f"assets/ip/raw/{ip_id}.png",
                "style_reference": None if ip_id == "ping" else "assets/ip/raw/ping.png",
                "width": 1024,
                "height": 1024,
            }
            stream.write(json.dumps(job, ensure_ascii=False) + "\n")


def _has_own_alpha(im: Image.Image) -> bool:
    """True when the raw image already has a transparent background (most border pixels transparent)."""
    if "A" not in im.getbands() and not (im.mode == "P" and "transparency" in im.info):
        return False
    a = im.convert("RGBA").getchannel("A")
    w, h = a.size
    border = [a.getpixel((x, y)) for x in range(0, w, max(1, w // 64)) for y in (0, h - 1)]
    border += [a.getpixel((x, y)) for y in range(0, h, max(1, h // 64)) for x in (0, w - 1)]
    return sum(v < 16 for v in border) >= 0.9 * len(border)


def _color_key(im: Image.Image, lo: int = 10, hi: int = 22) -> Image.Image:
    """Remove the plain studio background by flood-filling from the image border.

    Only background-coloured pixels *connected to the border* become transparent, so a pale colour inside
    the character (e.g. a cream accent) survives. Distance is the largest per-channel difference, which is
    equally sensitive to every hue.
    """
    rgb = im.convert("RGB")
    d = ImageChops.difference(rgb, Image.new("RGB", rgb.size, BG)).split()
    dist = ImageChops.lighter(ImageChops.lighter(d[0], d[1]), d[2])
    mask = dist.point(lambda v: 128 if v <= hi else 0)  # 128 = background candidate
    w, h = mask.size
    px = mask.load()
    seeds = [(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(h) for x in (0, w - 1)]
    for xy in seeds:
        if px[xy] == 128:
            ImageDraw.floodfill(mask, xy, 255, thresh=0)
    background = mask.point(lambda v: 255 if v == 255 else 0)
    ramp = dist.point(lambda v: 0 if v < lo else 255 if v > hi else (v - lo) * 255 // (hi - lo))
    alpha = Image.composite(ramp, Image.new("L", rgb.size, 255), background)
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    removed = sum(alpha.histogram()[:16]) / (alpha.width * alpha.height)
    if removed < 0.15:
        print(
            f"[warn] colour key removed only {100 * removed:.0f}% of the image; is the background really "
            f"plain #{BG[0]:02X}{BG[1]:02X}{BG[2]:02X}? Check the result or install rembg",
            file=sys.stderr,
        )
    return out


def _remove_background(im: Image.Image, name: str = "") -> Image.Image:
    if _has_own_alpha(im):
        return im.convert("RGBA")
    try:
        from rembg import remove  # type: ignore[import-not-found]
    except ImportError:
        return _color_key(im)
    try:
        return Image.open(io.BytesIO(remove(_png_bytes(im)))).convert("RGBA")
    except Exception as e:  # a broken model download or a bad image must not stop the whole batch
        print(
            f"[warn] rembg failed on {name or 'image'} ({e}); using the colour-key fallback", file=sys.stderr
        )
        return _color_key(im)


def _png_bytes(im: Image.Image) -> bytes:
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _fit(im: Image.Image, size: int, fill: float = 0.86, foot: float = 0.06) -> Image.Image:
    """Scale the character so its height is ``fill`` of the canvas (width capped too), centred horizontally
    and standing on a common baseline ``foot`` above the bottom edge, so every character lines up."""
    bbox = im.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox() or (0, 0, *im.size)
    im = im.crop(bbox)
    scale = min(fill * size / im.height, fill * size / im.width)
    im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bottom = size - round(foot * size)
    canvas.alpha_composite(im, ((size - im.width) // 2, bottom - im.height))
    return canvas


def _save_small(im: Image.Image, path: Path) -> bool:
    """Save as PNG under MAX_BYTES, quantising with fewer colours if needed. Returns False if still too big."""
    im.save(path, format="PNG")
    for colors in (256, 128, 64, 32):
        if path.stat().st_size <= MAX_BYTES:
            return True
        im.quantize(colors=colors, method=Image.Quantize.FASTOCTREE).save(path, format="PNG")
    ok = path.stat().st_size <= MAX_BYTES
    if not ok:
        print(f"[warn] {path.name} is still {path.stat().st_size // 1024} KB (> 400 KB)", file=sys.stderr)
    return ok


def placeholder_svg(glyph: str, name: str, color: str, role_name: str = "") -> str:
    """Placeholder card: the glyph on a tinted coin, with the character's and the class's names below.

    Text is ink-coloured so it stays readable for pale character colours (WCAG AA on the tint).
    """
    from html import escape

    short = escape(name.split(" · ")[0])
    label = escape(f"{name}（{role_name}）" if role_name else name)
    sub = (
        f'<text x="128" y="300" text-anchor="middle" font-family="PingFang SC, Noto Sans CJK SC, sans-serif" '
        f'font-size="20" fill="#5b5475">{escape(role_name)}</text>'
        if role_name
        else ""
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 320" width="256" height="320" role="img" '
        f'aria-label="{label}"><circle cx="128" cy="124" r="116" fill="{color}" fill-opacity="0.35" '
        f'stroke="#262046" stroke-width="6"/><text x="128" y="124" text-anchor="middle" '
        f'dominant-baseline="central" font-family="ZCOOL KuaiLe, PingFang SC, Noto Sans CJK SC, sans-serif" '
        f'font-size="116" fill="#262046">{escape(glyph)}</text><text x="128" y="272" text-anchor="middle" '
        f'font-family="ZCOOL KuaiLe, PingFang SC, Noto Sans CJK SC, sans-serif" font-size="28" '
        f'fill="#262046">{short}</text>{sub}</svg>\n'
    )


def process(ip_dir: Path = IP_DIR) -> dict[str, str]:
    kb = default_kb()
    status: dict[str, str] = {}
    for sub in ("raw", "full", "avatar", "placeholder"):
        (ip_dir / sub).mkdir(parents=True, exist_ok=True)
    for ip in kb.ips.values():
        raw = ip_dir / "raw" / f"{ip.id}.png"
        if raw.exists():
            im = _remove_background(Image.open(raw), raw.name)
            _save_small(_fit(im, FULL), ip_dir / "full" / f"{ip.id}.png")
            _save_small(_fit(im, AVATAR), ip_dir / "avatar" / f"{ip.id}.png")
            status[ip.id] = "art"
        else:
            status[ip.id] = "placeholder"
        (ip_dir / "placeholder" / f"{ip.id}.svg").write_text(
            placeholder_svg(
                ip.glyph, ip.name, ip.main_color, kb.roles[ip.role].name if ip.role in kb.roles else ""
            ),
            encoding="utf-8",
        )
    return status


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["prompts", "batch", "process"])
    a = ap.parse_args()
    if a.command == "prompts":
        print(f"wrote {write_prompts().relative_to(ROOT)}")
    elif a.command == "batch":
        write_batch(IP_DIR / "batch-prompts.jsonl")
    else:
        st = process()
        art = sorted(k for k, v in st.items() if v == "art")
        ph = sorted(k for k, v in st.items() if v == "placeholder")
        print(f"processed art: {len(art)} {art}")
        print(f"placeholders only: {len(ph)} {ph}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
