#!/usr/bin/env python3
"""Render commercial-grade 6-slide Amazon A+ WebP galleries for every 3D print SKU, bundle, and digital STL pack."""

from __future__ import annotations

import json
import math
import os
import struct
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
import local_ai_studio  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ASSETS_PRINTS = ROOT / "assets" / "prints"
PRINTS_BASE = Path.home() / "Documents" / "3-D Printed Items" / "3d_print_shop"
STL_DIRS = [
    PRINTS_BASE / "printer_ready_files" / "phase1_black_pla",
    PRINTS_BASE / "printer_ready_files" / "phase2_week2_upcoming",
]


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


def compute_normals(tris: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return (face_unit_normals, crease_aware_vertex_normals) with 0.91 crease threshold."""
    flat_v = tris.reshape(-1, 3)
    q = np.round(flat_v * 500.0).astype(np.int64)
    e1 = tris[:, 1] - tris[:, 0]
    e2 = tris[:, 2] - tris[:, 0]
    fn = np.cross(e1, e2)
    fn_unit = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)

    _, inv = np.unique(q, axis=0, return_inverse=True)
    vnorm = np.zeros((inv.max() + 1, 3), dtype=np.float32)
    np.add.at(vnorm, inv, np.repeat(fn, 3, axis=0))
    vnorm = vnorm / np.maximum(np.linalg.norm(vnorm, axis=1, keepdims=True), 1e-9)

    gathered = vnorm[inv].reshape(-1, 3, 3)
    dots = np.einsum("ijk,ik->ij", gathered, fn_unit)
    out_n = np.where((dots > 0.91)[:, :, None], gathered, fn_unit[:, None, :])
    return fn_unit, out_n


def _material_colors(sku: str, filament: str) -> tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
    """Return (mesh_rgb, studio_bg_rgb, accent_rgb) tailored to filament finish."""
    low = f"{sku} {filament}".lower()
    if sku.startswith("WHT-") or "white" in low:
        return (236, 240, 247), (26, 33, 48), (59, 130, 246)
    if sku.startswith("CLR-") or "clear" in low or "frosted" in low:
        return (182, 218, 242), (22, 32, 48), (56, 189, 248)
    if sku.startswith("DUO-") or "dual" in low or "gold" in low:
        return (202, 158, 86), (26, 31, 44), (245, 158, 11)
    if sku.startswith("CF-") or "carbon" in low or "612" in low:
        return (56, 63, 73), (246, 248, 251), (29, 78, 216)
    return (39, 43, 52), (249, 250, 252), (29, 78, 216)


def render_mesh_rgba(
    tris: np.ndarray,
    fn_unit: np.ndarray,
    vnorms: np.ndarray,
    azim_deg: float,
    elev_deg: float,
    base_rgb: tuple[int, int, int],
    *,
    w: int = 1200,
    h: int = 900,
    zoom: float = 0.74,
    warm_tint: tuple[float, float, float] = (1.0, 1.0, 1.0),
    cull_backfaces: bool = True,
) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Supersampled 2x RGBA transparent STL render with Blinn-Phong specular & Fresnel rim lighting."""
    ss = 2
    W, H = w * ss, h * ss
    pts = tris.reshape(-1, 3)
    center = (pts.min(axis=0) + pts.max(axis=0)) * 0.5
    extent = max(float(np.max(pts.max(axis=0) - pts.min(axis=0))), 1e-6)
    pts_n = (pts - center) / extent

    az = math.radians(azim_deg)
    el = math.radians(elev_deg)
    Rz = np.array([[math.cos(az), -math.sin(az), 0], [math.sin(az), math.cos(az), 0], [0, 0, 1]], dtype=np.float32)
    Rx = np.array([[1, 0, 0], [0, math.cos(el), -math.sin(el)], [0, math.sin(el), math.cos(el)]], dtype=np.float32)
    R = Rx @ Rz

    p = (pts_n @ R.T).reshape(-1, 3, 3)
    fn_rot = fn_unit @ R.T
    vn = (vnorms.reshape(-1, 3) @ R.T).reshape(-1, 3, 3).mean(axis=1)
    vn = vn / np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)

    if cull_backfaces:
        vis = fn_rot[:, 1] <= 0.14
        if vis.sum() > len(p) * 0.18:
            p = p[vis]
            vn = vn[vis]

    view_dir = np.array([0.0, -1.0, 0.0], dtype=np.float32)
    key = np.array([0.52, -0.68, 0.72], dtype=np.float32)
    key /= np.linalg.norm(key)
    fill = np.array([-0.64, -0.32, 0.45], dtype=np.float32)
    fill /= np.linalg.norm(fill)
    rim = np.array([0.10, 0.72, 0.60], dtype=np.float32)
    rim /= np.linalg.norm(rim)
    half_k = (key + view_dir)
    half_k /= np.linalg.norm(half_k)

    ndotk = np.maximum(0.0, np.abs(vn @ key))
    ndotf = np.maximum(0.0, np.abs(vn @ fill))
    ndotr = np.maximum(0.0, np.abs(vn @ rim))
    spec = np.power(np.maximum(0.0, np.abs(vn @ half_k)), 30.0) * 0.38
    fresnel = np.power(np.clip(1.0 - np.abs(vn[:, 1]), 0.0, 1.0), 3.0) * 0.14
    z_mean = p[:, :, 2].mean(axis=1)
    ao = np.clip(0.88 + 0.16 * (z_mean + 0.5), 0.76, 1.08)
    lum = np.clip((0.30 + 0.62 * ndotk + 0.24 * ndotf + 0.20 * ndotr) * ao + fresnel, 0.20, 1.24)

    depth = p[:, :, 1].mean(axis=1) * 0.7 + p[:, :, 1].max(axis=1) * 0.3
    order = np.argsort(-depth)
    p = p[order]
    lum = lum[order]
    spec = spec[order]

    xs = p[:, :, 0]
    ys = -p[:, :, 2]
    minx, maxx = float(xs.min()), float(xs.max())
    miny, maxy = float(ys.min()), float(ys.max())
    span = max(maxx - minx, maxy - miny, 1e-6)
    scale = min(W * zoom, H * zoom) / span
    cx, cy = (minx + maxx) * 0.5, (miny + maxy) * 0.5
    sx = (xs - cx) * scale + W * 0.5
    sy = (ys - cy) * scale + H * 0.5

    obj = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(obj, "RGBA")
    r0, g0, b0 = base_rgb
    tr, tg, tb = warm_tint
    for tx, ty, lv, sp in zip(sx.tolist(), sy.tolist(), lum.tolist(), spec.tolist()):
        cr = max(0, min(255, int((r0 * lv + 230 * sp) * tr)))
        cg = max(0, min(255, int((g0 * lv + 235 * sp) * tg)))
        cb = max(0, min(255, int((b0 * lv + 245 * sp) * tb)))
        dr.polygon([(tx[0], ty[0]), (tx[1], ty[1]), (tx[2], ty[2])], fill=(cr, cg, cb, 255))

    down = obj.resize((w, h), Image.Resampling.LANCZOS)
    bbox = down.getbbox() or (w // 4, h // 4, 3 * w // 4, 3 * h // 4)
    return down, bbox


def _studio_backdrop(bg_rgb: tuple[int, int, int], w: int = 1200, h: int = 900) -> Image.Image:
    bg = Image.new("RGB", (w, h), bg_rgb)
    dr = ImageDraw.Draw(bg)
    dark = sum(bg_rgb) < 380
    step = -0.05 if not dark else 0.04
    for y in range(int(h * 0.62), h):
        dy = y - int(h * 0.62)
        c = tuple(max(10, min(255, int(v + dy * step))) for v in bg_rgb)
        dr.line((0, y, w, y), fill=c)
    return bg


def _compute_mesh_metrics(tris: np.ndarray, prod: dict[str, Any]) -> tuple[float, float, float, float, float, int]:
    """Return (xmm, ymm, zmm, vol_cm3, grams, print_mins), computing directly from STL tris when catalog fields lack raw CAD stats."""
    bm = prod.get("cad_stats", {}).get("bbox_mm", {})
    if bm and bm.get("x") and bm.get("y") and bm.get("z"):
        xmm, ymm, zmm = float(bm["x"]), float(bm["y"]), float(bm["z"])
    else:
        mn = tris.reshape(-1, 3).min(axis=0)
        mx = tris.reshape(-1, 3).max(axis=0)
        xmm, ymm, zmm = float(mx[0] - mn[0]), float(mx[1] - mn[1]), float(mx[2] - mn[2])
    vol = float(prod.get("cad_stats", {}).get("signed_volume_cm3") or 0)
    if vol <= 0:
        v0, v1, v2 = tris[:, 0, :], tris[:, 1, :], tris[:, 2, :]
        vol = abs(float(np.sum(np.einsum("ij,ij->i", v0, np.cross(v1, v2))) / 6.0)) / 1000.0
    grams = float(prod.get("slice_metrics", {}).get("filament_grams") or prod.get("cad_stats", {}).get("estimated_filament_g") or 0)
    if grams <= 0:
        grams = max(3.5, vol * 1.24 * 0.42)
    mins = round((prod.get("print_time_seconds") or prod.get("slice_metrics", {}).get("print_time_seconds") or 0) / 60)
    if mins <= 0:
        mins = max(16, round(grams * 2.4))
    return xmm, ymm, zmm, vol, grams, mins


def _render_measurements_card(
    tris: np.ndarray,
    fn_unit: np.ndarray,
    vnorms: np.ndarray,
    prod: dict[str, Any],
    mesh_rgb: tuple[int, int, int],
) -> Image.Image:
    W, H = 1200, 900
    card = Image.new("RGB", (W, H), (244, 247, 251))
    dr = ImageDraw.Draw(card, "RGBA")
    for gx in range(40, W, 40):
        for gy in range(95, H - 40, 40):
            dr.ellipse((gx - 1, gy - 1, gx + 1, gy + 1), fill=(203, 213, 225, 255))

    sku = prod["sku"]
    dr.rectangle((0, 0, W, 86), fill=(15, 23, 42, 255))
    dr.text((40, 18), f"PRECISION DIMENSIONS & TECHNICAL SPECS  ·  {sku}", font=local_ai_studio.load_font(15, bold=True, mono=True), fill=(96, 165, 250, 255))
    dr.text((40, 44), (prod.get("name") or prod.get("title") or prod["sku"])[:58], font=local_ai_studio.load_font(25, bold=True), fill=(248, 250, 252, 255))

    xmm, ymm, zmm, vol, grams, mins = _compute_mesh_metrics(tris, prod)
    xin, yin, zin = xmm / 25.4, ymm / 25.4, zmm / 25.4

    render_col = (52, 60, 76) if sum(mesh_rgb) > 520 else (42, 48, 60)
    cut_iso, _ = render_mesh_rgba(tris, fn_unit, vnorms, 38, 26, render_col, w=580, h=460, zoom=0.74)
    card.paste(cut_iso, (45, 138), cut_iso)

    cut_front, bf = render_mesh_rgba(tris, fn_unit, vnorms, 0, 2, render_col, w=410, h=250, zoom=0.66)
    card.paste(cut_front, (625, 128), cut_front)
    fx0, fy0, fx1, fy1 = [v + o for v, o in zip(bf, (625, 128, 625, 128))]
    dr.line((fx0, fy1 + 18, fx1, fy1 + 18), fill=(29, 78, 216, 255), width=3)
    dr.line((fx0, fy1 + 8, fx0, fy1 + 28), fill=(29, 78, 216, 255), width=2)
    dr.line((fx1, fy1 + 8, fx1, fy1 + 28), fill=(29, 78, 216, 255), width=2)
    local_ai_studio.pill_text(
        dr, ((fx0 + fx1) // 2, fy1 + 48), f'W: {xmm:.1f} mm ({xin:.2f}")',
        local_ai_studio.load_font(15, bold=True, mono=True), (29, 78, 216, 255), align_center=True,
    )

    dr.line((fx1 + 18, fy0, fx1 + 18, fy1), fill=(15, 118, 110, 255), width=3)
    dr.line((fx1 + 8, fy0, fx1 + 28, fy0), fill=(15, 118, 110, 255), width=2)
    dr.line((fx1 + 8, fy1, fx1 + 28, fy1), fill=(15, 118, 110, 255), width=2)
    local_ai_studio.pill_text(
        dr, (fx1 + 28, (fy0 + fy1) // 2 - 16), f'H: {zmm:.1f}mm ({zin:.2f}")',
        local_ai_studio.load_font(14, bold=True, mono=True), (15, 118, 110, 255),
    )

    cut_top, bt = render_mesh_rgba(tris, fn_unit, vnorms, 0, 88, render_col, w=410, h=250, zoom=0.66)
    card.paste(cut_top, (625, 480), cut_top)
    tx0, ty0, tx1, ty1 = [v + o for v, o in zip(bt, (625, 480, 625, 480))]
    dr.line((tx0, ty1 + 18, tx1, ty1 + 18), fill=(180, 83, 9, 255), width=3)
    dr.line((tx0, ty1 + 8, tx0, ty1 + 28), fill=(180, 83, 9, 255), width=2)
    dr.line((tx1, ty1 + 8, tx1, ty1 + 28), fill=(180, 83, 9, 255), width=2)
    local_ai_studio.pill_text(
        dr, ((tx0 + tx1) // 2, ty1 + 48), f'D: {ymm:.1f} mm ({yin:.2f}")',
        local_ai_studio.load_font(15, bold=True, mono=True), (180, 83, 9, 255), align_center=True,
    )

    dr.rounded_rectangle((40, 676, 600, 856), radius=16, fill=(255, 255, 255, 255), outline=(203, 213, 225, 255), width=2)
    dr.text((62, 698), f'FOOTPRINT: {xmm:.1f} x {ymm:.1f} x {zmm:.1f} mm  ({xin:.2f}" x {yin:.2f}" x {zin:.2f}")', font=local_ai_studio.load_font(15, bold=True), fill=(15, 23, 42, 255))
    dr.text((62, 734), f"WEIGHT: {grams:.1f} g Solid Polymer  ·  VOLUME: {vol:.1f} cm³", font=local_ai_studio.load_font(15), fill=(51, 65, 85, 255))
    dr.text((62, 768), f"TOLERANCE: 0.20mm Layer QC  ·  {mins} min Cycle Time", font=local_ai_studio.load_font(15), fill=(51, 65, 85, 255))
    dr.text((62, 808), "ForgeLayer Studio · Man Of Tech LLC · Watertight 2-Manifold CAD", font=local_ai_studio.load_font(13, mono=True), fill=(100, 116, 139, 255))
    return card


def _render_features_card(
    tris: np.ndarray,
    fn_unit: np.ndarray,
    vnorms: np.ndarray,
    prod: dict[str, Any],
    mesh_rgb: tuple[int, int, int],
) -> Image.Image:
    W, H = 1200, 900
    dark_obj = sum(mesh_rgb) < 420
    bg_col = (248, 250, 252) if dark_obj else (22, 31, 48)
    card_fill = (255, 255, 255, 255) if dark_obj else (30, 41, 59, 255)
    card_out = (203, 213, 225, 255) if dark_obj else (71, 85, 105, 255)
    txt_main = (15, 23, 42, 255) if dark_obj else (248, 250, 252, 255)

    card = Image.new("RGB", (W, H), bg_col)
    dr = ImageDraw.Draw(card, "RGBA")
    dr.rectangle((0, 0, W, 92), fill=(15, 23, 42, 255))
    dr.text((40, 20), f"COMMERCIAL FEATURES & ENGINEERING QUALITY  ·  {prod['sku']}", font=local_ai_studio.load_font(15, bold=True, mono=True), fill=(94, 234, 212, 255))
    dr.text((40, 44), (prod.get("name") or prod.get("title") or prod["sku"])[:58], font=local_ai_studio.load_font(25, bold=True), fill=(248, 250, 252, 255))

    cut_f, bf4 = render_mesh_rgba(tris, fn_unit, vnorms, -134, 24, mesh_rgb, w=680, h=640, zoom=0.72)
    ox, oy = 30, 145
    card.paste(cut_f, (ox, oy), cut_f)
    anchor_x = min(650, max(360, ox + bf4[2] + 8))

    xmm, ymm, zmm, _, grams, _ = _compute_mesh_metrics(tris, prod)
    dims = f"{xmm:.0f} x {ymm:.0f} x {zmm:.0f} mm"
    desc_short = prod.get("short_desc") or prod.get("subtitle") or prod.get("bundle_note") or "Precision architectural hardware"

    feats = [
        ("DESIGN & USE CASE", desc_short, (29, 78, 216, 255)),
        ("ENGINEERED MATERIAL", f"{prod.get('filament', 'Black PLA')} · {grams:.1f}g Heavy Infill Build", (15, 118, 110, 255)),
        ("EXACT FOOTPRINT", f"{dims} · {prod.get('category', 'Hardware')}", (109, 40, 217, 255)),
        ("HAND-INSPECTED QC", "Built to Order in Los Angeles, CA · Ready to Gift", (180, 83, 9, 255)),
    ]
    cy = 152
    for head_t, body_t, acc in feats:
        dr.rounded_rectangle((700, cy, 1152, cy + 144), radius=14, fill=card_fill, outline=card_out, width=2)
        dr.rounded_rectangle((700, cy, 710, cy + 144), radius=4, fill=acc)
        dr.text((730, cy + 18), head_t, font=local_ai_studio.load_font(14, bold=True, mono=True), fill=acc)
        y_b = cy + 44
        for ln in local_ai_studio.wrap_text(dr, body_t, local_ai_studio.load_font(18, bold=True), 396, max_lines=3):
            dr.text((730, y_b), ln, font=local_ai_studio.load_font(18, bold=True), fill=txt_main)
            y_b += 25
        dr.line((anchor_x, cy + 72, 700, cy + 72), fill=acc, width=3)
        dr.ellipse((anchor_x - 8, cy + 64, anchor_x + 8, cy + 80), fill=acc)
        cy += 166
    return card


def _render_promo_card(
    cutout_hero: Image.Image,
    bbox_hero: tuple[int, int, int, int],
    prod: dict[str, Any],
    *,
    has_stripe: bool,
) -> Image.Image:
    W, H = 1200, 900
    sku = prod["sku"]
    card = Image.new("RGB", (W, H), (15, 23, 42))
    dr = ImageDraw.Draw(card, "RGBA")
    accent = (220, 38, 38, 255) if has_stripe else (29, 78, 216, 255)
    dr.rectangle((0, 0, W, 12), fill=accent)
    dr.rounded_rectangle((36, 40, 1164, 860), radius=24, fill=(22, 33, 58, 255), outline=(51, 65, 85, 255), width=2)

    badge = "CHRISTMAS 2026 OFFER  ·  USE CODE: XMAS20 (20% OFF)" if has_stripe else "ARCHITECTURAL SERIES  ·  RESERVE / USE CODE: SAVE15"
    local_ai_studio.pill_text(dr, (72, 72), badge, local_ai_studio.load_font(16, bold=True, mono=True), accent)
    dr.text((72, 132), (prod.get("name") or prod.get("title") or prod["sku"])[:52], font=local_ai_studio.load_font(31, bold=True), fill=(248, 250, 252, 255))

    price = float(prod.get("retail_price") or prod.get("priceUsd") or prod.get("price") or 0)
    if has_stripe and price > 0:
        sale_p = round(price * 0.80, 2)
        dr.text((72, 188), f"${sale_p:.2f} USD with XMAS20", font=local_ai_studio.load_font(30, bold=True), fill=(134, 239, 172, 255))
        dr.text((470, 194), f"List Price: ${price:.2f} USD", font=local_ai_studio.load_font(22), fill=(148, 163, 184, 255))
    else:
        dr.text((72, 188), f"${price:.2f} USD  (Custom Batch / Multi-Pack Save 15%)", font=local_ai_studio.load_font(28, bold=True), fill=(125, 211, 252, 255))

    thumb_bg = _studio_backdrop(_material_colors(sku, prod.get("filament", ""))[1], 420, 380)
    thumb_comp, _ = local_ai_studio.composite_grounded(
        thumb_bg, cutout_hero, bbox_hero, W=420, H=380, ground_y=325, scale_w=0.76, scale_h=0.74, shadow_strength=0.48
    )
    card.paste(thumb_comp, (72, 256))

    note = prod.get("bundle_note") or "Multi-pack saves 10-20% when bundled"
    bullets = [
        f"✓  Value Option: {note}",
        "✓  FREE Standard US Shipping · $9.95 2-3 Day Rush Available" if has_stripe else "✓  Hand-Printed in Small-Batch Precision Runs",
        "✓  Apple Pay · Klarna · Afterpay · Affirm · Cash App · Cards",
        "✓  30-Day Quality Guarantee · Los Angeles, CA Studio",
        f"✓  Product Page: manoftechllc.com/go/{sku.lower()}/",
    ]
    by = 272
    for btxt in bullets:
        for ln in local_ai_studio.wrap_text(dr, btxt, local_ai_studio.load_font(20), 610, max_lines=2):
            dr.text((528, by), ln, font=local_ai_studio.load_font(20), fill=(226, 232, 240, 255))
            by += 32
        by += 18

    foot_bar = "1-CLICK STRIPE CHECKOUT AT MANOFTECHLLC.COM" if has_stripe else "REQUEST QUOTE OR PRE-ORDER AT MANOFTECHLLC.COM"
    dr.rounded_rectangle((72, 742, 1128, 818), radius=14, fill=(15, 118, 110, 255))
    dr.text((104, 769), f"{foot_bar}  ·  MAN OF TECH LLC", font=local_ai_studio.load_font(16, bold=True, mono=True), fill=(255, 255, 255, 255))
    return card


def _render_spec_card(
    tris: np.ndarray,
    fn_unit: np.ndarray,
    vnorms: np.ndarray,
    prod: dict[str, Any],
    mesh_rgb: tuple[int, int, int],
    bg_rgb: tuple[int, int, int],
    accent_rgb: tuple[int, int, int],
) -> Image.Image:
    W, H = 1200, 900
    card = Image.new("RGB", (W, H), (15, 23, 42))
    dr = ImageDraw.Draw(card, "RGBA")
    dr.rectangle((0, 0, W, 12), fill=accent_rgb)

    cut_sp, b_sp = render_mesh_rgba(tris, fn_unit, vnorms, 132, 26, mesh_rgb, w=540, h=720, zoom=0.76)
    sbg = _studio_backdrop(bg_rgb, 540, 740)
    prev, _ = local_ai_studio.composite_grounded(sbg, cut_sp, b_sp, W=540, H=740, ground_y=630, scale_w=0.80, scale_h=0.72, shadow_strength=0.52)
    card.paste(prev, (38, 80))

    sku = prod["sku"]
    xmm, ymm, zmm, _, grams, mins = _compute_mesh_metrics(tris, prod)
    dims = f"{xmm:.1f} x {ymm:.1f} x {zmm:.1f} mm"

    f_sku = local_ai_studio.load_font(18, bold=True, mono=True)
    f_title = local_ai_studio.load_font(32, bold=True)
    f_k = local_ai_studio.load_font(15, bold=True, mono=True)
    f_v = local_ai_studio.load_font(22, bold=True)

    x0 = 620
    dr.text((x0, 76), f"SKU: {sku}  ·  PRODUCTION SPEC SHEET", font=f_sku, fill=(147, 197, 253, 255))
    y = 114
    for line in local_ai_studio.wrap_text(dr, (prod.get("name") or prod.get("title") or prod["sku"]), f_title, W - x0 - 48, max_lines=3):
        dr.text((x0, y), line, font=f_title, fill=(248, 250, 252, 255))
        y += 40

    y += 28
    specs = [
        ("FILAMENT & GRADE", prod.get("filament", "Black PLA")),
        ("DIMENSIONS (L x W x H)", dims),
        ("PART WEIGHT", f"{grams:.1f} g" if grams else "Heavy Structural Infill"),
        ("CYCLE TIME", f"{mins} min High-Precision Profile" if mins else "Curated QC Print"),
        ("RETAIL PRICE", f"${float(prod.get('retail_price') or prod.get('priceUsd') or prod.get('price') or 0):.2f} USD"),
        ("CATEGORY", prod.get("category", "Hardware")),
    ]
    for k, v in specs:
        dr.text((x0, y), k, font=f_k, fill=(148, 163, 184, 255))
        dr.text((x0, y + 22), v[:38], font=f_v, fill=(226, 232, 240, 255))
        y += 82

    dr.text((x0, H - 64), "ForgeLayer Studio · Man Of Tech LLC · Watertight CAD Verified", font=f_k, fill=(100, 116, 139, 255))
    return card


def _render_single_sku_worker(prod: dict[str, Any]) -> tuple[str, list[str]]:
    sku = prod["sku"]
    ASSETS_PRINTS.mkdir(parents=True, exist_ok=True)
    stl_path = find_stl(sku)
    if not stl_path:
        return sku, []

    base_webp = ASSETS_PRINTS / f"{sku}.webp"
    life_webp = ASSETS_PRINTS / f"{sku}-lifestyle.webp"
    meas_webp = ASSETS_PRINTS / f"{sku}-measurements.webp"
    feat_webp = ASSETS_PRINTS / f"{sku}-features.webp"
    promo_webp = ASSETS_PRINTS / f"{sku}-promo.webp"
    spec_webp = ASSETS_PRINTS / f"{sku}-spec.webp"

    # Retire legacy small render filenames so they never stay stale on disk
    for leg in (f"{sku}-angle2.webp", f"{sku}-front.webp", f"{sku}-top.webp"):
        lp = ASSETS_PRINTS / leg
        if lp.exists():
            lp.unlink(missing_ok=True)

    ai_scene_p = local_ai_studio._scene_cache_path(f"print-{sku.lower()}")
    src_mtime = max(
        stl_path.stat().st_mtime,
        ai_scene_p.stat().st_mtime if ai_scene_p.exists() else 0.0,
    )
    all_targets = (base_webp, life_webp, meas_webp, feat_webp, promo_webp, spec_webp)
    need_any = any(not p.exists() or p.stat().st_size < 2000 or src_mtime > p.stat().st_mtime for p in all_targets)

    if need_any:
        tris = load_stl_triangles(stl_path)
        fn_unit, vnorms = compute_normals(tris)
        mesh_rgb, bg_rgb, accent_rgb = _material_colors(sku, prod.get("filament", ""))
        has_stripe = bool(str(prod.get("stripe_payment_link") or prod.get("stripeUrl") or "").startswith("https://buy.stripe.com/"))

        seed = local_ai_studio.deterministic_seed(sku)
        azim_h = 38.0 + ((seed % 11) - 5) * 3.0
        elev_h = 22.0 + ((seed // 11) % 5 - 2) * 1.5
        cut_hero, bbox_hero = render_mesh_rgba(tris, fn_unit, vnorms, azim_h, elev_h, mesh_rgb, w=1200, h=900, zoom=0.76)

        if not base_webp.exists() or base_webp.stat().st_size < 2000 or stl_path.stat().st_mtime > base_webp.stat().st_mtime:
            studio_bg = _studio_backdrop(bg_rgb, 1200, 900)
            s1, _ = local_ai_studio.composite_grounded(studio_bg, cut_hero, bbox_hero, ground_y=710, scale_w=0.64, scale_h=0.58, shadow_strength=0.45)
            dr1 = ImageDraw.Draw(s1, "RGBA")
            local_ai_studio.pill_text(dr1, (26, 26), sku, local_ai_studio.load_font(14, bold=True, mono=True), (226, 232, 240, 230), (30, 41, 59, 255), pad_x=14, pad_y=7, radius=10)
            local_ai_studio.atomic_save_webp(s1, base_webp, quality=86, method=4)

        if not life_webp.exists() or life_webp.stat().st_size < 2000 or src_mtime > life_webp.stat().st_mtime:
            ai_bg = local_ai_studio.get_scene_image({"id": f"print-{sku.lower()}", **prod})
            cut_life, bbox_life = render_mesh_rgba(tris, fn_unit, vnorms, -38, 20, mesh_rgb, w=1200, h=900, zoom=0.74, warm_tint=(1.03, 1.01, 0.98))
            s2, _ = local_ai_studio.composite_grounded(ai_bg, cut_life, bbox_life, ground_y=712, scale_w=0.45, scale_h=0.44, shadow_strength=0.64)
            dr2 = ImageDraw.Draw(s2, "RGBA")
            local_ai_studio.pill_text(dr2, (32, 32), f"{sku} · {prod.get('filament', 'Black PLA').upper()}", local_ai_studio.load_font(16, bold=True, mono=True), (15, 23, 42, 220))
            local_ai_studio.atomic_save_webp(s2, life_webp, quality=86, method=4)

        if not meas_webp.exists() or meas_webp.stat().st_size < 2000 or stl_path.stat().st_mtime > meas_webp.stat().st_mtime:
            local_ai_studio.atomic_save_webp(_render_measurements_card(tris, fn_unit, vnorms, prod, mesh_rgb), meas_webp, quality=86, method=4)

        if not feat_webp.exists() or feat_webp.stat().st_size < 2000 or stl_path.stat().st_mtime > feat_webp.stat().st_mtime:
            local_ai_studio.atomic_save_webp(_render_features_card(tris, fn_unit, vnorms, prod, mesh_rgb), feat_webp, quality=86, method=4)

        if not promo_webp.exists() or promo_webp.stat().st_size < 2000 or stl_path.stat().st_mtime > promo_webp.stat().st_mtime:
            local_ai_studio.atomic_save_webp(_render_promo_card(cut_hero, bbox_hero, prod, has_stripe=has_stripe), promo_webp, quality=86, method=4)

        if not spec_webp.exists() or spec_webp.stat().st_size < 2000 or stl_path.stat().st_mtime > spec_webp.stat().st_mtime:
            local_ai_studio.atomic_save_webp(_render_spec_card(tris, fn_unit, vnorms, prod, mesh_rgb, bg_rgb, accent_rgb), spec_webp, quality=86, method=4)

    gallery = [p.relative_to(ROOT).as_posix() for p in all_targets if p.exists()]
    return sku, gallery


def render_collection_gallery(
    collection_sku: str,
    title: str,
    subtitle: str,
    child_skus: list[str],
    products_by_sku: dict[str, dict[str, Any]],
    *,
    is_digital: bool = False,
    price_usd: float = 0.0,
) -> list[str]:
    """Generate >= 6 unique 1200x900 Amazon-grade visuals per physical bundle or digital STL pack."""
    ASSETS_PRINTS.mkdir(parents=True, exist_ok=True)
    results: list[str] = []
    valid_skus = [s for s in child_skus if find_stl(s) is not None or (ASSETS_PRINTS / f"{s}.webp").exists()]
    if not valid_skus:
        return results

    W, H = 1200, 900
    col_id = f"print-{collection_sku.lower()}"

    # 1. Dedicated Collection Hero Montage (ONLY its child SKUs)
    hero_out = ASSETS_PRINTS / f"{collection_sku}-hero.webp"
    if not hero_out.exists() or hero_out.stat().st_size < 2000:
        canvas = Image.new("RGB", (W, H), (15, 23, 42))
        dr = ImageDraw.Draw(canvas)
        accent = (13, 148, 136) if is_digital else (220, 38, 38)
        dr.rectangle((0, 0, W, 12), fill=accent)
        badge_txt = "INSTANT STL/3MF CREATOR VAULT" if is_digital else "CHRISTMAS GIFT BUNDLE · SAVE UP TO 20%"
        dr.text((44, 34), f"{badge_txt}  ·  {collection_sku}", font=local_ai_studio.load_font(17, bold=True, mono=True), fill=(147, 197, 253))
        y = 66
        for ln in local_ai_studio.wrap_text(dr, title, local_ai_studio.load_font(34, bold=True), W - 88, max_lines=2):
            dr.text((44, y), ln, font=local_ai_studio.load_font(34, bold=True), fill=(248, 250, 252))
            y += 42
        dr.text((44, y + 6), subtitle[:92], font=local_ai_studio.load_font(20), fill=(148, 163, 184))

        tiles = valid_skus[:4]
        cols = 2
        rows = (len(tiles) + 1) // 2
        top_y = y + 48
        avail_h = H - top_y - 40
        avail_w = W - 88
        pad = 16
        tw = (avail_w - pad * (cols - 1)) // cols
        th = (avail_h - pad * (rows - 1)) // rows

        for i, csku in enumerate(tiles):
            r_idx, c_idx = divmod(i, cols)
            x0 = 44 + c_idx * (tw + pad)
            y0 = top_y + r_idx * (th + pad)
            img_p = ASSETS_PRINTS / f"{csku}.webp"
            if img_p.exists():
                with Image.open(img_p) as cim:
                    cimg = cim.convert("RGB")
                    cimg.thumbnail((tw - 16, th - 36), Image.Resampling.LANCZOS)
                    dr.rounded_rectangle((x0, y0, x0 + tw, y0 + th), radius=14, fill=(246, 248, 251))
                    px = x0 + (tw - cimg.width) // 2
                    py = y0 + (th - 34 - cimg.height) // 2
                    canvas.paste(cimg, (px, py))
                    pinfo = products_by_sku.get(csku, {})
                    cname = (pinfo.get("name") or pinfo.get("title") or csku)[:40]
                    dr.rectangle((x0, y0 + th - 34, x0 + tw, y0 + th), fill=(17, 24, 39))
                    dr.text((x0 + 12, y0 + th - 26), f"{csku}: {cname}", font=local_ai_studio.load_font(14, bold=True, mono=True), fill=(226, 232, 240))
        local_ai_studio.atomic_save_webp(canvas, hero_out, quality=86, method=4)
    results.append(hero_out.relative_to(ROOT).as_posix())

    # 2. Local sd-turbo Multi-Piece Realistic Bundle Scene
    life_out = ASSETS_PRINTS / f"{collection_sku}-lifestyle.webp"
    if not life_out.exists() or life_out.stat().st_size < 2000:
        ai_bg = local_ai_studio.get_scene_image({"id": col_id, "division": "prints", "category": "Holiday & Gift Bundles", "title": title, "isBundle": not is_digital})
        base = ai_bg.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")
        lead_skus = valid_skus[:3]
        n_lead = len(lead_skus)
        x_slots = [-260, 260, 0] if n_lead == 3 else ([-190, 190] if n_lead == 2 else [0])
        scales = [0.34, 0.34, 0.38] if n_lead == 3 else ([0.40, 0.40] if n_lead == 2 else [0.54])
        # Render back piece first if 3 pieces
        order_idx = [0, 1, 2] if n_lead == 3 else list(range(n_lead))
        for idx_i in order_idx:
            csku = lead_skus[idx_i]
            stl_p = find_stl(csku)
            if stl_p:
                tris = load_stl_triangles(stl_p)
                fn_unit, vnorms = compute_normals(tris)
                mrgb, _, _ = _material_colors(csku, "Black PLA")
                cut_m, bm = render_mesh_rgba(tris, fn_unit, vnorms, -35 + idx_i * 22, 22, mrgb, w=700, h=600, zoom=0.72)
                gy = 700 if (n_lead == 3 and idx_i == 2) else 770
                base, _ = local_ai_studio.composite_grounded(base, cut_m, bm, W=W, H=H, ground_y=gy, scale_w=scales[idx_i], scale_h=scales[idx_i], shadow_strength=0.60, x_offset=x_slots[idx_i])
        dr_l = ImageDraw.Draw(base, "RGBA")
        tag_lbl = f"{collection_sku} · {len(valid_skus)}-MODEL {'DIGITAL STL PACK' if is_digital else 'GIFT BUNDLE'}"
        local_ai_studio.pill_text(dr_l, (32, 32), tag_lbl, local_ai_studio.load_font(16, bold=True, mono=True), (15, 23, 42, 220))
        local_ai_studio.atomic_save_webp(base, life_out, quality=86, method=4)
    results.append(life_out.relative_to(ROOT).as_posix())

    # 3. Bundle Savings & XMAS20 Value Breakdown Card
    val_out = ASSETS_PRINTS / f"{collection_sku}-value.webp"
    if not val_out.exists() or val_out.stat().st_size < 2000:
        vc = Image.new("RGB", (W, H), (15, 23, 42))
        dr = ImageDraw.Draw(vc, "RGBA")
        dr.rectangle((0, 0, W, 12), fill=(220, 38, 38, 255))
        dr.rounded_rectangle((36, 40, W - 36, H - 40), radius=24, fill=(22, 33, 58, 255), outline=(51, 65, 85, 255), width=2)
        local_ai_studio.pill_text(dr, (72, 72), f"BUNDLE VALUE & SAVINGS BREAKDOWN  ·  {collection_sku}", local_ai_studio.load_font(16, bold=True, mono=True), (220, 38, 38, 255))
        dr.text((72, 134), title[:54], font=local_ai_studio.load_font(32, bold=True), fill=(248, 250, 252, 255))
        single_sum = sum(float(products_by_sku.get(s, {}).get("retail_price") or products_by_sku.get(s, {}).get("priceUsd") or 0) for s in child_skus)
        eff_price = price_usd if price_usd > 0 else round(single_sum * 0.85, 2)
        xmas_p = round(eff_price * 0.80, 2)
        dr.text((72, 192), f"${xmas_p:.2f} USD with Code XMAS20  (Bundle: ${eff_price:.2f})", font=local_ai_studio.load_font(28, bold=True), fill=(134, 239, 172, 255))
        if single_sum > eff_price and not is_digital:
            dr.text((72, 236), f"Combined Individual Retail Value: ${single_sum:.2f} USD — Built-in Bundle Discount + Stackable 20% Off", font=local_ai_studio.load_font(18), fill=(148, 163, 184, 255))

        y = 296
        dr.text((72, y), "INCLUDED HARDWARE / MODELS:", font=local_ai_studio.load_font(15, bold=True, mono=True), fill=(94, 234, 212, 255))
        y += 34
        for idx, csku in enumerate(valid_skus[:8], start=1):
            pinfo = products_by_sku.get(csku, {})
            cname = pinfo.get("name") or pinfo.get("title") or csku
            line = f"{idx:02d}. [{csku}] {cname[:54]}"
            dr.text((76, y), line, font=local_ai_studio.load_font(19), fill=(226, 232, 240, 255))
            y += 38
        if len(child_skus) > 8:
            dr.text((76, y + 6), f"+ {len(child_skus) - 8} additional models included inside archive", font=local_ai_studio.load_font(18, bold=True), fill=(125, 211, 252, 255))

        foot = "24/7 INSTANT DIGITAL ZIP (.STL + .3MF)  ·  MAN OF TECH LLC" if is_digital else "SHIPS TOGETHER IN 1 GIFT BOX · FREE US SHIPPING · $9.95 2-3 DAY RUSH"
        dr.rounded_rectangle((72, 744, W - 72, 818), radius=14, fill=(15, 118, 110, 255))
        dr.text((100, 770), foot, font=local_ai_studio.load_font(16, bold=True, mono=True), fill=(255, 255, 255, 255))
        local_ai_studio.atomic_save_webp(vc, val_out, quality=86, method=4)
    results.append(val_out.relative_to(ROOT).as_posix())

    # 4. Complete Engineering & Packing Spec Sheet
    sp_out = ASSETS_PRINTS / f"{collection_sku}-specs.webp"
    if not sp_out.exists() or sp_out.stat().st_size < 2000:
        sc = Image.new("RGB", (W, H), (244, 247, 251))
        dr = ImageDraw.Draw(sc, "RGBA")
        dr.rectangle((0, 0, W, 92), fill=(15, 23, 42, 255))
        dr.text((44, 20), f"KIT SPECIFICATIONS & QUALITY STANDARDS  ·  {collection_sku}", font=local_ai_studio.load_font(15, bold=True, mono=True), fill=(96, 165, 250, 255))
        dr.text((44, 44), title[:58], font=local_ai_studio.load_font(25, bold=True), fill=(248, 250, 252, 255))
        tot_g = sum(float(products_by_sku.get(s, {}).get("slice_metrics", {}).get("filament_grams") or 0) for s in valid_skus)
        cards = [
            ("TOTAL ITEMS", f"{len(child_skus)} Precision Pieces / Files"),
            ("FORMAT / MATERIAL", "Watertight .STL + Sliced .3MF Pack" if is_digital else f"Architectural Matte Black PLA ({tot_g:.0f}g Combined)"),
            ("CHECKOUT & PAYMENTS", "Stripe 1-Click · Apple Pay · Klarna · Afterpay · Affirm · Cash App · Cards"),
            ("FULFILLMENT", "Instant 24/7 Stripe Email Delivery" if is_digital else "Free Standard US Shipping + Optional $9.95 2-3 Day Rush Priority"),
            ("WARRANTY & BRAND", "ForgeLayer Studio · Man Of Tech LLC (Los Angeles, CA) · 30-Day Guarantee"),
        ]
        cy = 132
        for k, v in cards:
            dr.rounded_rectangle((48, cy, W - 48, cy + 124), radius=14, fill=(255, 255, 255, 255), outline=(203, 213, 225, 255), width=2)
            dr.text((76, cy + 20), k, font=local_ai_studio.load_font(14, bold=True, mono=True), fill=(29, 78, 216, 255))
            dr.text((76, cy + 52), v[:84], font=local_ai_studio.load_font(22, bold=True), fill=(15, 23, 42, 255))
            cy += 144
        local_ai_studio.atomic_save_webp(sc, sp_out, quality=86, method=4)
    results.append(sp_out.relative_to(ROOT).as_posix())

    # 5..N Dedicated per-piece high-res studio tiles scoped ONLY to this collection filename
    for idx, csku in enumerate(valid_skus[:6], start=1):
        out_piece = ASSETS_PRINTS / f"{collection_sku}-piece-{idx}.webp"
        if not out_piece.exists() or out_piece.stat().st_size < 2000:
            src_piece = ASSETS_PRINTS / f"{csku}.webp"
            if src_piece.exists():
                with Image.open(src_piece) as sim:
                    bg = Image.new("RGB", (W, H), (246, 248, 251))
                    copy_im = sim.convert("RGB")
                    copy_im.thumbnail((W - 64, H - 108), Image.Resampling.LANCZOS)
                    bg.paste(copy_im, ((W - copy_im.width) // 2, 22))
                    dr = ImageDraw.Draw(bg)
                    dr.rectangle((0, H - 72, W, H), fill=(15, 23, 42))
                    pinfo = products_by_sku.get(csku, {})
                    cname = (pinfo.get("name") or pinfo.get("title") or csku)[:56]
                    role_lbl = "Pack Model" if is_digital else "Bundle Piece"
                    dr.text((36, H - 48), f"{role_lbl} {idx}/{len(valid_skus[:6])} ({collection_sku}): {csku} · {cname}", font=local_ai_studio.load_font(17, bold=True, mono=True), fill=(248, 250, 252))
                    local_ai_studio.atomic_save_webp(bg, out_piece, quality=86, method=4)
        if out_piece.exists():
            results.append(out_piece.relative_to(ROOT).as_posix())

    return results


def render_priority_rush_gallery() -> list[str]:
    """Generate 5 dedicated 1200x900 visual assets for SHIP-PRIORITY-XMAS (including local AI scene)."""
    ASSETS_PRINTS.mkdir(parents=True, exist_ok=True)
    W, H = 1200, 900
    rush_item = {
        "id": "print-ship-priority-xmas",
        "division": "prints",
        "category": "Holiday & Gift Bundles",
        "title": "Holiday Express Priority Rush Shipping Box Upgrade",
        "isBundle": True,
    }
    p1 = ASSETS_PRINTS / "SHIP-PRIORITY-XMAS-1.webp"
    if not p1.exists() or p1.stat().st_size < 2000:
        bg = local_ai_studio.get_scene_image(rush_item).resize((W, H), Image.Resampling.LANCZOS)
        dr = ImageDraw.Draw(bg, "RGBA")
        dr.rounded_rectangle((64, 150, W - 64, H - 120), radius=28, fill=(15, 23, 42, 225), outline=(220, 38, 38, 255), width=4)
        local_ai_studio.pill_text(dr, (108, 194), "CHRISTMAS EXPRESS PRIORITY · 2-3 DAY SHIPPING", local_ai_studio.load_font(18, bold=True, mono=True), (220, 38, 38, 255))
        dr.text((108, 266), "Jump Straight to Front-of-Queue Print & Express Air", font=local_ai_studio.load_font(38, bold=True), fill=(248, 250, 252, 255))
        dr.text((108, 332), "Same-day / next-morning production priority from Los Angeles, CA", font=local_ai_studio.load_font(24), fill=(203, 213, 225, 255))
        for idx_b, line in enumerate([
            "• Jumps directly ahead of standard 3D printing queue",
            "• Upgrades shipping to tracked USPS Priority / UPS 2-3 Day",
            "• Works on any single print SKU OR multi-pack Gift Bundle",
            "• Only $9.95 USD flat upgrade · Add alongside your order",
        ]):
            dr.text((112, 410 + idx_b * 54), line, font=local_ai_studio.load_font(23, bold=True), fill=(241, 245, 249, 255))
        dr.text((108, H - 172), "manoftechllc.com/go/rush-shipping/ · $9.95 Flat Add-On", font=local_ai_studio.load_font(18, bold=True, mono=True), fill=(134, 239, 172, 255))
        local_ai_studio.atomic_save_webp(bg, p1, quality=86, method=4)

    specs = [
        (
            "SHIP-PRIORITY-XMAS-2.webp",
            "USPS PRIORITY EXPRESS · 2-3 DAY",
            "Holiday Queue Skip & Express Dispatch",
            "Move any Matte Black PLA gift or custom bundle straight to Priority Mail.",
            ["Same-day/next-morning print bed assignment", "2-3 business day tracked USPS Priority delivery", "Stackable with all physical 3D print orders & bundles"],
            "$9.95 USD Flat Add-On · Man Of Tech LLC",
            (220, 38, 38),
        ),
        (
            "SHIP-PRIORITY-XMAS-3.webp",
            "HOLIDAY CUTOFF PROTECTION",
            "Built to Arrive Before Christmas Eve",
            "Pair with physical 3D print checkouts through Dec 20 for express arrival.",
            ["Packed in protective foam-lined corrugated gift mailers", "Instant USPS / UPS tracking number emailed at label print", "Code XMAS20 (20% off) accepted across all print items"],
            "buy.stripe.com/4gM5kC9yx4RB6U60Ho9k41y",
            (29, 78, 216),
        ),
        (
            "SHIP-PRIORITY-XMAS-4.webp",
            "DELIVERY TIMELINE GUARANTEE",
            "From Print Bed to Doorstep in 3-4 Days Total",
            "Priority handling cuts turnaround latency across December order volume.",
            ["Day 0: Immediate priority queue jump at checkout", "Day 1: Fresh print, QC inspection & protective pack", "Days 2-4: Tracked USPS Priority air transit nationwide"],
            "Dispatched from Los Angeles, CA 90026",
            (15, 118, 110),
        ),
        (
            "SHIP-PRIORITY-XMAS-5.webp",
            "APPLE PAY · KLARNA · AFTERPAY · CARDS",
            "1-Click Stripe Priority Upgrade",
            "Add to cart or check out immediately for expedited US fulfillment.",
            ["Includes tracked domestic insurance protection", "Combine multiple single SKUs under one Rush add-on", "Direct support: +1 (669) 649-8725 · laynefaler@gmail.com"],
            "MAN OF TECH LLC · FORGELAYER STUDIO",
            (109, 40, 217),
        ),
    ]
    out_paths = [p1.relative_to(ROOT).as_posix()]
    for fname, badge, title, sub, bullets, foot, accent in specs:
        p = ASSETS_PRINTS / fname
        if not p.exists() or p.stat().st_size < 2000:
            img = Image.new("RGB", (W, H), (15, 23, 42))
            dr = ImageDraw.Draw(img, "RGBA")
            dr.rectangle((0, 0, W, 12), fill=accent)
            dr.rounded_rectangle((44, 44, W - 44, H - 44), radius=24, fill=(22, 33, 58, 255), outline=(51, 65, 85, 255), width=2)
            local_ai_studio.pill_text(dr, (88, 86), badge, local_ai_studio.load_font(17, bold=True, mono=True), accent)
            dr.text((88, 158), title, font=local_ai_studio.load_font(40, bold=True), fill=(248, 250, 252, 255))
            y = 224
            for ln in local_ai_studio.wrap_text(dr, sub, local_ai_studio.load_font(24), W - 176, max_lines=2):
                dr.text((88, y), ln, font=local_ai_studio.load_font(24), fill=(148, 163, 184, 255))
                y += 34
            y += 32
            for b in bullets:
                dr.text((92, y), f"✓  {b}", font=local_ai_studio.load_font(24, bold=True), fill=(226, 232, 240, 255))
                y += 56
            dr.rounded_rectangle((88, H - 134, W - 88, H - 72), radius=12, fill=(30, 41, 59, 255))
            dr.text((112, H - 114), foot, font=local_ai_studio.load_font(18, bold=True, mono=True), fill=(125, 211, 252, 255))
            local_ai_studio.atomic_save_webp(img, p, quality=86, method=4)
        out_paths.append(p.relative_to(ROOT).as_posix())
    return out_paths


def build_all_print_galleries(products: list[dict[str, Any]]) -> dict[str, list[str]]:
    local_ai_studio.ensure_ai_scenes([{"id": f"print-{p['sku'].lower()}", **p} for p in products])
    workers = min(4, max(2, (os.cpu_count() or 4) // 2))
    galleries: dict[str, list[str]] = {}
    try:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            for sku, g in ex.map(_render_single_sku_worker, products, chunksize=8):
                galleries[sku] = g
    except BrokenProcessPool:
        for prod in products:
            sku, g = _render_single_sku_worker(prod)
            galleries[sku] = g
    return galleries
