#!/usr/bin/env python3
"""Build rich WebP multi-image slide galleries for every Man Of Tech LLC product."""

from __future__ import annotations

import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
import local_ai_studio  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
ASSETS_SOFTWARE = ASSETS / "software"
ASSETS_BOOKS = ASSETS / "books"
ASSETS_PRINTS = ASSETS / "prints"
ASSETS_STUDIO = ASSETS / "studio"

SAGE_PUBLIC = Path.home() / "GitHub" / "sage-ai" / "ai-platform" / "frontend" / "public"
SAGE_ASSETS = Path.home() / "GitHub" / "sage-ai" / "ai-platform" / "frontend" / "assets"
SAGE_INTEGRATIONS = Path.home() / "GitHub" / "sage-ai" / "ai-platform" / "integrations"
SAGE_DESKTOP_ICON = Path.home() / "GitHub" / "sage-ai" / "ai-platform" / "desktop" / "build" / "icon.png"

STUDY_DIR = Path.home() / "Documents" / "GitHub" / "AI-Study-Assisstance"
JOB_DIR = Path.home() / "Documents" / "GitHub" / "AI-Job-Autofill"
VERSE_DIR = Path.home() / "Documents" / "GitHub" / "verse-finder" / "platform" / "frontend" / "public"

BOOKS_BASE = Path.home() / "Desktop" / "A Follower of Christ"
MASTERS_DIR = BOOKS_BASE / "Publishing_Pipelines" / "books" / "cover_art_masters_localized"
ES419_MASTERS_DIR = MASTERS_DIR / "es419_kdp_v3"
ENBSB_WRAPS = BOOKS_BASE / "Publishing_Pipelines" / "books" / "output" / "enbsb_kdp_cover_refresh_v3_2026-12-02"
ES419_WRAPS = BOOKS_BASE / "Publishing_Pipelines" / "books" / "output" / "es419_kdp_cover_refresh_v3_2026-12-02"
STAGED_KDP = BOOKS_BASE / "Publishing_Pipelines" / "books" / "staged_kdp"
WIDE_OUT = BOOKS_BASE / "Publishing_Pipelines" / "wide_digital" / "output"
AUTO_STATE = BOOKS_BASE / "Publishing_Pipelines" / "automation_state"
SITES_ASSETS = BOOKS_BASE / "Sites" / "afollower-books" / "dist" / "assets"
COMIC_SAMPLES = BOOKS_BASE / "ASV Bible Comic Book" / "images" / "01_Genesis_ASV_Comic"

STUDIO_DIR = Path.home() / "Documents" / "3-D Printed Items" / "3d_print_shop" / "marketing_assets" / "studio_renders"


SCRIPT_MTIME = Path(__file__).stat().st_mtime


def _is_hydrated(p: Path | None) -> bool:
    if p is None:
        return False
    try:
        st = p.lstat()
        return p.exists() and (getattr(st, "st_flags", 0) & 0x40000000) == 0
    except OSError:
        return False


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


def save_webp(src: Path, out: Path, max_dim: tuple[int, int] = (960, 960), quality: int = 80) -> str | None:
    if not _is_hydrated(src):
        return out.resolve().relative_to(ROOT).as_posix() if (out.exists() and out.stat().st_size > 1500) else None
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists() or src.stat().st_mtime > out.stat().st_mtime:
        with Image.open(src) as im:
            rgb = im.convert("RGB") if im.mode in ("P", "LA", "CMYK") else (im.convert("RGBA") if im.mode != "RGBA" and "transparency" in im.info else im)
            rgb.thumbnail(max_dim, Image.Resampling.LANCZOS)
            local_ai_studio.atomic_save_webp(rgb, out, quality=quality, method=4)
    return out.resolve().relative_to(ROOT).as_posix()


def download_webp(url: str, out: Path, max_dim: tuple[int, int] = (960, 960)) -> str | None:
    if out.exists() and out.stat().st_size > 1000:
        return out.resolve().relative_to(ROOT).as_posix()
    out.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status != 200:
                return None
            tmp = out.with_suffix(".tmp")
            tmp.write_bytes(resp.read())
            res = save_webp(tmp, out, max_dim=max_dim, quality=82)
            tmp.unlink(missing_ok=True)
            return res
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError):
        return None


def extract_video_frames(mp4: Path, prefix: str, timestamps: tuple[str, ...] = ("0.6", "2.2", "3.8")) -> list[str]:
    if not mp4.exists():
        return []
    ASSETS_SOFTWARE.mkdir(parents=True, exist_ok=True)
    results: list[str] = []
    for idx, ts in enumerate(timestamps, start=1):
        out = ASSETS_SOFTWARE / f"{prefix}-{idx}.webp"
        if not out.exists() or mp4.stat().st_mtime > out.stat().st_mtime:
            tmp_png = ASSETS_SOFTWARE / f"{prefix}-{idx}.tmp.png"
            cmd = [
                "/usr/local/bin/ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-ss",
                ts,
                "-i",
                str(mp4),
                "-frames:v",
                "1",
                "-vf",
                "scale='min(960,iw)':-2",
                str(tmp_png),
            ]
            subprocess.run(cmd, check=False)
            if tmp_png.exists():
                save_webp(tmp_png, out, max_dim=(960, 720), quality=80)
                tmp_png.unlink(missing_ok=True)
        if out.exists() and out.stat().st_size > 500:
            results.append(out.relative_to(ROOT).as_posix())
    return results


def _trim_words(text: str, max_chars: int = 120) -> str:
    clean = " ".join(str(text or "").split())
    if len(clean) <= max_chars:
        return clean
    cut = clean[: max(1, max_chars - 1)].rsplit(" ", 1)[0].rstrip(",;:-")
    return f"{cut}…" if cut else clean[: max_chars - 1] + "…"


def _wrap_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int, max_lines: int = 5) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    i = 0
    while i < len(words):
        w = words[i]
        test = f"{cur} {w}".strip()
        box = draw.textbbox((0, 0), test, font=font)
        if box[2] - box[0] <= max_w or not cur:
            cur = test
            i += 1
        else:
            lines.append(cur)
            cur = ""
            if len(lines) >= max_lines - 1:
                rem = " ".join(words[i:])
                rbox = draw.textbbox((0, 0), rem, font=font)
                if rbox[2] - rbox[0] <= max_w:
                    cur = rem
                    break
                cur = _trim_words(rem, max(24, int(len(rem) * max_w / max(rbox[2] - rbox[0], 1))))
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines[:max_lines]


def render_showcase_card(
    out: Path,
    *,
    badge: str,
    title: str,
    subtitle: str,
    bullets: list[str],
    code_snippet: str = "",
    accent: tuple[int, int, int] = (29, 78, 216),
    icon_path: Path | None = None,
    bg_color: tuple[int, int, int] = (15, 23, 42),
) -> str:
    out.parent.mkdir(parents=True, exist_ok=True)
    usable_icon = icon_path if _is_hydrated(icon_path) else None
    if out.exists() and out.stat().st_size > 2500:
        out_mtime = out.stat().st_mtime
        if SCRIPT_MTIME <= out_mtime and (not usable_icon or usable_icon.stat().st_mtime <= out_mtime):
            return out.resolve().relative_to(ROOT).as_posix()

    W, H = 1200, 900
    is_light = sum(bg_color) > 420
    img = Image.new("RGB", (W, H), bg_color)
    draw = ImageDraw.Draw(img, "RGBA")

    card_bg = (255, 255, 255, 255) if is_light else (22, 33, 58, 255)
    card_out = (203, 213, 225, 255) if is_light else (51, 65, 85, 255)
    title_col = (15, 23, 42, 255) if is_light else (248, 250, 252, 255)
    sub_col = (71, 85, 105, 255) if is_light else (148, 163, 184, 255)
    body_col = (30, 41, 59, 255) if is_light else (226, 232, 240, 255)
    foot_col = (100, 116, 139, 255)

    draw.rectangle((0, 0, W, 14), fill=accent)
    draw.rounded_rectangle((48, 48, W - 48, H - 48), radius=28, fill=card_bg, outline=card_out, width=2)

    f_badge = _load_font(22)
    f_sub = _load_font(28)
    f_body = _load_font(26)
    f_foot = _load_font(21)

    b_box = draw.textbbox((0, 0), badge.upper(), font=f_badge)
    bw = (b_box[2] - b_box[0]) + 40
    draw.rounded_rectangle((90, 92, 90 + bw, 138), radius=18, fill=accent)
    draw.text((110, 102), badge.upper(), font=f_badge, fill=(255, 255, 255, 255))

    if usable_icon:
        try:
            with Image.open(usable_icon) as ic:
                ic_rgba = ic.convert("RGBA").resize((124, 124), Image.Resampling.LANCZOS)
                img.paste(ic_rgba, (W - 224, 84), ic_rgba)
        except OSError:
            pass

    title_max_w = W - 300 if usable_icon else W - 180
    f_title = _load_font(48)
    title_step = 58
    t_lines = _wrap_lines(draw, title, f_title, title_max_w)[:2]
    for sz, step in [(48, 56), (40, 48), (34, 42)]:
        cand_f = _load_font(sz)
        cand_l = _wrap_lines(draw, title, cand_f, title_max_w)
        if len(cand_l) <= 2:
            f_title, title_step, t_lines = cand_f, step, cand_l
            break

    y = 166
    for line in t_lines[:2]:
        draw.text((90, y), line, font=f_title, fill=title_col)
        y += title_step

    y += 12
    for line in _wrap_lines(draw, subtitle, f_sub, W - 180, max_lines=3):
        draw.text((90, y), line, font=f_sub, fill=sub_col)
        y += 38

    y += 24
    for b in bullets[:4]:
        for idx_l, line in enumerate(_wrap_lines(draw, b, f_body, W - 220, max_lines=2)):
            prefix = "✓  " if idx_l == 0 else "   "
            draw.text((96, y), prefix + line, font=f_body, fill=body_col)
            y += 38
        y += 8

    if code_snippet:
        box_top = max(y + 18, H - 224)
        draw.rounded_rectangle((90, box_top, W - 90, H - 108), radius=16, fill=(9, 13, 24, 255), outline=(59, 130, 246, 255), width=2)
        box_inner_w = W - 236
        cy = box_top + 22
        for raw_ln in code_snippet.splitlines()[:3]:
            f_mono = _load_font(23, mono=True)
            for sz in (23, 20, 18, 16):
                fm = _load_font(sz, mono=True)
                bx = draw.textbbox((0, 0), raw_ln, font=fm)
                if (bx[2] - bx[0]) <= box_inner_w:
                    f_mono = fm
                    break
            draw.text((118, cy), raw_ln, font=f_mono, fill=(125, 211, 252, 255))
            cy += 34

    draw.text((90, H - 84), "MAN OF TECH LLC  ·  manoftechllc.com", font=f_foot, fill=foot_col)
    local_ai_studio.atomic_save_webp(img, out, quality=86, method=4)
    return out.resolve().relative_to(ROOT).as_posix()


def enhance_software_gallery(item: dict, existing: list[str]) -> list[str]:
    """Upgrade any software item to >= 5 unique commercial visuals including local AI workspace mockup."""
    pid = item["id"]
    out: list[str] = list(dict.fromkeys(existing))

    # Determine source screen for realistic Studio Monitor Desk Mockup
    screen_im: Image.Image | None = None
    screen_mtime = SCRIPT_MTIME
    for rel_s in out:
        fp = ROOT / rel_s
        if fp.exists():
            try:
                screen_im = Image.open(fp).convert("RGB")
                screen_mtime = max(SCRIPT_MTIME, fp.stat().st_mtime)
                break
            except Exception:
                continue

    if screen_im is not None:
        life_p = ASSETS_SOFTWARE / f"{pid}-lifestyle.webp"
        if not life_p.exists() or life_p.stat().st_size < 2500 or screen_mtime > life_p.stat().st_mtime:
            res = local_ai_studio.render_software_device_scene(item, screen_im, life_p)
            if res and res not in out:
                out.insert(1 if len(out) >= 1 else 0, res)
        elif life_p.relative_to(ROOT).as_posix() not in out:
            out.insert(1 if len(out) >= 1 else 0, life_p.relative_to(ROOT).as_posix())

    plat_str = ", ".join(item.get("platforms") or ["Web / Cross-Platform"])
    tiers = " · ".join(item.get("pricingTiers") or [item.get("priceLabel") or "Free / Open Access"])
    langs = f"{item['languagesCount']}+ Languages Supported Worldwide" if item.get("languagesCount") else "Global Multi-Language Ready"
    primary_url = (item.get("url") or f"https://manoftechllc.com/p/{pid}/").replace("https://", "")

    needed_cards = [
        (
            f"{pid}-features.webp",
            {
                "badge": f"{item.get('category', 'Software Tool')}",
                "title": item.get("title", pid),
                "subtitle": item.get("subtitle") or "Commercial & Developer Ready Software",
                "bullets": [
                    _trim_words(item.get("description", ""), 135),
                    f"Platforms: {plat_str}",
                    f"Pricing: {tiers}",
                    "Maintained by Layne Faler · Man Of Tech LLC",
                ],
                "code_snippet": primary_url,
                "accent": (29, 78, 216),
                "bg_color": (244, 247, 251),
            },
        ),
        (
            f"{pid}-ecosystem.webp",
            {
                "badge": "ECOSYSTEM & GLOBAL AVAILABILITY",
                "title": f"{item.get('title', pid)} · Compatibility",
                "subtitle": langs,
                "bullets": [
                    f"Supported Environments: {plat_str}",
                    f"Official Access Channels: {len(item.get('links') or [])} Verified Store / Repo Links",
                    "Zero Cloud Lock-In · Clean Documentation & Support",
                    f"Support: laynefaler@gmail.com · manoftechllc.com/p/{pid}/",
                ],
                "code_snippet": f"https://manoftechllc.com/go/{pid}/",
                "accent": (15, 118, 110),
                "bg_color": (15, 23, 42),
            },
        ),
        (
            f"{pid}-quickstart.webp",
            {
                "badge": f"INSTANT ACCESS · {item.get('priceLabel', 'LIVE')}",
                "title": f"Get Started with {item.get('title', pid)}",
                "subtitle": "Direct Official Link, Redirect & Commercial Support",
                "bullets": [
                    f"Pricing & License: {tiers}",
                    f"Branded Redirect: manoftechllc.com/go/{pid}/",
                    f"Product Detail Page: manoftechllc.com/p/{pid}/",
                    "24/7 Self-Serve Instant Access Worldwide",
                ],
                "code_snippet": f"https://manoftechllc.com/p/{pid}/",
                "accent": (109, 40, 217),
                "bg_color": (23, 37, 84),
            },
        ),
        (
            f"{pid}-architecture.webp",
            {
                "badge": "VERIFIED RELEASE · MAN OF TECH LLC",
                "title": f"{item.get('title', pid)} · Specs",
                "subtitle": "Permanent catalog listing with verified official destination links",
                "bullets": [
                    f"Category: {item.get('category', 'Software')}",
                    f"Target Platforms: {plat_str}",
                    f"Permanent Product Page: manoftechllc.com/p/{pid}/",
                ],
                "code_snippet": primary_url,
                "accent": (180, 83, 9),
                "bg_color": (24, 34, 56),
            },
        ),
    ]

    for fname, kwargs in needed_cards:
        if len(out) >= 6:
            break
        card_rel = render_showcase_card(ASSETS_SOFTWARE / fname, **kwargs)
        if card_rel and card_rel not in out:
            out.append(card_rel)

    # Guarantee >= 5 assets even when invoked with no prior seed screenshots
    if len(out) < 5 and out:
        life_p = ASSETS_SOFTWARE / f"{pid}-lifestyle.webp"
        first_fp = ROOT / out[0]
        if first_fp.exists():
            try:
                with Image.open(first_fp) as im_first:
                    res = local_ai_studio.render_software_device_scene(item, im_first.convert("RGB"), life_p)
                    if res and res not in out:
                        out.insert(1, res)
            except Exception:
                pass

    return list(dict.fromkeys(out))


def build_package_gallery(pkg_id: str, title: str, subtitle: str, url: str, install_cmd: str, features: list[str]) -> list[str]:
    slug = pkg_id.replace("/", "-")
    cands = [
        (ASSETS_SOFTWARE / f"{slug}-1.webp", f"/assets/software/{slug}-1.webp"),
        (ASSETS_SOFTWARE / f"{slug}-lifestyle.webp", f"/assets/software/{slug}-lifestyle.webp"),
        (ASSETS_SOFTWARE / f"{slug}-2.webp", f"/assets/software/{slug}-2.webp"),
        (ASSETS_SOFTWARE / f"{slug}-3.webp", f"/assets/software/{slug}-3.webp"),
        (ASSETS_SOFTWARE / f"{slug}-4.webp", f"/assets/software/{slug}-4.webp"),
    ]
    if all(p.is_file() and p.stat().st_size >= 256 for p, _ in cands):
        return [u for _, u in cands]

    s1_fp = ASSETS_SOFTWARE / f"{slug}-1.webp"
    s1 = render_showcase_card(
        s1_fp,
        badge="Open Source Tool · MIT License",
        title=title,
        subtitle=_trim_words(subtitle, 108),
        bullets=[_trim_words(f, 118) for f in features],
        code_snippet=install_cmd,
        accent=(29, 78, 216),
    )
    mock_item = {"id": pkg_id, "division": "software", "title": title, "platforms": ["Node.js / GitHub"], "category": "Developer & Open-Source Tools"}
    life_fp = ASSETS_SOFTWARE / f"{slug}-lifestyle.webp"
    s_life = f"/assets/software/{slug}-lifestyle.webp" if (life_fp.is_file() and life_fp.stat().st_size >= 256) else ""
    if not s_life and s1_fp.is_file():
        try:
            with Image.open(s1_fp) as im1:
                s_life = local_ai_studio.render_software_device_scene(mock_item, im1, life_fp) or ""
        except Exception:
            s_life = ""
    s2 = render_showcase_card(
        ASSETS_SOFTWARE / f"{slug}-2.webp",
        badge="Quick Start & CLI",
        title=f"Install {title}",
        subtitle="Cross-platform free MIT/open tooling maintained by Man Of Tech LLC",
        bullets=[
            f"Homepage: {url.replace('https://', '')}",
            "Zero runtime vendor lock-in",
            "Works cleanly in TypeScript, ESM, & CI/CD pipelines",
        ],
        code_snippet=install_cmd,
        accent=(15, 118, 110),
        bg_color=(244, 247, 251),
    )
    s3 = render_showcase_card(
        ASSETS_SOFTWARE / f"{slug}-3.webp",
        badge=f"Verified Package · {pkg_id[:20]}",
        title=f"{title} · Developer Ecosystem",
        subtitle="Built & maintained by Layne Faler (Man Of Tech LLC · Los Angeles, CA)",
        bullets=[
            f"Direct Link: {url.replace('https://', '')}",
            "Commercial, CI/CD & CLI pipeline ready",
            "Support: laynefaler@gmail.com · Free forever MIT",
        ],
        code_snippet=url,
        accent=(109, 40, 217),
    )
    s4 = render_showcase_card(
        ASSETS_SOFTWARE / f"{slug}-4.webp",
        badge="Architecture & Commercial Guarantees",
        title=f"{title} · Production Benchmarks",
        subtitle="Lightweight, audited code with permanent manoftechllc.com tracking",
        bullets=[
            f"Product Detail URL: manoftechllc.com/p/{slug}/",
            f"Permanent Short Redirect: manoftechllc.com/go/{slug}/",
            "Zero cloud dependency · Instant setup anywhere",
        ],
        code_snippet=f"https://manoftechllc.com/p/{slug}/",
        accent=(180, 83, 9),
        bg_color=(24, 34, 56),
    )
    return [x for x in (s1, s_life, s2, s3, s4) if x]


def build_software_galleries() -> dict[str, list[str]]:
    ASSETS_SOFTWARE.mkdir(parents=True, exist_ok=True)
    galleries: dict[str, list[str]] = {}

    # 1. Local Keep AI flagship
    lk_slides: list[str] = []
    hero = save_webp(SAGE_PUBLIC / "og-image.png", ASSETS_SOFTWARE / "localkeep-hero.webp")
    if hero:
        lk_slides.append(hero)
    for mp4_name, stem in [
        ("page_chat_workspace.mp4", "localkeep-chat"),
        ("page_models_catalog.mp4", "localkeep-models"),
        ("page_cli_web_terminal.mp4", "localkeep-cli"),
        ("page_devices_remote.mp4", "localkeep-devices"),
        ("page_workspaces.mp4", "localkeep-workspaces"),
        ("page_downloads_hub.mp4", "localkeep-downloads"),
        ("page_talk_voice.mp4", "localkeep-talk"),
        ("page_billing_plans.mp4", "localkeep-billing"),
        ("page_setup_wizard.mp4", "localkeep-setup"),
        ("page_sms_bridge.mp4", "localkeep-sms"),
        ("page_notifications_channels.mp4", "localkeep-notify"),
        ("page_organizations_teams.mp4", "localkeep-orgs"),
        ("page_chatlogs_history.mp4", "localkeep-history"),
        ("page_account_settings.mp4", "localkeep-settings"),
        ("page_installation.mp4", "localkeep-install"),
    ]:
        frames = extract_video_frames(SAGE_PUBLIC / mp4_name, stem, ("1.8",))
        lk_slides.extend(frames)
    icon_card = render_showcase_card(
        ASSETS_SOFTWARE / "localkeep-brand.webp",
        badge="Local-First Private AI",
        title="Local Keep AI",
        subtitle="42 Languages · Desktop, CLI, Web & 12 IDE Plugins",
        bullets=[
            "Run open-weight AI models locally with zero cloud leakage",
            "Desktop installers (macOS, Windows, Linux) + PyPI CLI",
            "Free tier + Pro, Premium & Ultra team plans",
        ],
        code_snippet="pip install local-keep-ai-cli",
        icon_path=SAGE_DESKTOP_ICON if SAGE_DESKTOP_ICON.exists() else (SAGE_ASSETS / "logo.png"),
    )
    lk_slides.append(icon_card)
    galleries["soft-localkeep-ai"] = list(dict.fromkeys(lk_slides))

    # 2. Local Keep AI 12 IDE / Engine Integrations
    int_videos = {
        "int-vscode": ("vscode", SAGE_PUBLIC / "int_vscode.mp4", None),
        "int-cursor": ("cursor", SAGE_PUBLIC / "int_cursor.mp4", None),
        "int-jetbrains": ("jetbrains", SAGE_PUBLIC / "int_jetbrains.mp4", SAGE_INTEGRATIONS / "jetbrains" / "lk-icon.png"),
        "int-eclipse": ("eclipse", SAGE_PUBLIC / "int_eclipse.mp4", None),
        "int-godot": ("godot", SAGE_PUBLIC / "int_godot.mp4", SAGE_INTEGRATIONS / "godot" / "icon.png"),
        "int-unity": ("unity", SAGE_PUBLIC / "int_unity.mp4", SAGE_INTEGRATIONS / "unity" / "cover.png"),
        "int-unreal": ("unreal", SAGE_PUBLIC / "int_unreal.mp4", SAGE_INTEGRATIONS / "unreal" / "fab_thumbnail_1920x1080.png"),
        "int-neovim": ("neovim", SAGE_PUBLIC / "int_neovim.mp4", SAGE_INTEGRATIONS / "neovim" / "lk-icon.png"),
        "int-sublime": ("sublime", SAGE_PUBLIC / "int_sublime-text.mp4", SAGE_INTEGRATIONS / "sublime" / "lk-icon.png"),
        "int-zed": ("zed", SAGE_PUBLIC / "int_zed.mp4", None),
        "int-gh-cli": ("gh-cli", SAGE_PUBLIC / "int_github-cli.mp4", SAGE_INTEGRATIONS / "gh-extension" / "lk-icon.png"),
        "int-git-hooks": ("git-hooks", SAGE_PUBLIC / "int_git-hooks.mp4", SAGE_INTEGRATIONS / "git-hooks" / "lk-icon.png"),
    }
    for iid, (slug, mp4, cover_src) in int_videos.items():
        slides: list[str] = []
        if cover_src and cover_src.exists() and cover_src.name in ("cover.png", "fab_thumbnail_1920x1080.png"):
            w = save_webp(cover_src, ASSETS_SOFTWARE / f"int-{slug}-cover.webp")
            if w:
                slides.append(w)
        slides.extend(extract_video_frames(mp4, f"int-{slug}", ("0.4", "1.4", "2.6", "3.8", "5.0")))
        ide_title = f"Local Keep AI — {slug.replace('-', ' ').title()} Integration"
        ide_card = render_showcase_card(
            ASSETS_SOFTWARE / f"int-{slug}-card.webp",
            badge="Free · Open Source",
            title=ide_title,
            subtitle=f"Private offline & cloud LLM coding assistant for {slug.replace('-', ' ').title()}",
            bullets=[
                "Context-aware inline explanations, refactors & automated test drafting",
                "Runs completely offline with local GGUF / ONNX / Ollama models or cloud API",
                "Man Of Tech LLC · Permanent link via manoftechllc.com",
            ],
            code_snippet=f"manoftechllc.com/p/{iid}/",
        )
        if ide_card:
            slides.append(ide_card)
        galleries[iid] = list(dict.fromkeys(slides))

    # 3. F.I.R.E. Android App
    fire_slides: list[str] = []
    fire_urls = [
        ("fire-banner.webp", "https://play-lh.googleusercontent.com/RNDvMALuqqbuGTgBuBTCBwQ4hcAdzsi5G2aULCnEapnqKUnDKY5XYfxE0Ll73v_c_HUvBlioLYEDxOGvTt61=w1024-h500"),
        ("fire-screen-1.webp", "https://play-lh.googleusercontent.com/10DQUjXZb28BJ0aVYCWM_zZiQKZcfRwW1G3lPZ__TB698wEVeT-1YHF4wYWEd4wPzLG15XMsydUEMm6n3rnhRw=w1052-h592"),
        ("fire-screen-2.webp", "https://play-lh.googleusercontent.com/MfcUR0d7sTjq0ghRG9mARdZ7qcHIOsTIudAzOJq2JYRWElq-QG3eebkdiQa0pVQesSh3d2wkQw9-YT8DSK7XqQ=w1052-h592"),
        ("fire-screen-3.webp", "https://play-lh.googleusercontent.com/r6nAAES4EVm_95pEloqxe66JTe4s4f8ktliqZYlMnQnsVtkRIjgHmyvWdzDk6PQGCNc0P0XRa6XXBuiijWsr8Q=w1052-h592"),
        ("fire-icon.webp", "https://play-lh.googleusercontent.com/bQ3c_IlnD2jjVaGpHY1nnFCUAgDavCJToYrT5-R8k2ybTOssFfnP9BvFm4jekMuykgIdvZdTi-16dxM29MIG=w512-h512"),
    ]
    for fname, url in fire_urls:
        w = download_webp(url, ASSETS_SOFTWARE / fname)
        if w:
            fire_slides.append(w)
    if not fire_slides:
        fire_slides.append(
            render_showcase_card(
                ASSETS_SOFTWARE / "fire-fallback.webp",
                badge="Android App · 80+ Languages",
                title="F.I.R.E. — Financial Independence",
                subtitle="Stocks, Debt Payoff & Passive Income Planner",
                bullets=["Net worth & portfolio tracker", "Debt snowball & avalanche planner", "Available globally on Google Play"],
                code_snippet="play.google.com/store/apps/details?id=org.fireinvestments.prod",
                accent=(15, 118, 110),
            )
        )
    galleries["soft-fire-app"] = fire_slides

    # 4. AnswerMate Pro
    am_slides: list[str] = []
    for src, dst in [
        (STUDY_DIR / "website" / "assets" / "og-image.png", ASSETS_SOFTWARE / "answermate-hero.webp"),
        (STUDY_DIR / "website" / "assets" / "twitter-card.png", ASSETS_SOFTWARE / "answermate-card.webp"),
    ]:
        w = save_webp(src, dst)
        if w:
            am_slides.append(w)
    am_slides.append(
        render_showcase_card(
            ASSETS_SOFTWARE / "answermate-features.webp",
            badge="Chrome Web Store · Free",
            title="AnswerMate Pro",
            subtitle="Step-by-Step AI Homework & Study Companion",
            bullets=[
                "Instant guided explanations right inside Chrome tabs",
                "Step-by-step math, science, and reading walkthroughs",
                "Zero ads & privacy-conscious local state",
            ],
            code_snippet="Chrome Extension ID: lgbagbdioahbpoodmihgdalmccfmdnph",
            icon_path=STUDY_DIR / "icons" / "icon128.png",
        )
    )
    am_slides.append(
        render_showcase_card(
            ASSETS_SOFTWARE / "answermate-workflow.webp",
            badge="Study Workflow & Tutor Mode",
            title="Built for Students Worldwide",
            subtitle="Clear topic breakdowns across STEM, writing & exam prep",
            bullets=[
                "Works natively inside online coursework & quizzes",
                "Highlights reasoning steps rather than bare answers",
                "100% Free Chrome Extension · Man Of Tech LLC",
            ],
            code_snippet="chromewebstore.google.com/detail/lgbagbdioahbpoodmihgdalmccfmdnph",
            accent=(15, 118, 110),
            icon_path=STUDY_DIR / "icons" / "icon128.png",
        )
    )
    galleries["soft-answermate-pro"] = list(dict.fromkeys(am_slides))

    # 5. Hired Always
    ha_slides: list[str] = []
    for src, dst in [
        (JOB_DIR / "website" / "static" / "images" / "social-preview.png", ASSETS_SOFTWARE / "hired-hero.webp"),
        (JOB_DIR / "website" / "workable_2_filled.png", ASSETS_SOFTWARE / "hired-workable-filled.webp"),
        (JOB_DIR / "website" / "workable_1_initial.png", ASSETS_SOFTWARE / "hired-workable-init.webp"),
        (JOB_DIR / "website" / "clutch_ashby.png", ASSETS_SOFTWARE / "hired-ashby.webp"),
        (JOB_DIR / "scratch_nooro_final.png", ASSETS_SOFTWARE / "hired-nooro.webp"),
        (JOB_DIR / "livekit_dryrun_result.png", ASSETS_SOFTWARE / "hired-interview.webp"),
    ]:
        w = save_webp(src, dst)
        if w:
            ha_slides.append(w)
    galleries["soft-hired-always"] = ha_slides

    # 6. BibleTrumper Sanctuary
    bt_slides: list[str] = []
    live_png = ASSETS_SOFTWARE / "bibletrumper-live.png"
    if live_png.exists():
        w = save_webp(live_png, ASSETS_SOFTWARE / "bibletrumper-live.webp")
        if w:
            bt_slides.append(w)
        live_png.unlink(missing_ok=True)
    bt_card = render_showcase_card(
        ASSETS_SOFTWARE / "bibletrumper-features.webp",
        badge="Free Global Web Platform",
        title="BibleTrumper Sanctuary",
        subtitle="34+ Languages · Parallel Verse Lookup & Audio Reading",
        bullets=[
            "Side-by-side multi-translation Bible study & search",
            "Structured reading plans, topical collections & audio",
            "Free browser access worldwide · bibletrumper.net",
        ],
        code_snippet="https://www.bibletrumper.net/",
        accent=(146, 64, 14),
        icon_path=VERSE_DIR / "icon-512.png",
    )
    bt_slides.append(bt_card)
    bt_slides.append(
        render_showcase_card(
            ASSETS_SOFTWARE / "bibletrumper-verse-finder.webp",
            badge="Free Web App",
            title="BibleTrumper Instant Verse Finder",
            subtitle="Lightning-fast Scripture lookup, cross-references & keyword concordances",
            bullets=[
                "Sub-second verse search across public domain & modern translations",
                "Zero paywalls, zero ads — free Christian Scripture web application",
                "Cross-references, parallel passage view & sermon bookmarking",
            ],
            code_snippet="https://www.bibletrumper.net/",
            accent=(146, 64, 14),
            icon_path=VERSE_DIR / "icon-512.png",
        )
    )
    bt_slides.append(
        render_showcase_card(
            ASSETS_SOFTWARE / "bibletrumper-study-hub.webp",
            badge="bibletrumper.net",
            title="BibleTrumper Christian Sanctuary",
            subtitle="Daily reading plans, topical prayers & multilingual study companion",
            bullets=[
                "Companion web platform for A Follower of Christ books & audio",
                "Mobile & desktop friendly reading experience worldwide",
                "Built and maintained by Man Of Tech LLC",
            ],
            code_snippet="https://manoftechllc.com/p/soft-bibletrumper/",
            accent=(30, 64, 175),
            icon_path=VERSE_DIR / "icon-512.png",
        )
    )
    galleries["soft-bibletrumper"] = list(dict.fromkeys(bt_slides))

    # 7. Dedicated galleries for Local Keep AI Mobile & Lily Bell Melody
    lk_icon = SAGE_DESKTOP_ICON if SAGE_DESKTOP_ICON.exists() else (SAGE_ASSETS / "logo.png")
    galleries["soft-local-keep-mobile"] = [
        render_showcase_card(
            ASSETS_SOFTWARE / "soft-local-keep-mobile-1.webp",
            badge="Android · Google Play",
            title="Local Keep AI Mobile",
            subtitle="On-Device & Cloud Private AI Assistant for Android",
            bullets=[
                "Run open-weight AI models directly on Android or sync your workspace",
                "Supports offline GGUF prompts, chat history & cloud models",
                "Free companion app by Man Of Tech LLC",
            ],
            code_snippet="play.google.com/store/apps/details?id=com.sageworksai.mobile",
            accent=(29, 78, 216),
            icon_path=lk_icon,
        ),
    ]

    lbm_slides: list[str] = []
    lbm_live_webp = ASSETS_SOFTWARE / "lilybellmelody-live-src.webp"
    lbm_live_png = ASSETS_SOFTWARE / "lilybellmelody-live-src.png"
    if lbm_live_png.exists():
        w = save_webp(lbm_live_png, lbm_live_webp, max_dim=(1280, 960), quality=84)
        if w:
            lbm_slides.append(w)
        lbm_live_png.unlink(missing_ok=True)
    elif lbm_live_webp.exists() and lbm_live_webp.stat().st_size > 1500:
        lbm_slides.append(lbm_live_webp.relative_to(ROOT).as_posix())
    lbm_slides.append(
        render_showcase_card(
            ASSETS_SOFTWARE / "gh-lilybellmelody-1.webp",
            badge="Free Web Sanctuary · Music & Art",
            title="Lily Bell Melody",
            subtitle="Music, Cinema Reels & Guided Affirmations Web Platform",
            bullets=[
                "Stream Poolside Paradise, Living in a Dream & guided affirmations",
                "Explore custom Silver Foil, Gold Bullion & Midnight Sterling themes",
                "Permanent web platform + open GitHub Pages repository",
            ],
            code_snippet="https://lilybellmelody.com",
            accent=(202, 138, 4),
            bg_color=(15, 23, 42),
        )
    )
    galleries["gh-lilybellmelody"] = list(dict.fromkeys(lbm_slides))

    # 8. Keep fallback slot empty so every software item owns exclusive bespoke media
    galleries["__fallback__"] = []
    return galleries


def build_books_assets() -> tuple[dict[str, str], dict[str, list[str]], list[str]]:
    ASSETS_BOOKS.mkdir(parents=True, exist_ok=True)
    # 1. Convert all source cover & sample files into assets/books/
    converted: dict[str, str] = {}

    def add_src(key: str, src: Path, max_dim: tuple[int, int] = (720, 960)) -> str | None:
        if not src.exists():
            return None
        safe_name = f"{key}.webp"
        w = save_webp(src, ASSETS_BOOKS / safe_name, max_dim=max_dim, quality=78)
        if w:
            converted[key] = w
        return w

    # Exact Payhip slug shop-covers
    shop_dir = VERSE_DIR / "shop-covers"
    if shop_dir.exists():
        for p in sorted(shop_dir.glob("*")):
            if p.suffix.lower() in (".jpg", ".png", ".webp"):
                add_src(f"slug-{p.stem.lower()}", p)

    # Cover art masters
    if MASTERS_DIR.exists():
        for p in sorted(MASTERS_DIR.glob("*.png")):
            if "_vector_backup" in p.name:
                continue
            add_src(f"master-{p.stem}", p)
    if ES419_MASTERS_DIR.exists():
        for p in sorted(ES419_MASTERS_DIR.glob("*.png")):
            add_src(f"esmaster-{p.stem}", p)

    # Paperback wraps & interior spreads
    for wrap_dir, prefix in [(ENBSB_WRAPS, "wrap-en"), (ES419_WRAPS, "wrap-es")]:
        if wrap_dir.exists():
            for p in sorted(wrap_dir.glob("*.jpg")):
                add_src(f"{prefix}-{p.stem}", p, (840, 840))

    # Bundles & back/front individual covers
    for sub, prefix in [
        (WIDE_OUT / "ready_bundles" / "Bible_Momentum_BSB_Only_Covers_v1", "mom"),
        (WIDE_OUT / "ready_bundles" / "Biblioteca_Cristiana_Espanol_es419_Covers_v3", "esbib"),
        (WIDE_OUT / "ready_bundles" / "Deliverance_BSB_Release_v1", "delivrel"),
    ]:
        if sub.exists():
            for p in sorted(sub.rglob("*.jpg")):
                key = f"{prefix}-{p.parent.name if p.stem == 'cover_ebook' else p.stem}".lower()
                add_src(key, p)

    for p in [
        WIDE_OUT / "ready_bundles" / "Christian_Prayer_7Book_BSB_Store_Cover_v1.png",
        WIDE_OUT / "ready_bundles" / "Christian_Devotionals_9Book_BSB_Cover_v1.jpg",
        WIDE_OUT / "Deliverance_Spiritual_Warfare_7Book_BSB_Bundle_Cover.jpg",
        WIDE_OUT / "5_level_bible_coloring_pack_personal_cover_v3.jpg",
        WIDE_OUT / "5_level_bible_coloring_pack_church_cover_v3.jpg",
        WIDE_OUT / "5_level_bible_coloring_pack_cover_v2.jpg",
        AUTO_STATE / "visual_qa_v5" / "deliv_p3-03.png",
        AUTO_STATE / "visual_qa_v5" / "deliv_p62-62.png",
        AUTO_STATE / "visual_qa_v5" / "prayer_toc-03.png",
        AUTO_STATE / "devotional_bundle_cover_art.png",
        AUTO_STATE / "devotional_cover_preview.jpg",
        BOOKS_BASE / "Publishing_Pipelines" / "books" / "kdp_cover_families_contact_sheet_2026-11-30.jpg",
        BOOKS_BASE / "Publishing_Pipelines" / "books" / "kdp_cover_locales_contact_sheet_2026-11-30.jpg",
        BOOKS_BASE / "Publishing_Pipelines" / "books" / "additional_pdf_cover_families_contact_sheet_2026-11-30.jpg",
        SITES_ASSETS / "christian_prayer_7book_bsb_cover.png",
        SITES_ASSETS / "deliverance_prayer_library_bsb_cover.jpg",
        SITES_ASSETS / "open_english_bible_commonwealth_cover.jpg",
        SITES_ASSETS / "open_english_bible_us_cover.jpg",
    ]:
        if p.exists():
            add_src(f"misc-{p.stem.lower()}", p, (840, 840))

    # Staged coloring levels L1..L5
    if STAGED_KDP.exists():
        for lvl in sorted(STAGED_KDP.glob("web_coloring_l*")):
            cov = lvl / "cover_ebook.jpg"
            vig = lvl / "vignette.jpg"
            if cov.exists():
                add_src(f"color-{lvl.name}", cov)
            if vig.exists():
                add_src(f"color-{lvl.name}-vig", vig)

    # Illustrated sample slides for Visual Bible Vault / Word Search
    if COMIC_SAMPLES.exists():
        for idx, panel_name in enumerate(["00_Complete_Bible_Cover.jpg", "p0001_panel1.jpg", "p0002_panel1.jpg", "p0003_panel1.jpg", "p0004_panel1.jpg", "p0005_panel1.jpg"], start=1):
            src = (COMIC_SAMPLES.parent / panel_name) if panel_name.startswith("00_") else (COMIC_SAMPLES / panel_name)
            add_src(f"visual-slide-{idx}", src, (800, 800))

    fallback = [
        render_showcase_card(
            ASSETS_BOOKS / "fallback-book-1.webp",
            badge="Digital Books & Bibles",
            title="Man Of Tech Publishing",
            subtitle="Scripture Study, Bibles, Prayer & Christian Living Libraries",
            bullets=["Instant digital & global print distribution", "Multilingual editions across 150+ countries", "Payhip, Amazon Kindle & Books2Read"],
            accent=(146, 64, 14),
        ),
        converted.get("misc-kdp_cover_families_contact_sheet_2026-11-30") or converted.get("master-open_english_bible_sunrise") or "",
        converted.get("misc-kdp_cover_locales_contact_sheet_2026-11-30") or "",
    ]
    fallback = [x for x in fallback if x]
    return converted, {}, fallback


_HASH_CACHE: dict[str, int] = {}


def _dhash(rel_path: str) -> int:
    if rel_path in _HASH_CACHE:
        return _HASH_CACHE[rel_path]
    fp = ROOT / rel_path
    if not fp.exists():
        return 0
    try:
        with Image.open(fp) as im:
            g = im.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
            px = list(g.getdata())
            h = 0
            for r in range(8):
                for c in range(8):
                    if px[r * 9 + c] > px[r * 9 + c + 1]:
                        h |= 1 << (r * 8 + c)
            _HASH_CACHE[rel_path] = h
            return h
    except OSError:
        return 0


def assign_book_gallery(book: dict, assets: dict[str, str], fallback: list[str]) -> list[str]:
    bid = book["id"].lower()
    slug = bid.replace("payhip-", "").replace("d2d-", "").replace("kdp-", "")
    title = (book.get("title") or "").casefold()
    lang = book.get("language") or "en"
    slides: list[str] = []
    seen_hashes: list[int] = []

    def push(key: str) -> None:
        val = assets.get(key)
        if not val or val in slides:
            return
        h = _dhash(val)
        if h and any((h ^ sh).bit_count() <= 4 for sh in seen_hashes):
            return
        if h:
            seen_hashes.append(h)
        slides.append(val)

    # 1. Exact Payhip slug cover first
    push(f"slug-book-{slug}")

    # 2. Match title keywords to cover families + backs + wraps + spreads
    if "visual bible slide" in title or "poster vault" in title:
        push("misc-5_level_bible_coloring_pack_personal_cover_v3")
        push("misc-5_level_bible_coloring_pack_church_cover_v3")
        for i in range(1, 7):
            push(f"visual-slide-{i}")
        for l in range(1, 6):
            for k in sorted(assets):
                if k.startswith(f"color-web_coloring_l{l}"):
                    push(k)
    elif "9-book" in title or "devotional & study library" in title:
        push("slug-devotional-study-library-bsb")
        push("misc-christian_devotionals_9book_bsb_cover_v1")
        push("misc-devotional_bundle_cover_art")
        push("misc-devotional_cover_preview")
        for m in ["master-devo_01_31_days_unshakeable_peace", "master-devo_02_wisdom_3min_proverbs", "master-devo_03_40_days_wilderness", "master-devo_04_blue_collar_entrepreneur", "master-devo_05_100_days_gratitude_praise", "master-devo_06_names_and_promises_of_god", "master-study_01_christian_foundations_discernment", "master-study_02_covenant_home_marriage_family", "master-study_03_light_in_the_valley_comfort"]:
            push(m)
    elif "7-book christian prayer" in title:
        push("slug-christian_prayer_7book_bsb_cover")
        push("misc-christian_prayer_7book_bsb_store_cover_v1")
        push("misc-prayer_toc-03")
        for m in ["master-pray_01_dangerous_prayers", "master-pray_02_midnight_early_watch", "master-pray_03_praying_promises_children", "master-pray_04_5min_morning_reset", "master-pray_05_healing_hospital_large_print", "master-pray_06_courtroom_petition_journal", "master-pray_07_prayers_of_jesus_and_apostles"]:
            push(m)
    elif "7-book christian deliverance" in title:
        push("slug-deliverance_prayer_library_bsb_cover")
        push("misc-deliverance_spiritual_warfare_7book_bsb_bundle_cover")
        push("delivrel-cover_contact_sheet")
        for m in ["master-deliv_01_21_day_breakthrough", "master-deliv_02_spiritual_warfare_pocket", "master-deliv_03_breaking_strongholds", "master-deliv_04_prayers_break_chains_families", "master-deliv_05_armor_of_god_tactical", "master-deliv_06_complete_scripture_deliverance", "master-deliv_07_psalms_of_deliverance_protection"]:
            push(m)
    elif "12 titles" in title or "momentum bible & christian study" in title:
        push("mom-bundle_front")
        push("mom-bundle_back")
        push("mom-front_covers_contact_sheet")
        push("mom-back_covers_contact_sheet")
        for m in ["master-bible_01_momentum_all_66", "master-bible_02_fast_track_nt", "master-bible_03_nt_first_then_ot", "master-bible_04_ot_first_then_nt", "master-bible_05_30day_quick_wins_workbook", "master-top_01_large_print_psalms_word_search", "master-top_02_proverbs_cryptograms", "master-top_03_bible_crossword_omnibus", "master-top_04_soap_bible_study_workbook", "master-top_05_52_week_sermon_journal"]:
            push(m)
    elif "momentum bible: shortest" in title:
        push("master-bible_01_momentum_all_66")
        push("mom-bible_01_momentum_all_66_en-bsb_front")
        push("mom-bible_01_momentum_all_66_en-bsb_back")
        push("wrap-en-bible_01_momentum_all_66_en-BSB_paperback_wrap_v3")
        push("mom-front_covers_contact_sheet")
    elif "fast-track new testament" in title:
        push("master-bible_02_fast_track_nt")
        push("mom-bible_02_fast_track_nt_en-bsb_front")
        push("mom-bible_02_fast_track_nt_en-bsb_back")
        push("wrap-en-bible_02_fast_track_nt_en-BSB_paperback_wrap_v3")
    elif "open english bible" in title:
        if "commonwealth" in title or lang == "en-GB":
            push("slug-open_english_bible_commonwealth_cover")
        else:
            push("slug-open_english_bible_us_cover")
        push("master-open_english_bible_sunrise")
        push("slug-open_english_bible_us_cover")
        push("slug-open_english_bible_commonwealth_cover")
        push("misc-kdp_cover_locales_contact_sheet_2026-11-30")
    elif "fluent edition" in title or bid == "kdp-b0htknn4bf":
        push("master-bible_02_fast_track_nt")
        push("master-bible_01_momentum_all_66")
        push("master-open_english_bible_sunrise")
        push("mom-front_covers_contact_sheet")
    elif "complete scripture deliverance" in title or "biblischer befreiung" in title or "autoridad espiritual" in title or "libertação bíblica" in title or "délivrance biblique" in title:
        if lang == "es":
            push("esbib-deliv_06_complete_scripture_deliverance_es-419_front")
            push("esbib-deliv_06_complete_scripture_deliverance_es-419_back")
        push("master-deliv_06_complete_scripture_deliverance")
        push("delivrel-deliv_06_complete_scripture_deliverance_en-bsb")
        push("wrap-en-deliv_06_complete_scripture_deliverance_en-BSB_paperback_wrap_v3")
        push("misc-deliv_p3-03")
        push("misc-deliv_p62-62")
        push("misc-kdp_cover_locales_contact_sheet_2026-11-30")
    elif "psalms of deliverance" in title or "salmos de liberación" in title:
        if lang == "es":
            push("esbib-deliv_07_psalms_of_deliverance_protection_es-419_front")
            push("esbib-deliv_07_psalms_of_deliverance_protection_es-419_back")
        push("master-deliv_07_psalms_of_deliverance_protection")
        push("delivrel-deliv_07_psalms_of_deliverance_protection_en-bsb")
        push("wrap-en-deliv_07_psalms_of_deliverance_protection_en-BSB_paperback_wrap_v3")
        push("misc-deliv_p3-03")
    elif "courtroom of heaven" in title:
        push("master-pray_06_courtroom_petition_journal")
        push("esbib-pray_06_courtroom_petition_journal_es-419_front")
        push("misc-prayer_toc-03")
        push("misc-christian_prayer_7book_bsb_store_cover_v1")
    elif "100 days of gratitude" in title:
        push("master-devo_05_100_days_gratitude_praise")
        push("esbib-devo_05_100_days_gratitude_praise_es-419_front")
        push("misc-devotional_cover_preview")
    elif "breaking strongholds" in title:
        push("master-deliv_03_breaking_strongholds")
        push("delivrel-deliv_03_breaking_strongholds_en-bsb")
        push("esbib-deliv_03_breaking_strongholds_es-419_front")
        push("misc-deliv_p62-62")
    elif "word search" in title:
        push("master-top_01_large_print_psalms_word_search")
        push("mom-top_01_large_print_psalms_word_search_en-bsb_front")
        push("mom-top_01_large_print_psalms_word_search_en-bsb_back")
        push("wrap-en-top_01_large_print_psalms_word_search_en-BSB_paperback_wrap_v3")
    elif "light in the valley" in title:
        push("master-study_03_light_in_the_valley_comfort")
        push("esmaster-study_03_light_in_the_valley_comfort_es-419")
        push("esbib-study_03_light_in_the_valley_comfort_es-419_back")
    elif "21-day" in title or "21 días" in title or "21 dias" in title:
        push("master-deliv_01_21_day_breakthrough")
        push("delivrel-deliv_01_21_day_breakthrough_en-bsb")
        push("wrap-en-deliv_01_21_day_breakthrough_en-BSB_paperback_wrap_v3")
        push("esbib-deliv_01_21_day_breakthrough_es-419_front")
        push("misc-deliv_p3-03")
    elif "prayers that break chains" in title:
        push("master-deliv_04_prayers_break_chains_families")
        push("delivrel-deliv_04_prayers_break_chains_families_en-bsb")
        push("esmaster-deliv_04_prayers_break_chains_families_es-419")
        push("wrap-es-deliv_04_prayers_break_chains_families_es-419_paperback_wrap_v3")
    elif "praying like jesus" in title:
        push("master-pray_07_prayers_of_jesus_and_apostles")
        push("wrap-en-pray_07_prayers_of_jesus_and_apostles_en-BSB_paperback_wrap_v3")
        push("misc-prayer_toc-03")
    elif "children & grandchildren" in title:
        push("master-pray_03_praying_promises_children")
        push("esmaster-pray_03_praying_promises_children_es-419")
        push("wrap-es-pray_03_praying_promises_children_es-419_paperback_wrap_v3")
    elif "rooted in christ" in title:
        push("master-study_01_christian_foundations_discernment")
        push("wrap-en-study_01_christian_foundations_discernment_en-BSB_paperback_wrap_v3")
        push("misc-christian_devotionals_9book_bsb_cover_v1")
    elif "5-minute morning" in title:
        push("master-pray_04_5min_morning_reset")
        push("esmaster-pray_04_5min_morning_reset_es-419")
        push("misc-prayer_toc-03")
    elif "armor of god" in title:
        push("master-deliv_05_armor_of_god_tactical")
        push("delivrel-deliv_05_armor_of_god_tactical_en-bsb")
        push("esmaster-deliv_05_armor_of_god_tactical_es-419")
        push("wrap-es-deliv_05_armor_of_god_tactical_es-419_paperback_wrap_v3")
    elif "covenant home" in title:
        push("master-study_02_covenant_home_marriage_family")
        push("esmaster-study_02_covenant_home_marriage_family_es-419")
        push("wrap-es-study_02_covenant_home_marriage_family_es-419_paperback_wrap_v3")
    elif "names & covenant" in title or "nombres y promesas" in title:
        if lang == "es":
            push("esbib-devo_06_names_and_promises_of_god_es-419_front")
            push("esbib-devo_06_names_and_promises_of_god_es-419_back")
        push("master-devo_06_names_and_promises_of_god")
        push("wrap-en-devo_06_names_and_promises_of_god_en-BSB_paperback_wrap_v3")
        push("wrap-en-preview_wrap_names")
    elif "unshakeable peace" in title or "paz inconmovible" in title:
        if lang == "es":
            push("esbib-devo_01_31_days_unshakeable_peace_es-419_front")
            push("esbib-devo_01_31_days_unshakeable_peace_es-419_back")
        push("master-devo_01_31_days_unshakeable_peace")
        push("wrap-en-devo_01_31_days_unshakeable_peace_en-BSB_paperback_wrap_v3")
    elif "wilderness" in title:
        push("master-devo_03_40_days_wilderness")
        push("esbib-devo_03_40_days_wilderness_es-419_front")
        push("misc-devotional_cover_preview")
    elif "dangerous prayers" in title or "oraciones peligrosas" in title:
        if lang == "es":
            push("esbib-pray_01_dangerous_prayers_es-419_front")
            push("esbib-pray_01_dangerous_prayers_es-419_back")
        push("master-pray_01_dangerous_prayers")
        push("wrap-en-pray_01_dangerous_prayers_en-BSB_paperback_wrap_v3")
        push("misc-prayer_toc-03")
    elif "midnight & early-watch" in title:
        push("master-pray_02_midnight_early_watch")
        push("esmaster-pray_02_midnight_early_watch_es-419")
        push("wrap-es-pray_02_midnight_early_watch_es-419_paperback_wrap_v3")
    elif "hospital rooms" in title or "prayers for healing" in title:
        push("master-pray_05_healing_hospital_large_print")
        push("esmaster-pray_05_healing_hospital_large_print_es-419")
        push("wrap-es-pray_05_healing_hospital_large_print_es-419_paperback_wrap_v3")
    elif "scriptural prayers for spiritual warfare" in title:
        push("master-deliv_02_spiritual_warfare_pocket")
        push("delivrel-deliv_02_spiritual_warfare_pocket_en-bsb")
        push("wrap-en-deliv_02_spiritual_warfare_pocket_en-BSB_paperback_wrap_v3")
    elif "blue-collar" in title:
        push("master-devo_04_blue_collar_entrepreneur")
        push("esbib-devo_04_blue_collar_entrepreneur_es-419_front")
        push("misc-devotional_bundle_cover_art")
    elif "wisdom in 3 minutes" in title or "proverbs" in title:
        push("master-devo_02_wisdom_3min_proverbs")
        push("esmaster-devo_02_wisdom_3min_proverbs_es-419")
        push("wrap-es-devo_02_wisdom_3min_proverbs_es-419_paperback_wrap_v3")

    # Add contact sheets / interior spreads so every book always has at least 3-4 slides
    if lang == "es":
        push("esbib-biblioteca_cristiana_espanol_es419_bundle_front")
        push("misc-kdp_cover_locales_contact_sheet_2026-11-30")
    else:
        push("misc-kdp_cover_families_contact_sheet_2026-11-30")
        push("wrap-en-preview_fronts")

    for fb in fallback:
        if len(slides) >= 4:
            break
        if fb not in slides:
            slides.append(fb)
    return slides
