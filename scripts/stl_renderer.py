#!/usr/bin/env python3
"""Render unique, product-specific multi-angle studio WebP visuals for every 3D print SKU, bundle, and digital STL pack."""

from __future__ import annotations

import json
import os
import struct
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS_PRINTS = ROOT / "assets" / "prints"
PRINTS_BASE = Path.home() / "Documents" / "3-D Printed Items" / "3d_print_shop"
STL_DIRS = [
    PRINTS_BASE / "printer_ready_files" / "phase1_black_pla",
    PRINTS_BASE / "printer_ready_files" / "phase2_week2_upcoming",
]


def _load_font(size: int, mono: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["/System/Library/Fonts/SFNSMono.ttf", "/System/Library/Fonts/Menlo.ttc"]
        if mono
        else ["/System/Library/Fonts/SFNS.ttf", "/System/Library/Fonts/HelveticaNeue.ttc", "/System/Library/Fonts/Supplemental/Arial.ttf"]
    )
    for c in candidates:
        p = Path(c)
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int) -> list[str]:
    lines: list[str] = []
    cur = ""
    for w in text.split():
        cand = f"{cur} {w}".strip()
        box = draw.textbbox((0, 0), cand, font=font)
        if box[2] - box[0] <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def find_stl(sku: str) -> Path | None:
    for d in STL_DIRS:
        p = d / f"{sku}.stl"
        if p.exists():
            return p
    return None


def load_stl_triangles(path: Path) -> np.ndarray:
    data = path.read_bytes()
    n = struct.unpack("<I", data[80:84])[0]
    dt = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    arr = np.frombuffer(data[84 : 84 + n * 50], dtype=dt, count=n)
    return arr["v"].copy()


def _material_style(sku: str, filament: str) -> tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
    """Return (mesh_rgb, bg_rgb, accent_rgb) tailored to the exact filament color so contrast is high."""
    low = f"{sku} {filament}".lower()
    if sku.startswith("WHT-") or "white" in low:
        return (236, 240, 246), (34, 42, 56), (96, 165, 250)
    if sku.startswith("CLR-") or "clear" in low or "frosted" in low:
        return (188, 218, 238), (24, 34, 50), (56, 189, 248)
    if sku.startswith("DUO-") or "dual" in low or "gold" in low:
        return (194, 152, 82), (28, 33, 45), (251, 191, 36)
    if sku.startswith("CF-") or "carbon" in low or "612" in low:
        return (66, 73, 82), (235, 239, 245), (37, 99, 235)
    # Matte Black PLA
    return (44, 48, 56), (241, 244, 248), (29, 78, 216)


def render_stl_view(
    tris: np.ndarray,
    azim_deg: float,
    elev_deg: float,
    mesh_rgb: tuple[int, int, int],
    bg_rgb: tuple[int, int, int],
    *,
    w: int = 560,
    h: int = 430,
    zoom: float = 0.78,
    drop_shadow: bool = True,
    header_label: str = "",
) -> Image.Image:
    pts = tris.reshape(-1, 3)
    center = (pts.min(axis=0) + pts.max(axis=0)) * 0.5
    extent = max(float(np.max(pts.max(axis=0) - pts.min(axis=0))), 1e-6)
    pts = (pts - center) / extent

    az = np.radians(azim_deg)
    el = np.radians(elev_deg)
    Rz = np.array([[np.cos(az), -np.sin(az), 0], [np.sin(az), np.cos(az), 0], [0, 0, 1]], dtype=np.float32)
    Rx = np.array([[1, 0, 0], [0, np.cos(el), -np.sin(el)], [0, np.sin(el), np.cos(el)]], dtype=np.float32)
    R = Rx @ Rz
    p = (pts @ R.T).reshape(-1, 3, 3)

    e1 = p[:, 1] - p[:, 0]
    e2 = p[:, 2] - p[:, 0]
    norm = np.cross(e1, e2)
    nlen = np.linalg.norm(norm, axis=1, keepdims=True)
    norm = norm / np.maximum(nlen, 1e-9)

    key = np.array([0.52, -0.62, 0.74], dtype=np.float32)
    key /= np.linalg.norm(key)
    fill = np.array([-0.58, -0.25, 0.42], dtype=np.float32)
    fill /= np.linalg.norm(fill)
    rim = np.array([0.08, 0.78, -0.25], dtype=np.float32)
    rim /= np.linalg.norm(rim)

    d1 = np.abs(norm @ key)
    d2 = np.abs(norm @ fill)
    d3 = np.maximum(0.0, norm @ rim)
    lum = np.clip(0.24 + 0.58 * d1 + 0.22 * d2 + 0.18 * d3, 0.16, 1.18)

    depth = p[:, :, 1].mean(axis=1)
    order = np.argsort(-depth)
    p = p[order]
    lum = lum[order]

    xs = p[:, :, 0]
    ys = -p[:, :, 2]
    minx, maxx = float(xs.min()), float(xs.max())
    miny, maxy = float(ys.min()), float(ys.max())
    span = max(maxx - minx, maxy - miny, 1e-6)
    scale = min(w * zoom, h * zoom) / span
    cx = (minx + maxx) * 0.5
    cy = (miny + maxy) * 0.5
    sx = (xs - cx) * scale + w * 0.5
    sy = (ys - cy) * scale + (h * 0.52 if header_label else h * 0.50)

    dark_bg = sum(bg_rgb) < 380
    bg = Image.new("RGB", (w, h), bg_rgb)
    draw = ImageDraw.Draw(bg, "RGBA")

    if drop_shadow:
        y_bottom = float(sy.max())
        sh_w = min(w * 0.62, max(100.0, float(sx.max() - sx.min()) * 0.85))
        sh_alpha = 72 if dark_bg else 34
        draw.ellipse(
            [w * 0.5 - sh_w * 0.5, min(h - 14, y_bottom - 12), w * 0.5 + sh_w * 0.5, min(h - 3, y_bottom + 14)],
            fill=(8, 12, 22, sh_alpha),
        )

    r0, g0, b0 = mesh_rgb
    spec_boost = 28 if not dark_bg else 16
    for tri_x, tri_y, lv in zip(sx.tolist(), sy.tolist(), lum.tolist()):
        cr = max(0, min(255, int(r0 * lv + spec_boost * max(0.0, lv - 0.82))))
        cg = max(0, min(255, int(g0 * lv + spec_boost * max(0.0, lv - 0.82))))
        cb = max(0, min(255, int(b0 * lv + (spec_boost + 4) * max(0.0, lv - 0.82))))
        poly = [(tri_x[0], tri_y[0]), (tri_x[1], tri_y[1]), (tri_x[2], tri_y[2])]
        draw.polygon(poly, fill=(cr, cg, cb, 255))

    if header_label:
        f_lbl = _load_font(15, mono=True)
        txt_col = (203, 213, 225, 220) if dark_bg else (51, 65, 85, 220)
        draw.text((16, 12), header_label, font=f_lbl, fill=txt_col)
    return bg


def render_sku_spec_card(
    tris: np.ndarray,
    prod: dict[str, Any],
    mesh_rgb: tuple[int, int, int],
    bg_rgb: tuple[int, int, int],
    accent_rgb: tuple[int, int, int],
) -> Image.Image:
    W, H = 640, 480
    card = Image.new("RGB", (W, H), (15, 23, 42))
    draw = ImageDraw.Draw(card)
    draw.rectangle((0, 0, W, 8), fill=accent_rgb)

    preview = render_stl_view(tris, 42, 30, mesh_rgb, bg_rgb, w=320, h=430, zoom=0.82, drop_shadow=True)
    card.paste(preview, (16, 26))

    sku = prod["sku"]
    bbox = prod.get("cad_stats", {}).get("bbox_mm", {})
    dims = f"{bbox.get('x', 0):.0f} x {bbox.get('y', 0):.0f} x {bbox.get('z', 0):.0f} mm" if bbox else "Precision CAD"
    grams = prod.get("slice_metrics", {}).get("filament_grams") or prod.get("cad_stats", {}).get("estimated_filament_g")
    mins = round((prod.get("print_time_seconds") or 0) / 60)

    f_sku = _load_font(15, mono=True)
    f_title = _load_font(22)
    f_k = _load_font(13, mono=True)
    f_v = _load_font(17)

    x0 = 356
    draw.text((x0, 34), f"SKU: {sku}", font=f_sku, fill=(147, 197, 253))
    y = 62
    for line in _wrap(draw, prod["name"], f_title, W - x0 - 20)[:3]:
        draw.text((x0, y), line, font=f_title, fill=(248, 250, 252))
        y += 27

    y += 14
    specs = [
        ("MATERIAL", prod.get("filament", "Black PLA")),
        ("DIMENSIONS", dims),
        ("PART WEIGHT", f"{grams:.1f} g" if grams else "Solid Infill Shell"),
        ("PRINT TIME", f"{mins} min" if mins else "Curated QC Print"),
        ("PRICE", f"${float(prod.get('retail_price', 0)):.2f} USD"),
    ]
    for k, v in specs:
        draw.text((x0, y), k, font=f_k, fill=(148, 163, 184))
        draw.text((x0, y + 16), v[:28], font=f_v, fill=(226, 232, 240))
        y += 48

    draw.text((x0, H - 36), "ForgeLayer Studio · Man Of Tech LLC", font=f_k, fill=(100, 116, 139))
    return card


def _render_single_sku_worker(prod: dict[str, Any]) -> tuple[str, list[str]]:
    sku = prod["sku"]
    ASSETS_PRINTS.mkdir(parents=True, exist_ok=True)
    stl_path = find_stl(sku)

    base_webp = ASSETS_PRINTS / f"{sku}.webp"
    angle2_webp = ASSETS_PRINTS / f"{sku}-angle2.webp"
    front_webp = ASSETS_PRINTS / f"{sku}-front.webp"
    top_webp = ASSETS_PRINTS / f"{sku}-top.webp"
    spec_webp = ASSETS_PRINTS / f"{sku}-spec.webp"

    if stl_path:
        src_mtime = stl_path.stat().st_mtime
        need_any = any(not p.exists() or src_mtime > p.stat().st_mtime for p in (angle2_webp, front_webp, top_webp, spec_webp))
        if need_any:
            tris = load_stl_triangles(stl_path)
            mesh_rgb, bg_rgb, accent_rgb = _material_style(sku, prod.get("filament", ""))
            bbox = prod.get("cad_stats", {}).get("bbox_mm", {})
            dims = f"{bbox.get('x', 0):.0f}x{bbox.get('y', 0):.0f}x{bbox.get('z', 0):.0f}mm" if bbox else ""

            if not angle2_webp.exists() or src_mtime > angle2_webp.stat().st_mtime:
                im = render_stl_view(tris, -136, 24, mesh_rgb, bg_rgb, header_label=f"{sku} · Alternate 3/4 Angle")
                im.save(angle2_webp, "WEBP", quality=82, method=4)
            if not front_webp.exists() or src_mtime > front_webp.stat().st_mtime:
                im = render_stl_view(tris, 0, 5, mesh_rgb, bg_rgb, header_label=f"{sku} · Front Elevation ({dims})")
                im.save(front_webp, "WEBP", quality=82, method=4)
            if not top_webp.exists() or src_mtime > top_webp.stat().st_mtime:
                im = render_stl_view(tris, 18, 72, mesh_rgb, bg_rgb, drop_shadow=False, header_label=f"{sku} · Top Plan View")
                im.save(top_webp, "WEBP", quality=82, method=4)
            if not spec_webp.exists() or src_mtime > spec_webp.stat().st_mtime:
                im = render_sku_spec_card(tris, prod, mesh_rgb, bg_rgb, accent_rgb)
                im.save(spec_webp, "WEBP", quality=82, method=4)

    gallery = [p.relative_to(ROOT).as_posix() for p in (base_webp, angle2_webp, front_webp, top_webp, spec_webp) if p.exists()]
    return sku, gallery


def render_collection_gallery(
    collection_sku: str,
    title: str,
    subtitle: str,
    child_skus: list[str],
    products_by_sku: dict[str, dict[str, Any]],
    *,
    is_digital: bool = False,
) -> list[str]:
    """Generate dedicated per-bundle or per-digital-pack WebP visuals from ONLY its included SKUs (never shared filenames)."""
    ASSETS_PRINTS.mkdir(parents=True, exist_ok=True)
    results: list[str] = []

    valid_skus = [s for s in child_skus if find_stl(s) is not None or (ASSETS_PRINTS / f"{s}.webp").exists()]
    if not valid_skus:
        return results

    # 1. Dedicated Bundle / Pack Hero Collage containing ONLY its child SKUs
    hero_out = ASSETS_PRINTS / f"{collection_sku}-hero.webp"
    if not hero_out.exists():
        W, H = 960, 720
        canvas = Image.new("RGB", (W, H), (15, 23, 42))
        draw = ImageDraw.Draw(canvas)
        accent = (37, 99, 235) if not is_digital else (13, 148, 136)
        draw.rectangle((0, 0, W, 12), fill=accent)

        f_tag = _load_font(18, mono=True)
        f_title = _load_font(30)
        f_sub = _load_font(18)

        badge_text = "INSTANT STL/3MF PACK" if is_digital else "CHRISTMAS GIFT BUNDLE"
        draw.text((36, 30), f"{badge_text}  ·  {collection_sku}", font=f_tag, fill=(147, 197, 253))
        y = 58
        for ln in _wrap(draw, title, f_title, W - 72)[:2]:
            draw.text((36, y), ln, font=f_title, fill=(248, 250, 252))
            y += 38
        draw.text((36, y + 4), subtitle[:86], font=f_sub, fill=(148, 163, 184))

        # Place up to 4 included SKU tiles below header
        tiles = valid_skus[:4]
        cols = 2 if len(tiles) <= 2 else min(4, len(tiles))
        if len(tiles) == 4:
            cols = 2
        rows = (len(tiles) + cols - 1) // cols
        top_y = y + 42
        avail_h = H - top_y - 36
        avail_w = W - 72
        pad = 14
        tw = (avail_w - pad * (cols - 1)) // cols
        th = (avail_h - pad * (rows - 1)) // rows

        for i, csku in enumerate(tiles):
            r_idx, c_idx = divmod(i, cols)
            x0 = 36 + c_idx * (tw + pad)
            y0 = top_y + r_idx * (th + pad)
            img_p = ASSETS_PRINTS / f"{csku}-angle2.webp"
            if not img_p.exists():
                img_p = ASSETS_PRINTS / f"{csku}.webp"
            if img_p.exists():
                with Image.open(img_p) as cim:
                    cimg = cim.convert("RGB")
                    cimg.thumbnail((tw, th - 26), Image.Resampling.LANCZOS)
                    draw.rounded_rectangle((x0, y0, x0 + tw, y0 + th), radius=14, fill=(241, 244, 248))
                    px = x0 + (tw - cimg.width) // 2
                    py = y0 + (th - 26 - cimg.height) // 2
                    canvas.paste(cimg, (px, py))
                    cname = (products_by_sku.get(csku, {}).get("name") or csku)[:34]
                    draw.rounded_rectangle((x0, y0 + th - 28, x0 + tw, y0 + th), radius=0, fill=(17, 24, 39))
                    draw.text((x0 + 10, y0 + th - 23), f"{csku}: {cname}", font=_load_font(12, mono=True), fill=(226, 232, 240))
        canvas.save(hero_out, "WEBP", quality=83, method=4)
    results.append(hero_out.relative_to(ROOT).as_posix())

    # 2. Dedicated individual piece shots saved under this collection's own filename (0 cross-product URL sharing!)
    for idx, csku in enumerate(valid_skus[:6], start=1):
        out_piece = ASSETS_PRINTS / f"{collection_sku}-piece-{idx}.webp"
        if not out_piece.exists():
            src_piece = ASSETS_PRINTS / f"{csku}-angle2.webp"
            if not src_piece.exists():
                src_piece = ASSETS_PRINTS / f"{csku}.webp"
            if src_piece.exists():
                with Image.open(src_piece) as sim:
                    W, H = 640, 480
                    bg = Image.new("RGB", (W, H), (241, 244, 248))
                    copy_im = sim.convert("RGB")
                    copy_im.thumbnail((W - 24, H - 64), Image.Resampling.LANCZOS)
                    bg.paste(copy_im, ((W - copy_im.width) // 2, 16))
                    dr = ImageDraw.Draw(bg)
                    dr.rectangle((0, H - 44, W, H), fill=(15, 23, 42))
                    cname = (products_by_sku.get(csku, {}).get("name") or csku)[:38]
                    role_lbl = "Pack" if is_digital else "Bundle"
                    dr.text((16, H - 30), f"{role_lbl} {idx}/{len(valid_skus[:6])} ({collection_sku}): {csku} · {cname}", font=_load_font(13, mono=True), fill=(248, 250, 252))
                    bg.save(out_piece, "WEBP", quality=82, method=4)
        if out_piece.exists():
            results.append(out_piece.relative_to(ROOT).as_posix())

    return results


def render_priority_rush_gallery() -> list[str]:
    """Generate 3 dedicated visual cards for the SHIP-PRIORITY-XMAS upgrade."""
    ASSETS_PRINTS.mkdir(parents=True, exist_ok=True)
    specs = [
        (
            "SHIP-PRIORITY-XMAS-1.webp",
            "USPS PRIORITY EXPRESS · 2–3 DAY",
            "Christmas Rush Shipping Upgrade",
            "Skip ground queues and move your physical 3D-printed gift box to front-of-line production + Priority Mail.",
            ["Same-day/next-morning print queue priority", "2–3 business day tracked USPS Priority delivery", "Stackable with all physical Matte Black SKUs & bundles"],
            "$9.95 USD Flat Add-On · Man Of Tech LLC",
            (220, 38, 38),
        ),
        (
            "SHIP-PRIORITY-XMAS-2.webp",
            "HOLIDAY CUTOFF PROTECTION",
            "Arrive Before Christmas Eve",
            "Paired with standard physical 3D print checkout through Dec 20 for priority holiday arrival.",
            ["Ships from Los Angeles, CA in protective foam-lined mailers", "Full USPS tracking emailed immediately at label print", "Code XMAS20 (20% off) accepted directly at Stripe Checkout"],
            "buy.stripe.com/4gM5kC9yx4RB6U60Ho9k41y",
            (29, 78, 216),
        ),
        (
            "SHIP-PRIORITY-XMAS-3.webp",
            "CARDS · APPLE PAY · KLARNA · CASH APP",
            "1-Click Stripe Rush Checkout",
            "Instant US shipping upgrade for any single print SKU or multi-pack holiday gift set.",
            ["Automatic US tax calculation included", "Use alongside your individual SKU or bundle order", "Questions? +1 (669) 649-8725 · laynefaler@gmail.com"],
            "MAN OF TECH LLC · FORGELAYER STUDIO",
            (15, 118, 110),
        ),
    ]
    out_paths: list[str] = []
    for fname, badge, title, sub, bullets, foot, accent in specs:
        p = ASSETS_PRINTS / fname
        if not p.exists():
            W, H = 640, 480
            img = Image.new("RGB", (W, H), (15, 23, 42))
            dr = ImageDraw.Draw(img)
            dr.rectangle((0, 0, W, 10), fill=accent)
            dr.rounded_rectangle((28, 30, W - 28, H - 30), radius=20, fill=(22, 33, 58), outline=(51, 65, 85), width=2)
            dr.text((52, 54), badge, font=_load_font(16, mono=True), fill=(147, 197, 253))
            dr.text((52, 84), title, font=_load_font(28), fill=(248, 250, 252))
            y = 128
            for ln in _wrap(dr, sub, _load_font(17), W - 104)[:2]:
                dr.text((52, y), ln, font=_load_font(17), fill=(148, 163, 184))
                y += 24
            y += 14
            for b in bullets:
                dr.text((56, y), f"•  {b[:56]}", font=_load_font(16), fill=(226, 232, 240))
                y += 32
            dr.text((52, H - 66), foot, font=_load_font(15, mono=True), fill=(125, 211, 252))
            img.save(p, "WEBP", quality=82, method=4)
        out_paths.append(p.relative_to(ROOT).as_posix())
    return out_paths


def build_all_print_galleries(products: list[dict[str, Any]]) -> dict[str, list[str]]:
    workers = min(8, max(2, (os.cpu_count() or 4) - 1))
    galleries: dict[str, list[str]] = {}
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for sku, g in ex.map(_render_single_sku_worker, products, chunksize=8):
            galleries[sku] = g
    return galleries


if __name__ == "__main__":
    cat = json.loads((PRINTS_BASE / "catalog" / "products.json").read_text(encoding="utf-8"))
    gmap = build_all_print_galleries(cat["products"])
    print(f"Rendered per-SKU multi-angle galleries for {len(gmap)} SKUs (min={min(len(v) for v in gmap.values())}, max={max(len(v) for v in gmap.values())})")
