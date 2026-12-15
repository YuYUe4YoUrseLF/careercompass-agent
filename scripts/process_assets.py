"""IP art pipeline (AGENTS.md B10.5).

* ``python scripts/process_assets.py prompts``   write assets/ip/PROMPTS.md (one image prompt per character)
* ``python scripts/process_assets.py process``   raw/<id>.png -> full/<id>.png (1024, transparent) + avatar/<id>.png (256)
                                                 and placeholder/<id>.svg for every character without art

Background removal uses ``rembg`` when installed (``uv pip install -e ".[assets]"``); otherwise a
colour-key fallback removes the plain #F5F1EA studio background the prompts ask for.
"""

from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from careerquest.kb.loader import default_kb  # noqa: E402

IP_DIR = ROOT / "assets" / "ip"
FULL, AVATAR, MAX_BYTES = 1024, 256, 400 * 1024
NEGATIVE = "text, letters, logo, watermark, realistic human, extra limbs, blurry, low quality, existing franchise character"
BG = (0xF5, 0xF1, 0xEA)


def write_prompts(out: Path = IP_DIR / "PROMPTS.md") -> Path:
    kb = default_kb()
    lines = [
        "# IP 生图 Prompt（AGENTS.md B10）",
        "",
        "风格：3D Q 版潮玩手办风，纯色背景 #F5F1EA，1:1。负向提示：",
        "",
        f"```text\n{NEGATIVE}\n```",
        "",
        "**保持一致的做法：** 先生成 `ping`（NPC），选定一张后把它作为之后每个角色的风格参考图；"
        "模型支持固定种子时使用同一个种子。每个角色生成 4 张候选，挑一张保存为 `assets/ip/raw/<id>.png`，"
        "然后运行 `python scripts/process_assets.py process`。",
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


def _remove_background(im: Image.Image) -> Image.Image:
    try:
        from rembg import remove  # type: ignore[import-not-found]

        return Image.open(io.BytesIO(remove(_png_bytes(im)))).convert("RGBA")
    except ImportError:
        pass
    # colour-key fallback, vectorised with Pillow: distance from the studio background becomes alpha
    rgb = im.convert("RGB")
    diff = ImageChops.difference(rgb, Image.new("RGB", rgb.size, BG)).convert("L")
    alpha = diff.point(lambda v: 0 if v < 10 else 255 if v > 22 else (v - 10) * 21)
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return out


def _png_bytes(im: Image.Image) -> bytes:
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _fit(im: Image.Image, size: int, fill: float = 0.86) -> Image.Image:
    bbox = im.getchannel("A").getbbox() or (0, 0, *im.size)
    im = im.crop(bbox)
    scale = fill * size / max(im.size)
    im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(im, ((size - im.width) // 2, (size - im.height) // 2), im)
    return canvas


def _save_small(im: Image.Image, path: Path) -> None:
    im.save(path, format="PNG")
    if path.stat().st_size > MAX_BYTES:  # quantise to a palette while keeping alpha
        im.quantize(colors=256, method=Image.Quantize.FASTOCTREE).save(path, format="PNG")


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
            im = _remove_background(Image.open(raw))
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
    ap.add_argument("command", choices=["prompts", "process"])
    a = ap.parse_args()
    if a.command == "prompts":
        print(f"wrote {write_prompts().relative_to(ROOT)}")
    else:
        st = process()
        art = sorted(k for k, v in st.items() if v == "art")
        ph = sorted(k for k, v in st.items() if v == "placeholder")
        print(f"processed art: {len(art)} {art}")
        print(f"placeholders only: {len(ph)} {ph}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
