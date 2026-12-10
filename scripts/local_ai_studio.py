#!/usr/bin/env python3
"""Local Apple Silicon (sd-turbo) commercial scene generator & HiDPI compositor.

Runs completely on local hardware (PyTorch MPS + stabilityai/sd-turbo) with zero cloud API cost
or token consumption. Pairs photorealistic generated studio/lifestyle surfaces with exact geometry,
genuine covers, and crisp HiDPI typography for Amazon-style 5+ asset product galleries.
"""

from __future__ import annotations

import gc
import hashlib
import os
import time
from pathlib import Path
from typing import Iterable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS_AI_CACHE = ROOT / "assets" / ".ai_scenes"
ASSETS_AI_CACHE.mkdir(parents=True, exist_ok=True)


def load_font(size: int, *, bold: bool = False, mono: bool = False, unicode_safe: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if mono:
        cands = ["/System/Library/Fonts/SFNSMono.ttf", "/System/Library/Fonts/Menlo.ttc"]
    elif unicode_safe:
        cands = [
            "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/SFNS.ttf",
        ]
    elif bold:
        cands = [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/SFNS.ttf",
            "/System/Library/Fonts/HelveticaNeue.ttc",
        ]
    else:
        cands = [
            "/System/Library/Fonts/SFNS.ttf",
            "/System/Library/Fonts/HelveticaNeue.ttc",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
        ]
    for fp in cands:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except OSError:
                continue
    return ImageFont.load_default()


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_px: int, max_lines: int = 4) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    i = 0
    while i < len(words):
        w = words[i]
        test = f"{cur} {w}".strip()
        box = draw.textbbox((0, 0), test, font=font)
        if (box[2] - box[0]) <= max_px or not cur:
            cur = test
            i += 1
        else:
            lines.append(cur)
            cur = ""
            if len(lines) >= max_lines - 1:
                rem = " ".join(words[i:])
                rbox = draw.textbbox((0, 0), rem, font=font)
                if (rbox[2] - rbox[0]) <= max_px:
                    cur = rem
                    break
                fit = ""
                for j in range(i, len(words)):
                    cand = f"{fit} {words[j]}".strip()
                    cbox = draw.textbbox((0, 0), cand + "...", font=font)
                    if (cbox[2] - cbox[0]) <= max_px or not fit:
                        fit = cand
                    else:
                        break
                cur = (fit + "...") if fit else words[i]
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines[:max_lines]


def pill_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    font: ImageFont.ImageFont,
    bg_rgba: tuple[int, int, int, int],
    fg_rgba: tuple[int, int, int, int] = (255, 255, 255, 255),
    *,
    pad_x: int = 18,
    pad_y: int = 10,
    radius: int = 12,
    align_center: bool = False,
    canvas_size: tuple[int, int] = (1200, 900),
) -> tuple[int, int, int, int]:
    bx = draw.textbbox((0, 0), text, font=font)
    tw, th = bx[2] - bx[0], bx[3] - bx[1]
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    cw, ch = canvas_size
    x0 = (xy[0] - bw // 2) if align_center else xy[0]
    y0 = (xy[1] - bh // 2) if align_center else xy[1]
    x0 = max(18, min(cw - bw - 18, int(x0)))
    y0 = max(18, min(ch - bh - 18, int(y0)))
    draw.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=radius, fill=bg_rgba)
    draw.text((x0 + pad_x - bx[0], y0 + pad_y - bx[1]), text, font=font, fill=fg_rgba)
    return (x0, y0, x0 + bw, y0 + bh)


def deterministic_seed(item_id: str) -> int:
    digest = hashlib.sha256(item_id.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") % (2**31 - 1)


def build_scene_prompt(item: dict) -> str:
    """Select an uncluttered commercial photography tabletop stage tailored to the exact item."""
    div = (item.get("division") or "prints").lower()
    cat = (item.get("category") or "").lower()
    title = (item.get("title") or "").lower()
    fil = (item.get("filament") or "").lower()
    seed = deterministic_seed(item.get("id") or item.get("sku") or title)

    if div == "software":
        stages = [
            "Wide empty brushed dark walnut desk foreground surface, sleek studio daylight from side window, minimal modern monitor stand softly blurred far in upper background, clean commercial product photography table, sharp wood grain",
            "Wide empty matte charcoal anodized metal and oak desk table across lower half of frame, soft teal and cobalt ambient LED rim light blurred behind, modern software engineering studio backdrop",
            "Minimalist sunlit architectural maple office table wide empty foreground, blurred architectural glass office windows and warm bokeh in upper background, commercial SaaS photography stage",
            "Clean matte slate workstation surface across lower half of frame, soft cool studio key light, minimal defocused workspace wall behind, ultra crisp architectural desk stage",
        ]
        return stages[seed % len(stages)]

    if div == "books":
        if "music" in cat or "hymn" in title or "psalm" in title or "worship" in title:
            stages = [
                "Warm acoustic cedar wood studio table wide clean empty surface across bottom half, vintage brass microphone and warm golden acoustic panel lighting softly blurred far in background, commercial album photography",
                "Rich mahogany piano bench and studio tabletop empty foreground surface, warm amber concert light bokeh far in upper background, serene editorial product stage",
            ]
            return stages[seed % len(stages)]
        if "color" in title or "comic" in title or "puzzle" in title or "classroom" in cat:
            stages = [
                "Bright cheerful natural birch tabletop empty wide foreground surface, soft warm sunlight, pastel art classroom shelves softly blurred far in upper background, crisp studio daylight photography",
                "Warm light oak family craft table wide clean empty surface across bottom half, cozy sunlit living room subtly blurred in background, natural commercial photography stage",
            ]
            return stages[seed % len(stages)]
        if "deliverance" in title or "warfare" in title or "prayer" in title:
            stages = [
                "Deep warm walnut reading table wide clean empty leather desk mat in foreground, soft golden reading lamp bokeh in upper background, peaceful sanctuary lighting, editorial book stage",
                "Rich espresso hardwood study desk wide clean empty foreground surface, sunlit stained stone arches far out of focus in background, serene commercial book mockup stage",
            ]
            return stages[seed % len(stages)]
        stages = [
            "Classic warm walnut study table wide clean empty wood foreground surface, soft brass reading lamp glow softly blurred in background, warm sunlight, commercial hardcover book photography stage",
            "Clean cream linen and oak tabletop wide empty surface across bottom half, morning sunlight casting gentle window shadow, minimalist architectural study background out of focus",
            "Luxury warm chestnut timber library desk wide clean foreground surface, softly blurred classic bookshelves and golden lamp glow in far background, editorial photography",
        ]
        return stages[seed % len(stages)]

    # 3D Prints & Bundles tailored by material & room environment
    if "white" in fil:
        stages = [
            "Dark espresso matte slate and charcoal architectural desk tabletop wide clean empty foreground surface, soft warm studio daylight across center, high contrast luxury minimalism",
            "Rich smoked walnut floating shelf wide flat empty foreground across bottom half, dark plaster wall with soft window ray in blurred background, luxury interior photography",
        ]
        return stages[seed % len(stages)]

    if "clear" in fil or "frosted" in fil:
        stages = [
            "Moody obsidian stone countertop wide empty reflective surface across bottom half, warm amber candle bokeh and backlit frost shadows softly blurred in background, studio glass photography",
            "Dark matte smoked concrete studio plinth wide empty tabletop foreground, dramatic warm rim lighting from behind, soft architectural shadows, luxury product showcase",
        ]
        return stages[seed % len(stages)]

    if "pa 612" in fil or "carbon" in fil or "auto" in cat or "engineering" in cat:
        stages = [
            "Heavy duty brushed steel and dark matte slate workshop bench wide clean empty foreground surface, clean industrial toolboard softly blurred far behind, crisp studio key light",
            "Automotive carbon grey anodized worktable wide open flat foreground surface, cool workshop LED overhead light bokeh in upper background, precision engineering studio photography",
        ]
        return stages[seed % len(stages)]

    if "xmas" in title or "holiday" in title or "snow" in title or "holiday" in cat or item.get("isBundle"):
        stages = [
            "Warm cedar hardwood fireplace mantle wide clean empty wooden surface across bottom half, soft golden Christmas fairy lights and pine needles bokeh blurred far behind, festive commercial stage",
            "Luxury dark oak holiday table wide flat unobstructed surface in bottom half, warm blurred golden string lights and fir garland in upper background, cozy commercial product photography",
        ]
        return stages[seed % len(stages)]

    if "kitchen" in cat or "barista" in title or "coffee" in title or "soap" in title or "Bath" in title or "Spice" in title:
        stages = [
            "Bright modern white Carrara quartz kitchen countertop wide empty clean stone foreground across bottom half, subtle sunlit white subway tile softly blurred behind, commercial home photography",
            "Clean warm travertine stone vanity counter wide empty smooth surface across bottom half, soft daylight bathroom mirror bokeh far behind, minimalist luxury home staging",
        ]
        return stages[seed % len(stages)]

    if "planter" in cat or "vase" in title or "pot" in title or "botan" in title:
        stages = [
            "Warm sunlit natural oak console table wide open smooth wooden foreground across bottom half, bright sunlit plaster wall with soft palm leaf shadows far behind, architectural decor stage",
            "Modern travertine stone windowsill table wide empty flat surface across bottom half, bright sunlit window curtain and greenery softly blurred far behind, commercial home photography",
        ]
        return stages[seed % len(stages)]

    if "nasa" in cat or "aerospace" in cat or "planet" in title or "rocket" in title or "saturn" in title:
        stages = [
            "Sleek matte charcoal slate studio desk wide clean open surface across bottom half, deep indigo studio wall glow subtly blurred behind, collector museum display photography",
            "Light anodized aluminum and oak display shelf wide clean foreground surface, dramatic crisp studio side light, minimal architectural collector background",
        ]
        return stages[seed % len(stages)]

    if "gaming" in cat or "rpg" in title or "ctrl" in title or "deck" in title or "fidget" in cat:
        stages = [
            "Modern wide clean walnut gaming desk surface across lower half of frame, subtle cobalt and teal monitor glow blurred far in upper background, clean minimalist battlestation stage",
            "Sleek matte light grey felt and oak tabletop wide empty surface across bottom half, crisp dual-tone studio key lighting, clean minimalist desk setup photography",
        ]
        return stages[seed % len(stages)]

    # Default Desk / Gridfinity / Skadis Architectural stage
    stages = [
        "Smooth fine grain matte walnut desk surface wide open clean foreground across bottom half, subtle daylight from side window, minimal modern monitor softly blurred far behind, studio photography",
        "Light natural birch studio table wide flat empty wooden foreground across bottom half, clean warm sunlit concrete wall far out of focus behind, commercial product stage",
        "Clean light oak architectural worktable wide empty foreground surface across bottom half, soft studio softbox reflection, minimalist modern office wall softly blurred behind",
    ]
    return stages[seed % len(stages)]


def _scene_cache_path(item_id: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in item_id.lower())
    return ASSETS_AI_CACHE / f"{safe}.webp"


def ensure_ai_scenes(items: Iterable[dict], *, force: bool = False) -> dict[str, Path]:
    """Ensure every item ID has a locally generated sd-turbo scene plate on Apple Silicon MPS.

    Returns {item_id: cached_scene_path}. Only invokes PyTorch/MPS if at least one plate is missing.
    """
    ASSETS_AI_CACHE.mkdir(parents=True, exist_ok=True)
    item_list = list(items)
    mapping: dict[str, Path] = {}
    todo: list[tuple[str, Path, str, int]] = []

    for item in item_list:
        pid = item.get("id") or item.get("sku") or "item"
        out = _scene_cache_path(pid)
        mapping[pid] = out
        if force or not out.exists() or out.stat().st_size < 2500:
            todo.append((pid, out, build_scene_prompt(item), deterministic_seed(pid)))

    if not todo:
        return mapping

    import torch  # noqa: PLC0415
    from diffusers import AutoPipelineForText2Image  # noqa: PLC0415

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    dtype = torch.bfloat16 if device == "mps" else torch.float32
    print(f"Generating {len(todo)} local sd-turbo studio scenes on {device} ({dtype})...", flush=True)

    try:
        pipe = AutoPipelineForText2Image.from_pretrained(
            "stabilityai/sd-turbo",
            dtype=dtype,
            variant="fp16" if dtype == torch.bfloat16 else None,
            use_safetensors=True,
            local_files_only=True,
        )
    except Exception:
        pipe = AutoPipelineForText2Image.from_pretrained(
            "stabilityai/sd-turbo",
            dtype=dtype,
            variant="fp16" if dtype == torch.bfloat16 else None,
            use_safetensors=True,
        )
    pipe.to(device)
    if device == "mps":
        pipe.enable_attention_slicing()
    pipe.set_progress_bar_config(disable=True)

    t_start = time.time()
    for idx, (pid, out, prompt, seed) in enumerate(todo, start=1):
        gen = torch.Generator(device=device).manual_seed(seed)
        img = pipe(
            prompt=prompt,
            num_inference_steps=3,
            guidance_scale=0.0,
            width=576,
            height=432,
            generator=gen,
        ).images[0]
        if device == "mps":
            torch.mps.synchronize()
        tmp = out.with_suffix(".tmp.webp")
        img.save(tmp, "WEBP", quality=88)
        tmp.replace(out)
        if idx % 25 == 0 or idx == len(todo):
            rate = idx / max(time.time() - t_start, 0.1)
            eta_s = (len(todo) - idx) / max(rate, 0.05)
            print(f"  [local-ai {idx}/{len(todo)}] {pid} ({rate:.2f} img/s, ETA ~{eta_s/60:.1f}m)", flush=True)

    del pipe
    gc.collect()
    if device == "mps":
        torch.mps.empty_cache()
    return mapping


def get_scene_image(item: dict) -> Image.Image:
    """Load the cached local AI scene image (or generate on-demand if missing)."""
    pid = item.get("id") or item.get("sku") or "item"
    p = _scene_cache_path(pid)
    if not p.exists() or p.stat().st_size < 2500:
        ensure_ai_scenes([item])
    with Image.open(p) as im:
        return im.convert("RGB")


def composite_grounded(
    bg_photo: Image.Image,
    cutout_rgba: Image.Image,
    bbox: tuple[int, int, int, int] | None = None,
    *,
    W: int = 1200,
    H: int = 900,
    ground_y: int = 728,
    scale_w: float = 0.56,
    scale_h: float = 0.52,
    shadow_strength: float = 0.56,
    x_offset: int = 0,
) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Place an RGBA product cleanly onto a surface with contour-traced directional + AO shadows."""
    base = bg_photo.convert("RGB").resize((W, H), Image.Resampling.LANCZOS).convert("RGBA")
    work = cutout_rgba.crop(bbox) if bbox else cutout_rgba.crop(cutout_rgba.getbbox() or (0, 0, *cutout_rgba.size))
    cw, ch = work.size
    ratio = min((W * scale_w) / max(cw, 1), (H * scale_h) / max(ch, 1))
    nw, nh = max(1, int(cw * ratio)), max(1, int(ch * ratio))
    obj_rs = work.resize((nw, nh), Image.Resampling.LANCZOS)

    px = (W - nw) // 2 + x_offset
    py = ground_y - nh

    a_arr = np.asarray(obj_rs.getchannel("A"))
    col_has = (a_arr > 40).any(axis=0)
    ys_idx = np.arange(nh)[:, None]
    bot_per_col = np.where(a_arr > 40, ys_idx, -1).max(axis=0)

    sh_img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh_dr = ImageDraw.Draw(sh_img, "RGBA")
    ao_img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ao_dr = ImageDraw.Draw(ao_img, "RGBA")

    cols = np.where(col_has)[0]
    for step_x in cols[::2]:
        yb = int(py + bot_per_col[step_x])
        gx = int(px + step_x)
        sh_dr.ellipse((gx - 10, yb - 6, gx + 36, yb + 22), fill=(8, 12, 20, int(26 * shadow_strength)))
        ao_dr.ellipse((gx - 4, yb - 4, gx + 6, yb + 5), fill=(6, 9, 14, int(52 * shadow_strength)))

    sh_img = sh_img.filter(ImageFilter.GaussianBlur(radius=14))
    ao_img = ao_img.filter(ImageFilter.GaussianBlur(radius=4))

    out = Image.alpha_composite(base, sh_img)
    out = Image.alpha_composite(out, ao_img)
    out.paste(obj_rs, (px, py), obj_rs)
    return out.convert("RGB"), (px, py, px + nw, py + nh)


def render_book_3d_scene(
    item: dict,
    cover_img: Image.Image,
    out_path: Path,
    *,
    is_audio_album: bool = False,
) -> str | None:
    """Render realistic 3D hardcover / sleeve showcase resting on the item's local AI scene."""
    bg = get_scene_image(item)
    W, H = 1200, 900
    cov = cover_img.convert("RGB")
    target_h = 510 if is_audio_album else 540
    target_w = 510 if is_audio_album else max(340, min(420, int(target_h * cov.width / max(cov.height, 1))))
    cov = cov.resize((target_w, target_h), Image.Resampling.LANCZOS)

    spine_w = 24 if is_audio_album else 38
    page_w = 14 if is_audio_album else 26
    pad_l, pad_t = 24, 24
    cw_tot = pad_l + spine_w + target_w + page_w + 24
    ch_tot = pad_t + target_h + 24

    obj = Image.new("RGBA", (cw_tot, ch_tot), (0, 0, 0, 0))
    dr = ImageDraw.Draw(obj, "RGBA")

    # Left sampled spine color from cover left edge
    edge_px = np.asarray(cov)[:, :6, :].mean(axis=(0, 1)).astype(int)
    sp_col = (max(12, int(edge_px[0] * 0.65)), max(12, int(edge_px[1] * 0.65)), max(12, int(edge_px[2] * 0.65)), 255)
    dr.polygon(
        [
            (pad_l, pad_t + 16),
            (pad_l + spine_w, pad_t),
            (pad_l + spine_w, pad_t + target_h),
            (pad_l, pad_t + target_h - 10),
        ],
        fill=sp_col,
    )
    # Right side cream paper block or jewel sleeve edge
    if not is_audio_album:
        dr.polygon(
            [
                (pad_l + spine_w + target_w - 2, pad_t + 8),
                (pad_l + spine_w + target_w + page_w, pad_t + 20),
                (pad_l + spine_w + target_w + page_w, pad_t + target_h - 14),
                (pad_l + spine_w + target_w - 2, pad_t + target_h - 2),
            ],
            fill=(241, 236, 224, 255),
        )
        for ly in range(pad_t + 16, pad_t + target_h - 14, 7):
            dr.line((pad_l + spine_w + target_w, ly, pad_l + spine_w + target_w + page_w - 2, ly + 4), fill=(214, 206, 189, 255), width=1)

    cov_rgba = cov.convert("RGBA")
    obj.paste(cov_rgba, (pad_l + spine_w, pad_t))
    # Subtle hardcover hinge crease + highlight sheen
    dr.line((pad_l + spine_w + 5, pad_t + 2, pad_l + spine_w + 5, pad_t + target_h - 2), fill=(0, 0, 0, 58), width=3)
    dr.line((pad_l + spine_w + 8, pad_t + 2, pad_l + spine_w + 8, pad_t + target_h - 2), fill=(255, 255, 255, 45), width=2)
    dr.rectangle((pad_l + spine_w, pad_t, pad_l + spine_w + target_w, pad_t + target_h), outline=(15, 23, 42, 70), width=2)

    comp, _ = composite_grounded(bg, obj, ground_y=770, scale_w=0.48, scale_h=0.68, shadow_strength=0.65)
    dr_c = ImageDraw.Draw(comp, "RGBA")
    badge = f"{item.get('platform', 'Digital Edition').upper()} · {item.get('languageLabel', 'Global').upper()}"[:42]
    pill_text(dr_c, (32, 32), badge, load_font(16, bold=True, mono=True), (15, 23, 42, 215))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    comp.save(out_path, "WEBP", quality=86, method=4)
    return out_path.relative_to(ROOT).as_posix()


def render_software_device_scene(
    item: dict,
    screen_img: Image.Image,
    out_path: Path,
) -> str | None:
    """Render a sleek dark studio display / laptop mockup on the product's local AI workspace scene."""
    bg = get_scene_image(item)
    W, H = 1200, 900
    sw_w, sw_h = 740, 440
    screen = screen_img.convert("RGB").resize((sw_w, sw_h), Image.Resampling.LANCZOS)

    bezel = 16
    mw = sw_w + bezel * 2
    mh = sw_h + bezel * 2 + 56
    dev = Image.new("RGBA", (mw, mh), (0, 0, 0, 0))
    dr = ImageDraw.Draw(dev, "RGBA")
    # Display frame + subtle stand neck & aluminum base
    dr.rounded_rectangle((mw // 2 - 48, sw_h + bezel * 2 - 4, mw // 2 + 48, mh - 14), radius=6, fill=(71, 85, 105, 255))
    dr.rounded_rectangle((mw // 2 - 140, mh - 20, mw // 2 + 140, mh - 4), radius=8, fill=(148, 163, 184, 255))
    dr.rounded_rectangle((0, 0, mw, sw_h + bezel * 2), radius=18, fill=(15, 23, 42, 255), outline=(71, 85, 105, 255), width=2)
    dev.paste(screen.convert("RGBA"), (bezel, bezel))
    # Subtle glass glint top-left corner
    dr.polygon([(bezel, bezel), (bezel + 220, bezel), (bezel, bezel + 140)], fill=(255, 255, 255, 18))

    comp, _ = composite_grounded(bg, dev, ground_y=775, scale_w=0.68, scale_h=0.62, shadow_strength=0.62)
    dr_c = ImageDraw.Draw(comp, "RGBA")
    plat = (item.get("platforms") or ["Cross-Platform"])[0]
    pill_text(dr_c, (32, 32), f"{item['title'][:28]} · {plat}".upper(), load_font(16, bold=True, mono=True), (15, 23, 42, 220))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    comp.save(out_path, "WEBP", quality=86, method=4)
    return out_path.relative_to(ROOT).as_posix()
