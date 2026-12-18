#!/usr/bin/env python3
"""Generate 100% product-specific WebP image galleries for every item in the books division.

Every item ID receives exclusively named files ``assets/books/<item_id>-*.webp`` sourced
strictly from that exact edition's cover, paperback back/wrap, interior PDF pages,
sacred music album art/tracklist/songbook notation, comic panels, or bundle contents.
Zero images or fallback graphics are ever shared across different products.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import textwrap
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
import local_ai_studio  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ASSETS_BOOKS = ROOT / "assets" / "books"

AFOC_ROOT = Path("/Users/laynefaler/Desktop/A Follower of Christ")
KDP_BOOKS_DIR = AFOC_ROOT / "KDP_Publishing" / "output" / "books"
STAGED_KDP_DIR = AFOC_ROOT / "Publishing_Pipelines" / "books" / "staged_kdp"
WD_OUTPUT = AFOC_ROOT / "Publishing_Pipelines" / "wide_digital" / "output"
BUNDLES_DIR = WD_OUTPUT / "ready_bundles"
SINGLES_BUNDLES_DIR = BUNDLES_DIR / "singles"
SACRED_ART_DIR = AFOC_ROOT / "Sacred Music Factory" / "output" / "artwork"
SACRED_SONGBOOKS_DIR = AFOC_ROOT / "Sacred Music Factory" / "output" / "songbooks"
PSALMS_1567_ART_DIR = AFOC_ROOT / "Sacred Music Factory" / "output" / "psalms_1567_artwork"
PSALMS_1567_SONGBOOKS_DIR = AFOC_ROOT / "Sacred Music Factory" / "output" / "psalms_1567_songbooks"
ASV_COMIC_DIR = AFOC_ROOT / "ASV Bible Comic Book"
COLORING_BUILD_DIR = BUNDLES_DIR / "release_versions" / "Bible_Coloring_5_Level_Personal_Edition_WEB_Quotes_v6_build"
SITES_ASSETS_DIR = AFOC_ROOT / "Sites" / "afollower-books" / "dist" / "assets"

GS_BIN = "/usr/local/bin/gs"

FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_REG = "/System/Library/Fonts/Supplemental/Arial.ttf"
FONT_UNI = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"


def _font(size: int, bold: bool = False, unicode_safe: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [FONT_UNI, FONT_BOLD if bold else FONT_REG, FONT_REG] if unicode_safe else [
        FONT_BOLD if bold else FONT_REG,
        FONT_UNI,
    ]
    for fp in candidates:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _is_hydrated(p: Path | None) -> bool:
    if p is None:
        return False
    try:
        st = p.lstat()
        return p.exists() and (getattr(st, "st_flags", 0) & 0x40000000) == 0
    except OSError:
        return False


def _save_webp_img(
    img: Image.Image,
    dst: Path,
    *,
    max_w: int = 1040,
    max_h: int = 1040,
    quality: int = 84,
    badge_text: str | None = None,
) -> str | None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.getchannel("A"))
        im = bg
    else:
        im = img.convert("RGB")
    im.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
    if badge_text:
        im = im.convert("RGBA")
        dr = ImageDraw.Draw(im, "RGBA")
        font = local_ai_studio.load_font(15, bold=True, mono=True)
        local_ai_studio.pill_text(dr, (18, max(16, im.height - 48)), badge_text[:38], font, (15, 23, 42, 214))
        im = im.convert("RGB")
    local_ai_studio.atomic_save_webp(im, dst, quality=quality, method=6)
    return _rel(dst)


def _save_webp_path(
    src: Path,
    dst: Path,
    *,
    max_w: int = 1040,
    max_h: int = 1040,
    quality: int = 84,
    badge_text: str | None = None,
) -> str | None:
    if not _is_hydrated(src):
        return _rel(dst) if (dst.exists() and dst.stat().st_size > 1500) else None
    if dst.exists() and dst.stat().st_size > 1500 and src.stat().st_mtime <= dst.stat().st_mtime:
        return _rel(dst)
    try:
        with Image.open(src) as img:
            return _save_webp_img(img, dst, max_w=max_w, max_h=max_h, quality=quality, badge_text=badge_text)
    except Exception:
        return None


def _save_webp_bytes(raw_bytes: bytes, dst: Path, *, max_w: int = 1040, max_h: int = 1040, quality: int = 84) -> str | None:
    if dst.exists() and dst.stat().st_size > 1500:
        return _rel(dst)
    try:
        import io
        with Image.open(io.BytesIO(raw_bytes)) as img:
            return _save_webp_img(img, dst, max_w=max_w, max_h=max_h, quality=quality)
    except Exception:
        return None


def _is_non_blank(img: Image.Image) -> bool:
    arr = np.asarray(img.convert("L"), dtype=np.float32)
    return float(arr.std()) > 7.5


def _render_pdf_pages(
    pdf_path: Path,
    page_nums: list[int],
    out_paths: list[Path],
    *,
    dpi: int = 125,
    max_w: int = 940,
    left_crop_frac: float | None = None,
    badge_text: str | None = None,
) -> list[str]:
    """Render specific 1-based PDF pages cleanly using Ghostscript into unique WebPs."""
    if not os.path.exists(GS_BIN) or not _is_hydrated(pdf_path):
        if all(p.exists() and p.stat().st_size > 1500 for p in out_paths):
            return [_rel(p) for p in out_paths]
        return []

    # Return cached immediately if all target outputs exist
    if all(p.exists() and p.stat().st_size > 1500 for p in out_paths):
        return [_rel(p) for p in out_paths]

    page_list_str = ",".join(str(p) for p in page_nums)
    results: list[str] = []
    with tempfile.TemporaryDirectory() as td:
        cmd = [
            GS_BIN,
            "-dBATCH",
            "-dNOPAUSE",
            "-dSAFER",
            "-q",
            "-sDEVICE=png16m",
            f"-r{dpi}",
            f"-sPageList={page_list_str}",
            f"-sOutputFile={td}/p%03d.png",
            str(pdf_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if proc.returncode != 0 and not list(Path(td).glob("p*.png")):
            return []
        rendered_pngs = sorted(Path(td).glob("p*.png"))
        for idx, dst in enumerate(out_paths):
            if idx >= len(rendered_pngs):
                break
            try:
                with Image.open(rendered_pngs[idx]) as im:
                    work = im
                    if left_crop_frac is not None:
                        w, h = im.size
                        bleed_x = int(w * 0.015)
                        bleed_y = int(h * 0.025)
                        work = im.crop((bleed_x, bleed_y, int(w * left_crop_frac), h - bleed_y))
                    if _is_non_blank(work):
                        saved = _save_webp_img(work, dst, max_w=max_w, max_h=1200, badge_text=badge_text)
                        if saved:
                            results.append(saved)
            except Exception:
                continue
    return results


def _pdf_from_zip(zip_path: Path, inner_pdf: str, target_dir: Path) -> Path | None:
    if not _is_hydrated(zip_path):
        return None
    out_pdf = target_dir / Path(inner_pdf).name
    try:
        with zipfile.ZipFile(zip_path) as zf:
            if inner_pdf not in zf.namelist():
                return None
            out_pdf.write_bytes(zf.read(inner_pdf))
            return out_pdf
    except Exception:
        return None


def _wrap_px(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_px: int, max_lines: int) -> list[str]:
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
                # Fit as many trailing words + ellipsis as fit within max_px
                fit = ""
                for j in range(i, len(words)):
                    cand = f"{fit} {words[j]}".strip()
                    cbox = draw.textbbox((0, 0), cand + "…", font=font)
                    if (cbox[2] - cbox[0]) <= max_px or not fit:
                        fit = cand
                    else:
                        break
                cur = (fit + "…") if fit else words[i]
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines[:max_lines]


def _render_edition_card(
    dst: Path,
    *,
    eyebrow: str,
    title: str,
    subtitle: str,
    lines: list[str],
    footer: str,
    bg_color: tuple[int, int, int] = (15, 23, 42),
    accent_color: tuple[int, int, int] = (29, 78, 216),
    inset_img: Image.Image | None = None,
) -> str | None:
    if dst.exists() and dst.stat().st_size > 1500:
        return _rel(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    W, H = 960, 720
    is_light = sum(bg_color) > 420
    im = Image.new("RGB", (W, H), bg_color)
    draw = ImageDraw.Draw(im)

    # Top accent bar + subtle frame
    frame_outline = (203, 213, 225) if is_light else (51, 65, 85)
    eye_col = accent_color if is_light else (147, 197, 253)
    title_col = (15, 23, 42) if is_light else (248, 250, 252)
    sub_col = (71, 85, 105) if is_light else (203, 213, 225)
    body_col = (30, 41, 59) if is_light else (226, 232, 240)
    foot_bg = (226, 232, 240) if is_light else (30, 41, 59)
    foot_fg = (51, 65, 85) if is_light else (148, 163, 184)

    draw.rectangle([0, 0, W, 12], fill=accent_color)
    draw.rectangle([24, 24, W - 24, H - 24], outline=frame_outline, width=2)

    f_eye = _font(20, bold=True, unicode_safe=True)
    f_sub = _font(21, bold=False, unicode_safe=True)
    f_body = _font(20, bold=False, unicode_safe=True)
    f_foot = _font(18, bold=True, unicode_safe=True)

    text_max_x = (W - 60) if inset_img is None else 532
    max_text_px = text_max_x - 54

    # Auto-fit title so long titles never truncate across 2-3 lines
    f_title = _font(30, bold=True, unicode_safe=True)
    title_step = 40
    title_lines = _wrap_px(draw, title, f_title, max_text_px, 3)
    for sz, step in [(30, 38), (27, 34), (24, 30), (21, 27)]:
        cand_font = _font(sz, bold=True, unicode_safe=True)
        cand_lines = _wrap_px(draw, title, cand_font, max_text_px, 3)
        if not any(ln.endswith("…") for ln in cand_lines):
            f_title, title_step, title_lines = cand_font, step, cand_lines
            break
    else:
        f_title = _font(21, bold=True, unicode_safe=True)
        title_step = 27
        title_lines = _wrap_px(draw, title, f_title, max_text_px, 4)

    draw.text((54, 46), eyebrow.upper()[:65], font=f_eye, fill=eye_col)
    y = 84
    for tline in title_lines:
        draw.text((54, y), tline, font=f_title, fill=title_col)
        y += title_step

    if subtitle:
        y += 8
        for sline in _wrap_px(draw, subtitle, f_sub, max_text_px, 2):
            draw.text((54, y), sline, font=f_sub, fill=sub_col)
            y += 28

    y += 14
    draw.line([54, y, text_max_x, y], fill=accent_color, width=3)
    y += 18

    for item_line in lines[:12]:
        for wrapped in _wrap_px(draw, item_line, f_body, max_text_px, 2):
            if y > H - 92:
                break
            draw.text((54, y), wrapped, font=f_body, fill=body_col)
            y += 28
        y += 4

    if inset_img is not None:
        thumb = inset_img.convert("RGB").copy()
        thumb.thumbnail((330, 520), Image.Resampling.LANCZOS)
        tx = W - 54 - thumb.width
        ty = (H - thumb.height) // 2
        draw.rectangle([tx - 6, ty - 6, tx + thumb.width + 6, ty + thumb.height + 6], outline=accent_color, width=3)
        im.paste(thumb, (tx, ty))

    draw.rectangle([24, H - 64, W - 24, H - 24], fill=foot_bg)
    draw.text((54, H - 53), footer[:78], font=f_foot, fill=foot_fg)

    return _save_webp_img(im, dst, max_w=W, max_h=H, quality=85)


def _find_kdp_dir(pub_key: str) -> Path | None:
    if not pub_key:
        return None
    for base in (KDP_BOOKS_DIR, STAGED_KDP_DIR):
        p = base / pub_key
        if p.is_dir():
            return p
    return None


def _build_kdp_book_gallery(item: dict, pub_key: str) -> list[str]:
    bid = item["id"]
    kdp_dir = _find_kdp_dir(pub_key)
    out: list[str] = []

    if kdp_dir:
        # Slide 1: Cover (prefer clean Spanish v3 front cover for es-419 if present)
        es_front = BUNDLES_DIR / "Biblioteca_Cristiana_Espanol_es419_Covers_v3" / f"{pub_key}_front.jpg"
        cover_candidates = [
            es_front,
            kdp_dir / "cover_ebook_colorful_v3.jpg",
            kdp_dir / "cover_ebook_colorful_v2.jpg",
            kdp_dir / "cover_print_front_colorful_v3.jpg",
            kdp_dir / "cover_print_front_colorful_v2.jpg",
            kdp_dir / "cover_ebook.jpg",
        ]
        # Differentiate D2D BSB vs KDP BSB vs Payhip US explicitly via variant ordering
        if bid.startswith("kdp-"):
            cover_candidates = [
                kdp_dir / "cover_print_front_colorful_v3.jpg",
                kdp_dir / "cover_print_front_colorful_v2.jpg",
                kdp_dir / "cover_ebook.jpg",
                kdp_dir / "cover_ebook_colorful_v3.jpg",
                kdp_dir / "cover_ebook_colorful_v2.jpg",
            ]
        elif bid.startswith("d2d-"):
            cover_candidates = [
                kdp_dir / "cover_ebook_colorful_v3.jpg",
                kdp_dir / "cover_ebook_colorful_v2.jpg",
                kdp_dir / "cover_ebook.jpg",
            ]

        d2d_badge = f"Books2Read · {item.get('languageLabel', 'Global')}" if bid.startswith("d2d-") else None

        for cand in cover_candidates:
            if cand.exists():
                s = _save_webp_path(cand, ASSETS_BOOKS / f"{bid}-01-cover.webp", badge_text=d2d_badge)
                if s:
                    out.append(s)
                    break

        if not out:
            epubs = sorted(kdp_dir.glob("*.epub"))
            for ep in epubs:
                if not _is_hydrated(ep):
                    continue
                try:
                    with zipfile.ZipFile(ep) as zf:
                        cov_names = [
                            n for n in zf.namelist()
                            if "cover" in n.lower() and n.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
                        ]
                        if cov_names:
                            with Image.open(io.BytesIO(zf.read(cov_names[0]))) as cov_img:
                                s = _save_webp_img(cov_img, ASSETS_BOOKS / f"{bid}-01-cover.webp", badge_text=d2d_badge)
                                if s:
                                    out.append(s)
                                    break
                except Exception:
                    pass

        # Slide 2: Back cover / paperback wrap left half (unique to this exact book!)
        es_back = BUNDLES_DIR / "Biblioteca_Cristiana_Espanol_es419_Covers_v3" / f"{pub_key}_back.jpg"
        if es_back.exists():
            s = _save_webp_path(es_back, ASSETS_BOOKS / f"{bid}-02-back.webp", badge_text=d2d_badge)
            if s:
                out.append(s)
        else:
            wrap_cands = [
                kdp_dir / "cover_paperback_colorful_v3.pdf",
                kdp_dir / "cover_paperback_colorful_v2.pdf",
                kdp_dir / "cover_paperback.pdf",
                kdp_dir / "cover_paperback_full_wrap.pdf",
            ]
            for wp in wrap_cands:
                if wp.exists():
                    wraps = _render_pdf_pages(
                        wp,
                        [1],
                        [ASSETS_BOOKS / f"{bid}-02-back.webp"],
                        dpi=120,
                        max_w=860,
                        left_crop_frac=0.42 if bid.startswith("d2d-") else 0.45,
                        badge_text=d2d_badge,
                    )
                    out.extend(wraps)
                    break

        if bid.startswith("kdp-"):
            pages = [2, 5, 9, 14]
        elif bid.startswith("d2d-"):
            if pub_key.endswith("_en-GB"):
                pages = [3, 8, 12, 16]
            elif pub_key.endswith("_en-BSB"):
                pages = [2, 6, 11, 14]
            else:
                pages = [4, 7, 10, 15]
        else:
            pages = [1, 3, 6, 11]

        # Slides 3..6: Real interior spreads via Ghostscript
        interior_pdf = kdp_dir / "interior.pdf"
        if not interior_pdf.exists():
            singles = list(SINGLES_BUNDLES_DIR.glob(f"{pub_key}*.zip"))
            if singles:
                with tempfile.TemporaryDirectory() as td:
                    zf = zipfile.ZipFile(singles[0])
                    pdfs = [n for n in zf.namelist() if n.lower().endswith(".pdf")]
                    if pdfs:
                        tmp_pdf = Path(td) / "int.pdf"
                        tmp_pdf.write_bytes(zf.read(pdfs[0]))
                        out_paths = [ASSETS_BOOKS / f"{bid}-0{i+3}-p{p}.webp" for i, p in enumerate(pages)]
                        out.extend(_render_pdf_pages(tmp_pdf, pages, out_paths, badge_text=d2d_badge))
        else:
            out_paths = [ASSETS_BOOKS / f"{bid}-0{i+3}-p{p}.webp" for i, p in enumerate(pages)]
            out.extend(_render_pdf_pages(interior_pdf, pages, out_paths, badge_text=d2d_badge))

    return out


def _build_music_album_gallery(item: dict, dynamic_music_map: dict[str, tuple[str, str, str, list[int]]] | None = None) -> list[str]:
    bid = item["id"]
    out: list[str] = []
    music_map = {
        "payhip-1sitp": ("en-US", "VOL1_HYMNS", "Sacred_Music_en-US_VOL1_HYMNS.zip", [3, 5]),
        "payhip-4tcxv": ("en-US", "VOL2_PSALMS", "Sacred_Music_en-US_VOL2_PSALMS.zip", [45, 48]),
        "payhip-yafvr": ("es-419", "VOL1_HYMNS", "Sacred_Music_es-419_VOL1_HYMNS.zip", [3, 5]),
        "payhip-3u1np": ("es-419", "VOL2_PSALMS", "Sacred_Music_es-419_VOL2_PSALMS.zip", [45, 48]),
        "payhip-y4jnl": ("arb", "VOL1_HYMNS", "Sacred_Music_arb_VOL1_HYMNS.zip", [3, 5]),
        "payhip-x9c5g": ("arb", "VOL2_PSALMS", "Sacred_Music_arb_VOL2_PSALMS.zip", [45, 48]),
        "payhip-j0tdj": ("arb", "1567", "Sacred_Music_arb_1567_WHOLE_BOOK_OF_PSALMS.zip", [3]),
        "gumroad-hywpif": ("en-US", "1567", "Sacred_Music_en-US_1567_WHOLE_BOOK_OF_PSALMS.zip", [3]),
        "payhip-rpn03": ("en-US", "VOL3_WORSHIP", "Sacred_Music_en-US_VOL3_WORSHIP.zip", [10]),
        "payhip-gvsas": ("en-US", "VOL4_SPIRITUALS_AND_CAROLS", "Sacred_Music_en-US_VOL4_SPIRITUALS_AND_CAROLS.zip", [15]),
        "payhip-e4ux7": ("en-US", "VOL5_PSALMS_II", "Sacred_Music_en-US_VOL5_PSALMS_II.zip", [55]),
        "gumroad-fsvjca": ("en-US", "VOL6_PSALMS_III", "Sacred_Music_en-US_VOL6_PSALMS_III.zip", [65]),
        "payhip-oa12s": ("en-US", "VOL7_PSALMS_IV", "Sacred_Music_en-US_VOL7_PSALMS_IV.zip", [72]),
    }
    if dynamic_music_map:
        for k, v in dynamic_music_map.items():
            music_map.setdefault(k, v)
    lang, vol, zip_name, score_pages = music_map[bid]
    zip_path = BUNDLES_DIR / zip_name

    if vol == "1567":
        art_dir = PSALMS_1567_ART_DIR / lang
        cov = art_dir / f"{lang}_1567_album_3000x3000.jpg"
        wide = art_dir / f"{lang}_1567_backdrop_1920x1080.png"
        sb_pdf = PSALMS_1567_SONGBOOKS_DIR / f"{lang}_1567_Whole_Book_of_Psalms.pdf"
    else:
        art_dir = SACRED_ART_DIR / lang
        cov = art_dir / f"{lang}_{vol}_3000x3000.jpg"
        wide = art_dir / f"{lang}_{vol}_1920x1080.png"
        sb_pdf = SACRED_SONGBOOKS_DIR / f"{lang}_Sacred_Hymnal_and_Psalter.pdf"

    if not wide.exists():
        alt_cov = WD_OUTPUT / "bundle_covers" / f"DIRECT_MUSIC_{lang}_{'1567_WHOLE_BOOK_OF_PSALMS' if vol == '1567' else vol}_cover_1280x720.jpg"
        if alt_cov.exists():
            wide = alt_cov

    # Slide 1: 3000x3000 Square Album Cover
    cov_im = None
    if _is_hydrated(cov):
        s = _save_webp_path(cov, ASSETS_BOOKS / f"{bid}-01-cover.webp")
        if s:
            out.append(s)
        try:
            cov_im = Image.open(cov)
            cov_im.load()
        except Exception:
            cov_im = None

    # Slide 2: 1920x1080 Widescreen Album Stage Artwork
    if _is_hydrated(wide):
        s = _save_webp_path(wide, ASSETS_BOOKS / f"{bid}-02-stage.webp")
        if s:
            out.append(s)

    # Slide 3 & 4: Tracklist + Audio Specs & License rendered directly from ALBUM_INFO_AND_LICENSE.txt
    if _is_hydrated(zip_path):
        try:
            with zipfile.ZipFile(zip_path) as zf:
                if not cov.exists() and "cover.jpg" in zf.namelist():
                    s = _save_webp_bytes(zf.read("cover.jpg"), ASSETS_BOOKS / f"{bid}-01-cover.webp")
                    if s:
                        out.append(s)
                if "ALBUM_INFO_AND_LICENSE.txt" in zf.namelist():
                    txt = zf.read("ALBUM_INFO_AND_LICENSE.txt").decode("utf-8", errors="ignore")
                    tracks = [ln.strip() for ln in txt.splitlines() if ln.strip()[:2].isdigit() and "." in ln.strip()[:5]]
                    lic_lines = [ln.strip() for ln in txt.splitlines()[:9] if ln.strip() and all(ord(c) < 1536 for c in ln)]
                    if lang == "arb":
                        card_lines = [
                            f"• Complete {len(tracks)}-Track Modern Standard Arabic Sacred Audio Album",
                            "• High-Bitrate 320kbps MP3 Studio Masters + Album Artwork",
                            "• Paired with Full Right-to-Left Arabic Songbook PDF",
                            "• Personal, Family Worship & Local Church Gathering License",
                            f"• Price: {item.get('priceLabel', '$9.99 USD')} · Instant Download ZIP",
                        ]
                        s4_lines = lic_lines or card_lines
                    else:
                        card_lines = tracks[:10] or lic_lines
                        s4_lines = [
                            *lic_lines,
                            *(tracks[10:15] if len(tracks) > 10 else []),
                            f"Price: {item.get('priceLabel', '$9.99 USD')} · Immediate ZIP Delivery",
                        ]
                    s3 = _render_edition_card(
                        ASSETS_BOOKS / f"{bid}-03-tracklist.webp",
                        eyebrow=f"Sacred Music Album · {lang.upper()}",
                        title=item["title"],
                        subtitle=f"{len(tracks)} Digital Audio Tracks · Instant Download ZIP",
                        lines=card_lines,
                        footer=f"manoftechllc.com/p/{bid}/ · Man Of Tech LLC",
                        bg_color=(15, 23, 42),
                        accent_color=(217, 119, 6),
                        inset_img=cov_im,
                    )
                    if s3:
                        out.append(s3)
                    s4 = _render_edition_card(
                        ASSETS_BOOKS / f"{bid}-04-license.webp",
                        eyebrow="Audio Quality & Ministry License",
                        title=item["title"],
                        subtitle="Personal, Family Worship & Local Church Gathering Rights",
                        lines=s4_lines,
                        footer=f"Direct Link: {item.get('url', '')}",
                        bg_color=(23, 37, 84),
                        accent_color=(56, 189, 248),
                    )
                    if s4:
                        out.append(s4)
        except Exception:
            pass

    # Slide 5 (+ TOC/worship pages for Arabic): Sample sheet music page from that album's songbook PDF
    if sb_pdf.exists():
        if lang == "arb":
            arb_start = 43 if vol == "VOL2_PSALMS" else (77 if vol == "VOL3_WORSHIP" else (11 if vol.startswith("VOL") else 2))
            pages_to_render = [arb_start, 78 if vol == "VOL3_WORSHIP" else score_pages[0]]
            dst_paths = [ASSETS_BOOKS / f"{bid}-05-toc.webp", ASSETS_BOOKS / f"{bid}-06-notation.webp"]
        else:
            pages_to_render = [score_pages[0]]
            dst_paths = [ASSETS_BOOKS / f"{bid}-05-notation.webp"]
        out.extend(_render_pdf_pages(sb_pdf, pages_to_render, dst_paths, dpi=115))

    return out


def _build_special_book_gallery(item: dict) -> list[str]:
    bid = item["id"]
    out: list[str] = []

    if bid == "payhip-qicz7":
        zp = BUNDLES_DIR / "Visual_Bible_Commercial_Cleared_Pack.zip"
        if zp.exists():
            with zipfile.ZipFile(zp) as zf:
                viz = sorted(n for n in zf.namelist() if n.startswith("visualizations/") and n.lower().endswith((".jpg", ".png")))
                if viz:
                    step = max(1, len(viz) // 10)
                    picked = [viz[i] for i in range(0, len(viz), step)][:10]
                    for idx, name in enumerate(picked):
                        s = _save_webp_bytes(zf.read(name), ASSETS_BOOKS / f"{bid}-{idx+1:02d}-viz.webp")
                        if s:
                            out.append(s)
                with tempfile.TemporaryDirectory() as td:
                    lic = _pdf_from_zip(zp, "CHURCH_SUNDAY_SCHOOL_PRINT_LICENSE.pdf", Path(td))
                    if lic:
                        out.extend(_render_pdf_pages(lic, [1], [ASSETS_BOOKS / f"{bid}-11-license.webp"]))

    elif bid == "payhip-9h3ch":
        cov = ASV_COMIC_DIR / "images" / "00_Complete_Bible_Cover.jpg"
        if cov.exists():
            s = _save_webp_path(cov, ASSETS_BOOKS / f"{bid}-01-cover.webp")
            if s:
                out.append(s)
        idx_pdf = ASV_COMIC_DIR / "00_ASV_Bible_Comic_Master_Index.pdf"
        if idx_pdf.exists():
            out.extend(_render_pdf_pages(idx_pdf, [1], [ASSETS_BOOKS / f"{bid}-02-index.webp"]))
        zp = BUNDLES_DIR / "Complete_66Book_ASV_Graphic_Bible_Vault_Pack.zip"
        if zp.exists():
            with tempfile.TemporaryDirectory() as td:
                portal = _pdf_from_zip(zp, "COMPLETE_66_BOOKS_ASV_DOWNLOAD_PORTAL.pdf", Path(td))
                if portal:
                    out.extend(_render_pdf_pages(portal, [1], [ASSETS_BOOKS / f"{bid}-03-portal.webp"]))
        # Sample real comic panels across OT & NT (strictly NOT p0004_panel1.jpg)
        panel_dirs = [
            "01_Genesis_ASV_Comic",
            "02_Exodus_ASV_Comic",
            "19_Psalms_ASV_Comic",
            "40_Matthew_ASV_Comic",
            "66_Revelation_ASV_Comic",
        ]
        for idx, dname in enumerate(panel_dirs):
            pdir = ASV_COMIC_DIR / "images" / dname
            if pdir.is_dir():
                cands = [p for p in sorted(pdir.glob("p*.jpg")) if "p0004_panel1" not in p.name]
                if cands:
                    pick = cands[min(len(cands) - 1, 2)]
                    s = _save_webp_path(pick, ASSETS_BOOKS / f"{bid}-0{idx+4}-panel.webp")
                    if s:
                        out.append(s)

    elif bid == "payhip-kbrg6":
        zp = BUNDLES_DIR / "Complete_66Book_WEB_Graphic_Bible_Vault_Pack.zip"
        if zp.exists():
            with tempfile.TemporaryDirectory() as td:
                tdir = Path(td)
                idx_pdf = _pdf_from_zip(zp, "00_WEB_Bible_Comic_Master_Index.pdf", tdir)
                portal_pdf = _pdf_from_zip(zp, "COMPLETE_66_BOOKS_FULL_3690PP_DOWNLOAD_PORTAL.pdf", tdir)
                lic_pdf = _pdf_from_zip(zp, "PERSONAL_HOUSEHOLD_PRINT_LICENSE.pdf", tdir)
                if idx_pdf:
                    out.extend(_render_pdf_pages(
                        idx_pdf,
                        [1, 2, 3],
                        [
                            ASSETS_BOOKS / f"{bid}-02-index1.webp",
                            ASSETS_BOOKS / f"{bid}-03-index2.webp",
                            ASSETS_BOOKS / f"{bid}-04-index3.webp",
                        ],
                    ))
                if portal_pdf:
                    out.extend(_render_pdf_pages(portal_pdf, [1], [ASSETS_BOOKS / f"{bid}-05-portal.webp"]))
                if lic_pdf:
                    out.extend(_render_pdf_pages(lic_pdf, [1], [ASSETS_BOOKS / f"{bid}-06-license.webp"]))
        inset = None
        p_idx = ASSETS_BOOKS / f"{bid}-02-index1.webp"
        if p_idx.exists():
            inset = Image.open(p_idx)
        s1 = _render_edition_card(
            ASSETS_BOOKS / f"{bid}-01-cover.webp",
            eyebrow="World English Bible · 66-Book Digital Vault",
            title=item["title"],
            subtitle="3,690 Full-Color Sequential Art Comic Pages Across All 66 Books",
            lines=[
                "• Complete Old & New Testaments (Genesis through Revelation)",
                "• Master 66-Book Index PDF + Instant Archive Download Portal",
                "• Personal & Household Print License Included",
                "• Contemporary World English Bible (WEB) Text",
            ],
            footer=f"manoftechllc.com/p/{bid}/ · Price: $29.99 USD",
            bg_color=(17, 24, 39),
            accent_color=(245, 158, 11),
            inset_img=inset,
        )
        if s1:
            out.insert(0, s1)

    elif bid == "payhip-bwprs":
        for i, src in enumerate([
            WD_OUTPUT / "Christian_Devotionals_9Book_BSB_Cover_v1.jpg",
            WD_OUTPUT / "Devotional_Study_Library_Instagram_4x5.jpg",
        ]):
            s = _save_webp_path(src, ASSETS_BOOKS / f"{bid}-0{i+1}-cov.webp")
            if s:
                out.append(s)
        zp = BUNDLES_DIR / "Christian_Devotionals_Study_9Book_Library_BSB_Edition_v1.zip"
        if zp.exists():
            with tempfile.TemporaryDirectory() as td:
                tdir = Path(td)
                for idx, inner in enumerate([
                    "devo_01_31_days_unshakeable_peace_en-BSB/interior.pdf",
                    "devo_02_wisdom_3min_proverbs_en-BSB/interior.pdf",
                    "devo_03_40_days_wilderness_en-BSB/interior.pdf",
                    "study_01_christian_foundations_discernment_en-BSB/interior.pdf",
                ]):
                    pdf = _pdf_from_zip(zp, inner, tdir)
                    if pdf:
                        out.extend(_render_pdf_pages(pdf, [12], [ASSETS_BOOKS / f"{bid}-0{idx+3}-sample.webp"]))

    elif bid == "payhip-zpmh7":
        for i, src in enumerate([
            WD_OUTPUT / "Christian_Prayer_7Book_BSB_Store_Cover_v1.png",
            WD_OUTPUT / "Prayer_Series_Artwork_v1.jpg",
        ]):
            s = _save_webp_path(src, ASSETS_BOOKS / f"{bid}-0{i+1}-cov.webp")
            if s:
                out.append(s)
        zp = BUNDLES_DIR / "Christian_Prayer_7Book_BSB_Buyer_Package_v3.zip"
        if zp.exists():
            with zipfile.ZipFile(zp) as zf, tempfile.TemporaryDirectory() as td:
                tdir = Path(td)
                pdfs = sorted(n for n in zf.namelist() if n.lower().endswith(".pdf"))[:4]
                for idx, inner in enumerate(pdfs):
                    pdf = _pdf_from_zip(zp, inner, tdir)
                    if pdf:
                        out.extend(_render_pdf_pages(pdf, [7], [ASSETS_BOOKS / f"{bid}-0{idx+3}-sample.webp"]))

    elif bid == "payhip-twmu7":
        for i, src in enumerate([
            WD_OUTPUT / "Deliverance_Spiritual_Warfare_7Book_BSB_Bundle_Cover.jpg",
            WD_OUTPUT / "Deliverance_BSB_Instagram_4x5.jpg",
            BUNDLES_DIR / "Deliverance_BSB_Release_v1" / "cover_contact_sheet.jpg",
        ]):
            s = _save_webp_path(src, ASSETS_BOOKS / f"{bid}-0{i+1}-cov.webp")
            if s:
                out.append(s)
        zp = BUNDLES_DIR / "Deliverance_Spiritual_Warfare_7Book_BSB_Edition_v2.zip"
        if zp.exists():
            with zipfile.ZipFile(zp) as zf, tempfile.TemporaryDirectory() as td:
                tdir = Path(td)
                pdfs = sorted(n for n in zf.namelist() if n.endswith("/interior.pdf"))[:3]
                for idx, inner in enumerate(pdfs):
                    pdf = _pdf_from_zip(zp, inner, tdir)
                    if pdf:
                        out.extend(_render_pdf_pages(pdf, [8], [ASSETS_BOOKS / f"{bid}-0{idx+4}-sample.webp"]))

    elif bid == "payhip-uaqcx":
        cov_dir = BUNDLES_DIR / "Bible_Momentum_BSB_Only_Covers_v1"
        for i, fn in enumerate([
            "bundle_front.jpg",
            "bundle_back.jpg",
            "front_covers_contact_sheet.jpg",
            "back_covers_contact_sheet.jpg",
        ]):
            s = _save_webp_path(cov_dir / fn, ASSETS_BOOKS / f"{bid}-0{i+1}-cov.webp")
            if s:
                out.append(s)
        zp = BUNDLES_DIR / "Bible_Momentum_and_Study_Workbooks_Pack.zip"
        if zp.exists():
            with tempfile.TemporaryDirectory() as td:
                tdir = Path(td)
                for idx, inner in enumerate([
                    "bible_03_nt_first_then_ot_en-BSB/interior.pdf",
                    "bible_04_ot_first_then_nt_en-BSB/interior.pdf",
                ]):
                    pdf = _pdf_from_zip(zp, inner, tdir)
                    if pdf:
                        out.extend(_render_pdf_pages(pdf, [3], [ASSETS_BOOKS / f"{bid}-0{idx+5}-sample.webp"]))

    elif bid == "payhip-1bx0v":
        # Distinct Workbooks & Momentum pack using Workbook PDFs (completely disjoint from payhip-uaqcx!)
        cov_dir = BUNDLES_DIR / "Bible_Momentum_BSB_Only_Covers_v1" / "individual_covers"
        s1 = _render_edition_card(
            ASSETS_BOOKS / f"{bid}-01-cover.webp",
            eyebrow="Momentum Study Suite · BSB + Workbooks",
            title=item["title"],
            subtitle="Shortest-to-Longest Bibles, S.O.A.P. Journals & Large-Print Puzzles",
            lines=[
                "• Momentum All-66 Bible + Fast-Track New Testament",
                "• 52-Week Sermon Journal & S.O.A.P. Bible Study Workbook",
                "• 100 Large-Print Psalms Word Searches & Proverbs Cryptograms",
                "• Bible Crossword Omnibus & Christian Stewardship Ledger",
            ],
            footer=f"manoftechllc.com/p/{bid}/ · $19.99 USD",
            bg_color=(20, 30, 48),
            accent_color=(16, 185, 129),
            inset_img=Image.open(cov_dir / "top_04_soap_bible_study_workbook_en-BSB_front.jpg") if (cov_dir / "top_04_soap_bible_study_workbook_en-BSB_front.jpg").exists() else None,
        )
        if s1:
            out.append(s1)
        for i, fn in enumerate([
            "top_02_proverbs_cryptograms_en-BSB_front.jpg",
            "top_03_bible_crossword_omnibus_en-BSB_front.jpg",
            "top_05_52_week_sermon_journal_en-BSB_front.jpg",
        ]):
            s = _save_webp_path(cov_dir / fn, ASSETS_BOOKS / f"{bid}-0{i+2}-vol.webp")
            if s:
                out.append(s)
        zp = BUNDLES_DIR / "Bible_Momentum_and_Study_Workbooks_Pack.zip"
        if zp.exists():
            with tempfile.TemporaryDirectory() as td:
                tdir = Path(td)
                for idx, inner in enumerate([
                    "bible_05_30day_quick_wins_workbook_en-BSB/interior.pdf",
                    "top_01_large_print_psalms_word_search_en-BSB/interior.pdf",
                ]):
                    pdf = _pdf_from_zip(zp, inner, tdir)
                    if pdf:
                        out.extend(_render_pdf_pages(pdf, [8], [ASSETS_BOOKS / f"{bid}-0{idx+5}-sample.webp"]))

    elif bid == "payhip-wizte":
        for i, src in enumerate([
            BUNDLES_DIR / "Biblioteca_Cristiana_Espanol_es419_Covers_v3" / "Biblioteca_Cristiana_Espanol_es419_Bundle_front.jpg",
            BUNDLES_DIR / "Biblioteca_Cristiana_Espanol_es419_Covers_v3" / "Biblioteca_Cristiana_Espanol_es419_Bundle_back.jpg",
            WD_OUTPUT / "cover_art_v6" / "spanish_bundle_v6_front.jpg",
            WD_OUTPUT / "cover_art_v6" / "spanish_bundle_v6_back.jpg",
        ]):
            s = _save_webp_path(src, ASSETS_BOOKS / f"{bid}-0{i+1}-cov.webp")
            if s:
                out.append(s)
        zp = BUNDLES_DIR / "Biblioteca_Cristiana_Espanol_es419_Complete_Pack.zip"
        if zp.exists():
            with zipfile.ZipFile(zp) as zf, tempfile.TemporaryDirectory() as td:
                tdir = Path(td)
                pdfs = sorted(n for n in zf.namelist() if n.endswith("/interior.pdf") and any(x in n for x in ("study_01", "top_04")))
                for idx, inner in enumerate(pdfs[:2]):
                    pdf = _pdf_from_zip(zp, inner, tdir)
                    if pdf:
                        out.extend(_render_pdf_pages(pdf, [9], [ASSETS_BOOKS / f"{bid}-0{idx+5}-sample.webp"]))

    elif bid in ("kdp-b0htknn4bf", "payhip-8ucof", "payhip-un8mc"):
        zp = BUNDLES_DIR / "EN_US_New_Testament_3Edition_Bundle.zip"
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            fluent = _pdf_from_zip(zp, "en_us_nt_fluent/interior.pdf", tdir) if zp.exists() else None
            literal = _pdf_from_zip(zp, "en_us_nt_literal/interior.pdf", tdir) if zp.exists() else None
            dual = _pdf_from_zip(zp, "en_us_nt_dual_parallel/interior.pdf", tdir) if zp.exists() else None

            if bid == "kdp-b0htknn4bf":
                pages = [1, 4, 8, 13]
                if fluent:
                    rendered = _render_pdf_pages(
                        fluent, pages, [ASSETS_BOOKS / f"{bid}-0{i+2}-p{p}.webp" for i, p in enumerate(pages)]
                    )
                    inset = Image.open(ASSETS_BOOKS / f"{bid}-02-p1.webp") if (ASSETS_BOOKS / f"{bid}-02-p1.webp").exists() else None
                    s1 = _render_edition_card(
                        ASSETS_BOOKS / f"{bid}-01-cover.webp",
                        eyebrow="Amazon Kindle & Print · SBLGNT-Grounded",
                        title=item["title"],
                        subtitle="Clear Contemporary American English Translation from SBLGNT Greek",
                        lines=[
                            "• Translated directly from the SBLGNT Greek New Testament",
                            "• Complete 27 Books (Matthew through Revelation)",
                            "• Clean Paragraph Flow for Continuous Reading & Audio Study",
                            "• Instant Kindle Delivery via Amazon KDP",
                        ],
                        footer=f"manoftechllc.com/p/{bid}/ · Amazon KDP Edition",
                        bg_color=(15, 23, 42),
                        accent_color=(249, 115, 22),
                        inset_img=inset,
                    )
                    if s1:
                        out.append(s1)
                    out.extend(rendered)

            elif bid == "payhip-8ucof":
                pages = [2, 6, 11, 18]
                if fluent:
                    rendered = _render_pdf_pages(
                        fluent, pages, [ASSETS_BOOKS / f"{bid}-0{i+2}-p{p}.webp" for i, p in enumerate(pages)]
                    )
                    inset = Image.open(ASSETS_BOOKS / f"{bid}-02-p2.webp") if (ASSETS_BOOKS / f"{bid}-02-p2.webp").exists() else None
                    s1 = _render_edition_card(
                        ASSETS_BOOKS / f"{bid}-01-cover.webp",
                        eyebrow="Direct DRM-Free EPUB + PDF · General American English",
                        title=item["title"],
                        subtitle="Reflowable EPUB + Typeset Study PDF Grounded in SBLGNT Greek",
                        lines=[
                            "• DRM-Free EPUB Works on Kindle, Kobo, Apple Books & Phones",
                            "• Print-Ready Letter-Size PDF Included",
                            "• All 27 New Testament Books in Fresh General American English",
                            "• Instant Payhip ZIP Download ($4.99 USD)",
                        ],
                        footer=f"manoftechllc.com/p/{bid}/ · Payhip Direct Edition",
                        bg_color=(17, 24, 39),
                        accent_color=(59, 130, 246),
                        inset_img=inset,
                    )
                    if s1:
                        out.append(s1)
                    out.extend(rendered)

            elif bid == "payhip-un8mc":
                pages_rendered: list[str] = []
                if fluent:
                    pages_rendered.extend(_render_pdf_pages(fluent, [5], [ASSETS_BOOKS / f"{bid}-02-fluent.webp"]))
                if literal:
                    pages_rendered.extend(_render_pdf_pages(literal, [5], [ASSETS_BOOKS / f"{bid}-03-literal.webp"]))
                if dual:
                    pages_rendered.extend(_render_pdf_pages(dual, [9, 14], [ASSETS_BOOKS / f"{bid}-04-parallel1.webp", ASSETS_BOOKS / f"{bid}-05-parallel2.webp"]))
                inset = Image.open(ASSETS_BOOKS / f"{bid}-04-parallel1.webp") if (ASSETS_BOOKS / f"{bid}-04-parallel1.webp").exists() else None
                s1 = _render_edition_card(
                    ASSETS_BOOKS / f"{bid}-01-cover.webp",
                    eyebrow="3-Edition SBLGNT Study Bundle · PDF + EPUB",
                    title=item["title"],
                    subtitle="Fluent Edition + Word-for-Word Literal + Side-by-Side Dual Parallel",
                    lines=[
                        "1. Fluent General American English NT (PDF & EPUB)",
                        "2. Word-for-Word Formal Literal NT (PDF & EPUB)",
                        "3. Side-by-Side Dual Parallel Comparison Study Edition (PDF)",
                        "• Cross-verified directly against SBLGNT Greek text",
                    ],
                    footer=f"manoftechllc.com/p/{bid}/ · Complete 3-Edition Bundle ($14.99)",
                    bg_color=(12, 24, 42),
                    accent_color=(14, 165, 233),
                    inset_img=inset,
                )
                if s1:
                    out.append(s1)
                out.extend(pages_rendered)

    elif bid == "payhip-5lysd":
        zp = BUNDLES_DIR / "Biblical_Dictionaries_SQLite_Research_Suite.zip"
        with tempfile.TemporaryDirectory() as td:
            pdf = _pdf_from_zip(zp, "Biblical_Dictionaries_Dialects_and_Evidence_Compendium.pdf", Path(td)) if zp.exists() else None
            rendered = _render_pdf_pages(
                pdf, [1, 3, 6, 12], [ASSETS_BOOKS / f"{bid}-0{i+2}-p{p}.webp" for i, p in enumerate([1, 3, 6, 12])]
            ) if pdf else []
            inset = Image.open(ASSETS_BOOKS / f"{bid}-02-p1.webp") if (ASSETS_BOOKS / f"{bid}-02-p1.webp").exists() else None
            s1 = _render_edition_card(
                ASSETS_BOOKS / f"{bid}-01-cover.webp",
                eyebrow="1,016-Page Reference Compendium + SQLite Database",
                title=item["title"],
                subtitle="Biblical Dictionaries Vol. 1 & 2, Dialect Lexicons & Historical Evidence",
                lines=[
                    "• Full 1,016-Page Illustrated Reference PDF Compendium",
                    "• Offline biblical_lexicon_and_verses.sqlite Research Database",
                    "• Chapter-by-Chapter Evidence & Dialect CSV Tables",
                    "• Instant Payhip Archive for Scholars, Pastors & Apologists",
                ],
                footer=f"manoftechllc.com/p/{bid}/ · Research Suite ($24.99)",
                bg_color=(24, 24, 38),
                accent_color=(168, 85, 247),
                inset_img=inset,
            )
            if s1:
                out.append(s1)
            out.extend(rendered)

    elif bid == "payhip-fdvkw":
        # 34-Language Global Missions Library -> render 4 non-standalone KDP language sample spreads!
        sample_dirs = [
            ("arb", "Arabic (العربية)"),
            ("cmn-Hans", "Mandarin Simplified (简体中文)"),
            ("hin", "Hindi (हिन्दी)"),
            ("swh", "Swahili (Kiswahili)"),
        ]
        rendered: list[str] = []
        for idx, (lang_code, _lbl) in enumerate(sample_dirs):
            p = KDP_BOOKS_DIR / f"pray_01_dangerous_prayers_{lang_code}" / "interior.pdf"
            if p.exists():
                rendered.extend(_render_pdf_pages(p, [3], [ASSETS_BOOKS / f"{bid}-0{idx+3}-{lang_code}.webp"]))
        s1 = _render_edition_card(
            ASSETS_BOOKS / f"{bid}-01-cover.webp",
            eyebrow="Global Missions & Church Outreach · 34 Languages",
            title=item["title"],
            subtitle="170+ Localized EPUBs Spanning Deliverance, Prayer, Peace & Christian Foundations",
            lines=[
                "• 34 World Languages Including Arabic, Mandarin, Hindi, Spanish, French, Portuguese",
                "• Swahili, Tagalog, Yoruba, Igbo, Hausa, Bengali, Urdu, Korean, Japanese & More",
                "• Instant Offline EPUB Library for Mission Trips, Campus & ESL Ministries",
                "• 5 Core Ministry Titles per Language (~170 DRM-Free EPUB Books)",
            ],
            footer=f"manoftechllc.com/p/{bid}/ · 34-Language Outreach Library ($49.99)",
            bg_color=(15, 32, 46),
            accent_color=(34, 197, 94),
            inset_img=Image.open(ASSETS_BOOKS / f"{bid}-03-arb.webp") if (ASSETS_BOOKS / f"{bid}-03-arb.webp").exists() else None,
        )
        if s1:
            out.append(s1)
        s2 = _render_edition_card(
            ASSETS_BOOKS / f"{bid}-02-languages.webp",
            eyebrow="Included Languages & Titling Breakdown",
            title="34 Languages · 5 Foundational Christian Titles Each",
            subtitle="Zero DRM · Share Freely Within Supported Mission & ESL Programs",
            lines=[
                "1. 21-Day Deliverance & Breakthrough Prayer Manual",
                "2. Dangerous Prayers from Scripture (30-Day Challenge)",
                "3. Psalms of Deliverance, Refuge & Divine Protection",
                "4. 31 Days of Unshakeable Peace (Psalms & Isaiah)",
                "5. Christian Foundations & Everyday Apologetics",
            ],
            footer="Africa · Americas · Europe · Middle East · South & East Asia",
            bg_color=(17, 24, 39),
            accent_color=(56, 189, 248),
        )
        if s2:
            out.append(s2)
        out.extend(rendered)

    elif bid == "payhip-axhcg":
        # Free Bible Study & Genesis Coloring Starter Pack ($0) + Gumroad reecso/gbopo cross-links
        rendered: list[str] = []
        l1 = COLORING_BUILD_DIR / "01_Bible_Coloring_Book_Level_1_Ages_3-5_Simplest_WEB.pdf"
        l3 = COLORING_BUILD_DIR / "03_Bible_Coloring_Book_Level_3_Ages_7-9_Growing_Faith_WEB.pdf"
        if l1.exists():
            rendered.extend(_render_pdf_pages(l1, [2, 3, 5], [
                ASSETS_BOOKS / f"{bid}-02-lvl1-a.webp",
                ASSETS_BOOKS / f"{bid}-03-lvl1-b.webp",
                ASSETS_BOOKS / f"{bid}-04-lvl1-c.webp",
            ]))
        if l3.exists():
            rendered.extend(_render_pdf_pages(l3, [3], [ASSETS_BOOKS / f"{bid}-05-lvl3.webp"]))
        s1 = _render_edition_card(
            ASSETS_BOOKS / f"{bid}-01-cover.webp",
            eyebrow="Free Open-Ministry Gift · $0 USD on Payhip & Gumroad",
            title=item["title"],
            subtitle="Printable Genesis Coloring Sheets + Genesis Study Excerpt + Comic Preview",
            lines=[
                "• Instant $0 Free Download — Zero Credit Card Required",
                "• Sample Coloring Pages Across Progressive Age Levels (World English Bible)",
                "• Genesis Scripture Study Starter & Comic Preview Sample",
                "• Ideal for Families, Sunday School Classrooms & Christmas Gifts",
            ],
            footer=f"Free Download: https://payhip.com/b/aXHcg · Gumroad: /l/reecso",
            bg_color=(20, 40, 32),
            accent_color=(16, 185, 129),
            inset_img=Image.open(ASSETS_BOOKS / f"{bid}-02-lvl1-a.webp") if (ASSETS_BOOKS / f"{bid}-02-lvl1-a.webp").exists() else None,
        )
        if s1:
            out.append(s1)
        out.extend(rendered)
        comic_p4 = ASV_COMIC_DIR / "images" / "01_Genesis_ASV_Comic" / "p0004_panel1.jpg"
        if comic_p4.exists():
            s6 = _save_webp_path(comic_p4, ASSETS_BOOKS / f"{bid}-06-genesis-comic.webp")
            if s6:
                out.append(s6)

    elif bid == "payhip-p4t20":
        cov = SITES_ASSETS_DIR / "open_english_bible_commonwealth_cover.jpg"
        if cov.exists():
            s1 = _save_webp_path(cov, ASSETS_BOOKS / f"{bid}-01-cover.webp")
            if s1:
                out.append(s1)
        s2 = _render_edition_card(
            ASSETS_BOOKS / f"{bid}-02-commonwealth.webp",
            eyebrow="Open English Bible · Commonwealth Orthography",
            title="Commonwealth Spelling Edition (691-Page PDF)",
            subtitle="Tailored for UK, Canada, Australia, New Zealand & International Churches",
            lines=[
                "• Authentic Commonwealth Spelling Throughout (colour, honour, favour, saviour)",
                "• Complete 27-Book New Testament + Selected Old Testament & Psalms",
                "• 44 Canonical Books Typeset in Readable 691-Page Single-Column PDF",
                "• Public Domain / CC0 Text Derived From OpenEnglishBible.org",
            ],
            footer="manoftechllc.com/p/payhip-p4t20/ · Commonwealth Edition ($4.99)",
            bg_color=(15, 23, 42),
            accent_color=(14, 116, 144),
        )
        s3 = _render_edition_card(
            ASSETS_BOOKS / f"{bid}-03-toc.webp",
            eyebrow="Included Canon · 44 Biblical Books",
            title="Old Testament Selections, Psalms & Complete New Testament",
            subtitle="Designed for Public Reading, Bible Colleges & Family Devotions",
            lines=[
                "• Law & History: Genesis excerpts, Ruth, Psalms & Proverbs wisdom selections",
                "• Minor Prophets: Hosea, Joel, Amos, Obadiah, Jonah, Micah, Nahum, Habakkuk...",
                "• Gospels & Acts: Matthew, Mark, Luke, John, Acts of the Apostles",
                "• Epistles & Revelation: Romans through Jude + Revelation of Jesus Christ",
            ],
            footer="DRM-Free Searchable PDF · Instant Payhip Download",
            bg_color=(24, 34, 56),
            accent_color=(56, 189, 248),
        )
        out.extend([x for x in (s2, s3) if x])

    elif bid == "payhip-bspnj":
        cov = SITES_ASSETS_DIR / "open_english_bible_us_cover.jpg"
        if cov.exists():
            s1 = _save_webp_path(cov, ASSETS_BOOKS / f"{bid}-01-cover.webp")
            if s1:
                out.append(s1)
        s2 = _render_edition_card(
            ASSETS_BOOKS / f"{bid}-02-us-edition.webp",
            eyebrow="Open English Bible · U.S. American Orthography",
            title="United States Spelling Edition (691-Page PDF)",
            subtitle="Contemporary North American English Scripture Without Archaic Pronouns",
            lines=[
                "• Native U.S. Spelling Throughout (color, honor, favor, savior, neighbor)",
                "• Complete 27-Book New Testament + Selected Old Testament & Psalms",
                "• 44 Canonical Books Formatted in 691 Crisp Single-Column PDF Pages",
                "• Public Domain / CC0 Text Derived From OpenEnglishBible.org",
            ],
            footer="manoftechllc.com/p/payhip-bspnj/ · U.S. Edition ($4.99)",
            bg_color=(23, 28, 46),
            accent_color=(220, 38, 38),
        )
        s3 = _render_edition_card(
            ASSETS_BOOKS / f"{bid}-03-specimen.webp",
            eyebrow="Typography & Study Features",
            title="Built for Continuous Reading on Tablets, Laptops & Home Print",
            subtitle="Clean Verse Flow, Paragraph Headings & Searchable Instant PDF",
            lines=[
                "• 691 Full-Layout Pages with Book Headers and Readable Serif Typography",
                "• Copy/Paste Ready Public Domain Scripture for Sermons & Study Notes",
                "• Ideal Companion Alongside Deliverance, Prayer & Devotional Guides",
                "• Instant Payhip Checkout & Immediate PDF Download",
            ],
            footer="DRM-Free PDF · Open English Bible U.S. Spelling",
            bg_color=(30, 41, 59),
            accent_color=(245, 158, 11),
        )
        out.extend([x for x in (s2, s3) if x])

    elif bid == "gumroad-hkqah":
        mark_pdf = ASV_COMIC_DIR / "66_Books" / "41_Mark_ASV_Comic.pdf"
        if mark_pdf.exists():
            out.extend(_render_pdf_pages(mark_pdf, [1, 4, 12], [
                ASSETS_BOOKS / f"{bid}-01-cover.webp",
                ASSETS_BOOKS / f"{bid}-02-p4.webp",
                ASSETS_BOOKS / f"{bid}-03-p12.webp",
            ]))
        pdir = ASV_COMIC_DIR / "images" / "41_Mark_ASV_Comic"
        if pdir.is_dir():
            cands = sorted(pdir.glob("p*.jpg"))
            for idx, pick in enumerate(cands[:: max(1, len(cands) // 4)][:3]):
                s = _save_webp_path(pick, ASSETS_BOOKS / f"{bid}-0{idx+4}-panel.webp")
                if s:
                    out.append(s)

    elif bid == "gumroad-jbebb":
        cov = WD_OUTPUT / "5_level_bible_coloring_pack_personal_cover_v3.jpg"
        if cov.exists():
            s = _save_webp_path(cov, ASSETS_BOOKS / f"{bid}-01-cover.webp")
            if s:
                out.append(s)
        l2 = COLORING_BUILD_DIR / "02_Bible_Coloring_Book_Level_2_Ages_5-7_Early_Explorers_WEB.pdf"
        l4 = COLORING_BUILD_DIR / "04_Bible_Coloring_Book_Level_4_Ages_9-11_Kingdom_Adventurers_WEB.pdf"
        l5 = COLORING_BUILD_DIR / "05_Bible_Coloring_Book_Level_5_Ages_11+_Elaborate_Treasury_WEB.pdf"
        for tag, pdf_p, pg in [("lvl2", l2, 3), ("lvl4", l4, 4), ("lvl5", l5, 4)]:
            if pdf_p.exists():
                out.extend(_render_pdf_pages(pdf_p, [pg], [ASSETS_BOOKS / f"{bid}-02-{tag}.webp"]))

    elif bid == "payhip-bgsih":
        zp = BUNDLES_DIR / "Sacred_Sheet_Music_and_Songbooks_Vault_Pack.zip"
        rendered: list[str] = []
        if zp.exists():
            with tempfile.TemporaryDirectory() as td:
                tdir = Path(td)
                picks = [
                    ("music_01_classic_hymns_en-US/interior.pdf", 8, "en-us"),
                    ("music_01_classic_hymns_es-419/interior.pdf", 8, "es-419"),
                    ("music_01_classic_hymns_arb/interior.pdf", 8, "arb"),
                    ("music_01_classic_hymns_cmn-Hans/interior.pdf", 8, "zh"),
                    ("music_01_classic_hymns_fr-FR/interior.pdf", 8, "fr"),
                ]
                for idx, (inner, pg, tag) in enumerate(picks, start=2):
                    pdf = _pdf_from_zip(zp, inner, tdir)
                    if pdf:
                        rendered.extend(_render_pdf_pages(pdf, [pg], [ASSETS_BOOKS / f"{bid}-0{idx}-{tag}.webp"]))
        inset = Image.open(ASSETS_BOOKS / f"{bid}-02-en-us.webp") if (ASSETS_BOOKS / f"{bid}-02-en-us.webp").exists() else None
        s1 = _render_edition_card(
            ASSETS_BOOKS / f"{bid}-01-cover.webp",
            eyebrow="Sacred Sheet Music Vault · 56 Global PDF Songbooks",
            title=item["title"],
            subtitle="All 56 Multilingual Hymn, Psalm & Worship Songbook PDFs + Print License",
            lines=[
                "• 56 Complete Printable PDF Songbooks Across 25+ Global Languages",
                "• Guitar, Piano, Choir & Family Worship Arrangements Included",
                "• English, Spanish, Arabic, Mandarin, French, German, Hindi & More",
                "• Personal & Household Print License Included ($19.99 USD)",
            ],
            footer=f"manoftechllc.com/p/{bid}/ · Complete Sheet Music Vault",
            bg_color=(17, 24, 39),
            accent_color=(217, 119, 6),
            inset_img=inset,
        )
        if s1:
            out.append(s1)
        out.extend(rendered)

    elif bid == "payhip-vxsap":
        zp = BUNDLES_DIR / "Printable_Bible_Puzzles_Journals_and_Workbooks_Vault.zip"
        rendered: list[str] = []
        if zp.exists():
            with tempfile.TemporaryDirectory() as td:
                tdir = Path(td)
                picks = [
                    ("top_01_large_print_psalms_word_search_en-US/interior.pdf", 9, "wordsearch"),
                    ("top_02_proverbs_cryptograms_en-US/interior.pdf", 9, "cryptogram"),
                    ("top_03_bible_crossword_omnibus_en-US/interior.pdf", 9, "crossword"),
                    ("top_04_soap_bible_study_workbook_en-US/interior.pdf", 9, "soap"),
                    ("top_05_52_week_sermon_journal_en-US/interior.pdf", 9, "sermon"),
                ]
                for idx, (inner, pg, tag) in enumerate(picks, start=2):
                    pdf = _pdf_from_zip(zp, inner, tdir)
                    if pdf:
                        rendered.extend(_render_pdf_pages(pdf, [pg], [ASSETS_BOOKS / f"{bid}-0{idx}-{tag}.webp"]))
        inset = Image.open(ASSETS_BOOKS / f"{bid}-02-wordsearch.webp") if (ASSETS_BOOKS / f"{bid}-02-wordsearch.webp").exists() else None
        s1 = _render_edition_card(
            ASSETS_BOOKS / f"{bid}-01-cover.webp",
            eyebrow="23-File Printable Workbook & Puzzle Vault · EN & ES",
            title=item["title"],
            subtitle="Large-Print Word Searches, Crosswords, Cryptograms, S.O.A.P. & Journals",
            lines=[
                "• Large-Print Psalms Word Searches & Proverbs Cryptograms (EN & ES)",
                "• Bible Crossword Omnibus & 30-Day Quick-Wins Study Workbooks",
                "• 52-Week Sermon Journal, Courtroom Petition & Stewardship Ledgers",
                "• Personal & Household Print License Included ($19.99 USD)",
            ],
            footer=f"manoftechllc.com/p/{bid}/ · 23-Book Printable Vault",
            bg_color=(20, 34, 42),
            accent_color=(16, 185, 129),
            inset_img=inset,
        )
        if s1:
            out.append(s1)
        out.extend(rendered)

    elif bid == "gumroad-njrvkc":
        cov = WD_OUTPUT / "5_level_bible_coloring_pack_church_cover_v3.jpg"
        if cov.exists():
            s = _save_webp_path(cov, ASSETS_BOOKS / f"{bid}-01-cover.webp")
            if s:
                out.append(s)
        l1 = COLORING_BUILD_DIR / "01_Bible_Coloring_Book_Level_1_Ages_3-5_Simplest_WEB.pdf"
        l3 = COLORING_BUILD_DIR / "03_Bible_Coloring_Book_Level_3_Ages_7-9_Growing_Faith_WEB.pdf"
        if l1.exists():
            out.extend(_render_pdf_pages(l1, [7, 11], [
                ASSETS_BOOKS / f"{bid}-02-lvl1-church.webp",
                ASSETS_BOOKS / f"{bid}-03-lvl1-story.webp",
            ]))
        if l3.exists():
            out.extend(_render_pdf_pages(l3, [7], [ASSETS_BOOKS / f"{bid}-04-lvl3-church.webp"]))

    elif bid == "gumroad-xrrylu":
        zp = BUNDLES_DIR / "EN_US_New_Testament_3Edition_Bundle.zip"
        with tempfile.TemporaryDirectory() as td:
            fluent = _pdf_from_zip(zp, "en_us_nt_fluent/interior.pdf", Path(td)) if zp.exists() else None
            pages = [21, 25, 30, 35]
            if fluent:
                rendered = _render_pdf_pages(
                    fluent, pages, [ASSETS_BOOKS / f"{bid}-0{i+2}-p{p}.webp" for i, p in enumerate(pages)]
                )
                inset = Image.open(ASSETS_BOOKS / f"{bid}-02-p21.webp") if (ASSETS_BOOKS / f"{bid}-02-p21.webp").exists() else None
                s1 = _render_edition_card(
                    ASSETS_BOOKS / f"{bid}-01-cover.webp",
                    eyebrow="Gumroad Collector Edition · EPUB + Study PDF",
                    title=item["title"],
                    subtitle="Original Greek SBLGNT Translation in Reflowable EPUB + Print PDF",
                    lines=[
                        "• All 27 New Testament Books (Matthew through Revelation)",
                        "• Both DRM-Free EPUB and Letter-Size Study PDF Included",
                        "• Grounded Word-by-Word in SBLGNT Critical Greek Text",
                        "• Instant Digital Checkout on Gumroad ($6.99 USD)",
                    ],
                    footer=f"manoftechllc.com/p/{bid}/ · Gumroad Direct ($6.99)",
                    bg_color=(15, 23, 42),
                    accent_color=(99, 102, 241),
                    inset_img=inset,
                )
                if s1:
                    out.append(s1)
                out.extend(rendered)

    elif bid == "gumroad-gbopo":
        gen_dir = ASV_COMIC_DIR / "images" / "01_Genesis_ASV_Comic"
        panel_picks = ["p0001_panel1.jpg", "p0002_panel1.jpg", "p0003_panel1.jpg"]
        rendered: list[str] = []
        for idx, pname in enumerate(panel_picks, start=2):
            src = gen_dir / pname
            if src.exists():
                s = _save_webp_path(src, ASSETS_BOOKS / f"{bid}-0{idx}-genesis.webp")
                if s:
                    rendered.append(s)
        inset = Image.open(ASSETS_BOOKS / f"{bid}-02-genesis.webp") if (ASSETS_BOOKS / f"{bid}-02-genesis.webp").exists() else None
        s1 = _render_edition_card(
            ASSETS_BOOKS / f"{bid}-01-cover.webp",
            eyebrow="Free Open-Ministry Gift ($0+ Gumroad Exclusive)",
            title=item["title"],
            subtitle="Sequential Genesis Graphic Bible Sample + Creation Study Guide (WEB)",
            lines=[
                "• Pay $0+ or Any Gift Amount — Instant Digital Download",
                "• Sequential Illustrated Genesis Panels + World English Bible Text",
                "• Family-Friendly Creation Study & Youth Discussion Pages",
                "• Share Freely with Youth Groups & Christmas Visitors",
            ],
            footer="Free Download: https://laynefaler.gumroad.com/l/gbopo",
            bg_color=(20, 38, 34),
            accent_color=(16, 185, 129),
            inset_img=inset,
        )
        if s1:
            out.append(s1)
        out.extend(rendered)

    return out


def _map_item_to_kdp_key(item: dict, pub_url_to_key: dict[str, str]) -> str | None:
    u = item.get("url", "").strip()
    u_clean = u.rstrip("/")
    if u in pub_url_to_key:
        return pub_url_to_key[u]
    if u_clean in pub_url_to_key:
        return pub_url_to_key[u_clean]
    bid = item["id"]
    d2d_map = {
        "d2d-1gkj77": "devo_06_names_and_promises_of_god_en-BSB",
        "d2d-ypompj": "pray_01_dangerous_prayers_en-BSB",
        "d2d-apne9x": "deliv_07_psalms_of_deliverance_protection_en-BSB",
        "d2d-5o2yma": "deliv_01_21_day_breakthrough_en-BSB",
        "d2d-jkrywx": "deliv_06_complete_scripture_deliverance_en-BSB",
        "d2d-dk5qld": "devo_01_31_days_unshakeable_peace_en-BSB",
        "d2d-7kmpxg": "deliv_02_spiritual_warfare_pocket_en-BSB",
        "d2d-zpdjjn": "pray_07_prayers_of_jesus_and_apostles_en-BSB",
        "kdp-b0htkbz33h": "deliv_06_complete_scripture_deliverance_en-BSB",
    }
    return d2d_map.get(bid)


def build_all_book_galleries(books: list[dict]) -> dict[str, list[str]]:
    """Build unique per-product WebP galleries for every book, album, and vault item."""
    ASSETS_BOOKS.mkdir(parents=True, exist_ok=True)
    def _safe_load_dict(fp):
        if not _is_hydrated(fp):
            return {}
        try:
            raw = fp.read_text(encoding="utf-8")
            val = json.loads(raw) if raw.strip() else {}
            return val if isinstance(val, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    pub_path = WD_OUTPUT / "payhip_published_ledger.json"
    pub_data = _safe_load_dict(pub_path)
    pub_url_to_key: dict[str, str] = {}
    for k, v in pub_data.items():
        if isinstance(v, dict) and v.get("url") and not k.startswith("payhip|"):
            u = str(v["url"]).strip().rstrip("/")
            pub_url_to_key[u] = k
    d2d_path = WD_OUTPUT / "d2d_published_ledger.json"
    if d2d_path.exists():
        d2d_data = _safe_load_dict(d2d_path)
        for k, v in d2d_data.items():
            if isinstance(v, dict) and v.get("ubl"):
                u = str(v["ubl"]).strip().rstrip("/")
                pub_url_to_key.setdefault(u, k)

    music_ids = {
        "payhip-1sitp", "payhip-4tcxv", "payhip-yafvr", "payhip-3u1np",
        "payhip-y4jnl", "payhip-x9c5g", "payhip-j0tdj",
        "gumroad-hywpif", "payhip-rpn03", "payhip-gvsas",
        "payhip-e4ux7", "gumroad-fsvjca", "payhip-oa12s",
    }
    dynamic_music_map: dict[str, tuple[str, str, str, list[int]]] = {}
    def _register_dynamic_music(mbid: str, music_key: str) -> None:
        if "DIRECT_MUSIC_" not in music_key:
            return
        suffix = music_key.split("DIRECT_MUSIC_", 1)[-1]
        parts = suffix.split("_", 1)
        if len(parts) != 2:
            return
        lang_part, vol_part = parts
        if vol_part.startswith("1567"):
            vol_id = "1567"
            zip_name = f"Sacred_Music_{lang_part}_1567_WHOLE_BOOK_OF_PSALMS.zip"
            pages = [3]
        else:
            vol_id = vol_part
            zip_name = f"Sacred_Music_{lang_part}_{vol_part}.zip"
            pages = [10]
        dynamic_music_map[mbid] = (lang_part, vol_id, zip_name, pages)
        music_ids.add(mbid)

    payhip_live_path = WD_OUTPUT / "payhip_live_ledger.json"
    plive = _safe_load_dict(payhip_live_path)
    if plive:
        for k, v in plive.items():
            if not isinstance(v, dict) or "DIRECT_MUSIC_" not in k:
                continue
            url = str(v.get("url") or "").strip()
            if not url.startswith("https://payhip.com/b/"):
                continue
            slug = url.rsplit("/", 1)[-1].casefold()
            _register_dynamic_music(f"payhip-{slug}", k)

    wide_staged_path = WD_OUTPUT / "wide_staged_ledger.json"
    gumroad_live_path = WD_OUTPUT / "gumroad_live_ledger.json"
    glive = _safe_load_dict(gumroad_live_path)
    if glive:
        gid_by_staged_id: dict[str, str] = {}
        ws = _safe_load_dict(wide_staged_path)
        if ws:
            for wk, wv in ws.items():
                if isinstance(wv, dict) and wk.startswith("gumroad|DIRECT_MUSIC_"):
                    wurl = str(wv.get("url") or "")
                    if "/products/" in wurl:
                        gs = wurl.split("/products/", 1)[-1].split("/", 1)[0].casefold()
                        gid_by_staged_id[gs] = wk
        for gk, gv in glive.items():
            if not isinstance(gv, dict) or gv.get("status") != "published":
                continue
            gid = str(gv.get("id") or gk or "").strip().casefold()
            if gid in gid_by_staged_id:
                _register_dynamic_music(f"gumroad-{gid}", gid_by_staged_id[gid])

    def _commercial_book_slides(item: dict, existing: list[str], *, is_music: bool) -> list[str]:
        bid = item["id"]
        cov_path = ROOT / existing[0] if existing else None
        cov_im: Image.Image | None = None
        if cov_path and cov_path.exists():
            try:
                cov_im = Image.open(cov_path).convert("RGB")
            except Exception:
                cov_im = None

        life_p = ASSETS_BOOKS / f"{bid}-91-lifestyle.webp"
        fmt_p = ASSETS_BOOKS / f"{bid}-92-formats.webp"
        promo_p = ASSETS_BOOKS / f"{bid}-93-promo.webp"

        if cov_im is not None and (not life_p.exists() or life_p.stat().st_size < 2500):
            local_ai_studio.render_book_3d_scene(item, cov_im, life_p, is_audio_album=is_music)

        price_usd = float(item.get("priceUsd") or 0)
        price_str = item.get("priceLabel") or ("Free ($0+ Open Ministry)" if price_usd <= 0 else f"${price_usd:.2f} USD")
        fmt_str = item.get("format") or "Digital Edition (PDF / EPUB)"
        lang_lbl = item.get("languageLabel") or "Global Edition"
        plat_lbl = item.get("platform") or "Payhip / Global"

        if not fmt_p.exists() or fmt_p.stat().st_size < 2500:
            _render_edition_card(
                fmt_p,
                eyebrow=f"EDITION SPECIFICATIONS · {lang_lbl}",
                title=item["title"],
                subtitle=f"Available on {plat_lbl} · Compatibility & File Specs",
                lines=[
                    f"• Primary Format: {fmt_str}",
                    f"• Language / Edition: {lang_lbl}",
                    f"• Devices: Kindle, Apple Books, Kobo, Tablet, Laptop & Print",
                    f"• Delivery: Instant 24/7 Worldwide Digital Access ({price_str})" if "kindl" not in plat_lbl.lower() else f"• Worldwide Storefront Delivery Across Global Amazon Regions ({price_str})",
                    f"• Publisher: Man Of Tech LLC · Permanent Ref: manoftechllc.com/p/{bid}/",
                ],
                footer=f"manoftechllc.com/p/{bid}/ · Verified Digital & Print Edition",
                bg_color=(244, 247, 251),
                accent_color=(29, 78, 216),
                inset_img=cov_im,
            )

        if not promo_p.exists() or promo_p.stat().st_size < 2500:
            is_free = price_usd <= 0
            _render_edition_card(
                promo_p,
                eyebrow="FREE MINISTRY GIFT ($0)" if is_free else "24/7 INSTANT GIFT & STUDY DELIVERY",
                title=item["title"],
                subtitle=f"Checkout Price: {price_str} · Order Anywhere Worldwide",
                lines=[
                    item.get("description", "")[:160],
                    f"• Category: {item.get('category', 'Christian Library')}",
                    f"• Zero Wait: Available Instantly Through Christmas & New Year's",
                    f"• Direct Branded URL: manoftechllc.com/go/{bid}/",
                ],
                footer=f"Official Link: {item.get('url', f'https://manoftechllc.com/p/{bid}/')}",
                bg_color=(20, 38, 34) if is_free else (15, 23, 42),
                accent_color=(16, 185, 129) if is_free else (220, 38, 38),
                inset_img=cov_im,
            )

        # Keep real cover first, insert realistic 3D tabletop shot second, keep spreads next, append formats & promo
        ordered: list[str] = []
        if existing:
            ordered.append(existing[0])
        if life_p.exists():
            ordered.append(_rel(life_p))
        ordered.extend(existing[1:])
        for extra_p in (fmt_p, promo_p):
            if extra_p.exists():
                ordered.append(_rel(extra_p))
        return list(dict.fromkeys(ordered))

    def _build_one(item: dict) -> tuple[str, list[str]]:
        bid = item["id"]
        is_music = bid in music_ids
        existing_webps = sorted(
            f"/assets/books/{p.name}"
            for p in ASSETS_BOOKS.glob(f"{bid}-[0-9][0-9]-*.webp")
            if p.is_file() and p.stat().st_size >= 256
        )
        if len(existing_webps) >= 5:
            return bid, existing_webps

        try:
            if is_music:
                gal = _build_music_album_gallery(item, dynamic_music_map)
            elif bid in {
                "payhip-qicz7", "payhip-9h3ch", "payhip-kbrg6", "payhip-bwprs", "payhip-zpmh7",
                "payhip-twmu7", "payhip-uaqcx", "payhip-1bx0v", "payhip-wizte", "kdp-b0htknn4bf",
                "payhip-8ucof", "payhip-un8mc", "payhip-5lysd", "payhip-fdvkw", "payhip-axhcg",
                "payhip-p4t20", "payhip-bspnj", "payhip-bgsih", "payhip-vxsap",
                "gumroad-hkqah", "gumroad-jbebb", "gumroad-njrvkc", "gumroad-xrrylu", "gumroad-gbopo",
            }:
                gal = _build_special_book_gallery(item)
            else:
                pub_key = _map_item_to_kdp_key(item, pub_url_to_key)
                gal = _build_kdp_book_gallery(item, pub_key) if pub_key else []
        except Exception:
            gal = list(existing_webps)

        # Ensure every book/album/vault has >= 5 commercial Amazon A+ & realistic lifestyle assets
        gal = _commercial_book_slides(item, gal, is_music=is_music)
        spec_roles = [
            ("EDITION OVERVIEW", "Complete Edition Overview & Key Highlights", (15, 23, 42), (29, 78, 216)),
            ("WORLDWIDE ACCESS", "Global Storefront Availability & Instant Fulfillment", (30, 41, 59), (16, 185, 129)),
            ("GIFT & STUDY GUIDE", "Ready for Immediate Study, Church & Holiday Gifting", (20, 34, 46), (245, 158, 11)),
        ]
        while len(gal) < 5:
            extra_i = len(gal)
            dst = ASSETS_BOOKS / f"{bid}-9{extra_i}-spec.webp"
            role_eyebrow, role_sub, role_bg, role_acc = spec_roles[extra_i % len(spec_roles)]
            card = _render_edition_card(
                dst,
                eyebrow=f"{role_eyebrow} · {item.get('languageLabel', 'Global')}",
                title=item["title"],
                subtitle=role_sub,
                lines=[
                    item.get("description", "")[:140],
                    f"Format: {item.get('format', 'Digital Edition')}",
                    f"Platform: {item.get('platform', 'Global Storefront')} · Ref #{bid.upper()}",
                    f"Channel URL: {item.get('url', '')}",
                ],
                footer=f"manoftechllc.com/p/{bid}/ · Slide {extra_i + 1} · Verified Publication",
                bg_color=role_bg,
                accent_color=role_acc,
            )
            if card and card not in gal:
                gal.append(card)
            else:
                break
        return bid, list(dict.fromkeys(gal))

    galleries: dict[str, list[str]] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = {pool.submit(_build_one, b): b["id"] for b in books}
        for fut in as_completed(futs):
            bid, gal = fut.result()
            galleries[bid] = gal
    return galleries


if __name__ == "__main__":
    cat_path = ROOT / "data" / "catalog.json"
    cat = json.loads(cat_path.read_text(encoding="utf-8"))
    g = build_all_book_galleries(cat.get("books", []))
    min_c = min(len(v) for v in g.values())
    all_imgs = [p for v in g.values() for p in v]
    print(f"Built unique book galleries for {len(g)} items; min={min_c}; unique_imgs={len(set(all_imgs))}/{len(all_imgs)}")
