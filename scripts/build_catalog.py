#!/usr/bin/env python3
"""Build verified static catalog JSON and optimized WebP assets for manoftechllc.com."""

from __future__ import annotations

import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import media_builder

ROOT = Path(__file__).resolve().parents[1]
ASSETS_PRINTS = ROOT / "assets" / "prints"
ASSETS_STUDIO = ROOT / "assets" / "studio"
DATA_DIR = ROOT / "data"

PIPELINE_DIR = Path.home() / "Desktop" / "A Follower of Christ" / "Publishing_Pipelines"
CHANNEL_CSV = PIPELINE_DIR / "automation_state" / "product_channel_catalog.csv"


def resolve_latest_live_csv() -> Path:
    candidates = sorted(
        PIPELINE_DIR.glob("LIVE_AND_SUBMITTED_PRODUCTS_*.csv"),
        key=lambda p: p.name,
        reverse=True,
    )
    if candidates:
        return candidates[0]
    return PIPELINE_DIR / "LIVE_AND_SUBMITTED_PRODUCTS_2026-12-07.csv"


LIVE_CSV = resolve_latest_live_csv()
PRINTS_JSON = (
    Path.home() / "Documents" / "3-D Printed Items" / "3d_print_shop" / "catalog" / "products.json"
)
DIGITAL_PRINTS_JSON = (
    Path.home() / "Documents" / "3-D Printed Items" / "3d_print_shop" / "catalog" / "digital_products.json"
)
STRIPE_EXPORT_JSON = (
    Path.home() / "Documents" / "3-D Printed Items" / "3d_print_shop" / "marketing_assets" / "exports" / "stripe_products.json"
)
PREVIEWS_DIR = (
    Path.home() / "Documents" / "3-D Printed Items" / "3d_print_shop" / "marketing_assets" / "previews"
)
STUDIO_DIR = (
    Path.home() / "Documents" / "3-D Printed Items" / "3d_print_shop" / "marketing_assets" / "studio_renders"
)


def normalize_lang_code(raw: str, title: str = "") -> str:
    low = f"{raw} {title}".casefold()
    if "34-language" in low or "34 language" in low or "multilingual" in low:
        return "multi"
    if "de-de" in low or "german" in low:
        return "de"
    if "fr-fr" in low or "french" in low:
        return "fr"
    if "pt-br" in low or "portuguese" in low or "português" in low:
        return "pt-BR"
    if "es-419" in low or "es-es" in low or "spanish" in low or "español" in low:
        return "es"
    if "it-it" in low or "italian" in low:
        return "it"
    if "arabic" in low or "arb" in low:
        return "ar"
    if "commonwealth" in low:
        return "en-GB"
    return "en"


def classify_book_category(title: str) -> str:
    t = title.casefold()
    if "color" in t or "poster" in t or "slide" in t or "word search" in t or "puzzle" in t:
        return "Coloring, Puzzles & Classroom"
    if "deliverance" in t or "warfare" in t or "strongholds" in t or "armor" in t or "chains" in t:
        return "Deliverance & Spiritual Warfare"
    if "devotional" in t or "gratitude" in t or "peace" in t or "wilderness" in t or "proverbs" in t or "covenant home" in t or "anxiety" in t:
        return "Devotionals & Christian Living"
    if "prayer" in t or "praying" in t or "psalms" in t or "courtroom" in t or "hospital" in t or "midnight" in t:
        return "Prayer & Psalms"
    return "Bibles & Study Editions"


def build_books_catalog() -> list[dict]:
    live_csv = resolve_latest_live_csv()
    c1 = list(csv.DictReader(CHANNEL_CSV.open(newline="", encoding="utf-8-sig"))) if CHANNEL_CSV.exists() else []
    c2 = list(csv.DictReader(live_csv.open(newline="", encoding="utf-8-sig"))) if live_csv.exists() else []

    by_url: dict[str, dict] = {}
    for row in c1:
        url = row.get("product_url", "").strip()
        if url.startswith("https://payhip.com/b/") and row.get("platform_status") == "active_public_listing":
            title = row.get("product_title", "").strip()
            price = float(row["price_usd"]) if row.get("price_usd", "").strip() else 0.0
            by_url[url] = {
                "id": f"payhip-{url.rsplit('/', 1)[-1].lower()}",
                "division": "books",
                "platform": "Payhip",
                "title": title,
                "category": classify_book_category(title),
                "language": normalize_lang_code(row.get("language", ""), title),
                "languageLabel": row.get("language", "").replace("(listing)", "").strip() or "English",
                "priceUsd": price,
                "format": row.get("format", "Digital download (PDF/EPUB)").strip(),
                "description": row.get("notes", "").strip(),
                "url": url,
                "status": "live",
                "regions": "global",
            }

    for row in c2:
        url = row.get("Product URL", "").strip()
        st = row.get("Status", "").strip()
        plat = row.get("Platform", "").strip()
        if not url.startswith("http"):
            continue

        if url.startswith("https://payhip.com/b/") and "Live" in st:
            title = row.get("Product name", "").strip()
            price = float(row["Price per unit (USD)"]) if row.get("Price per unit (USD)", "").strip() else 0.0
            if url not in by_url:
                by_url[url] = {
                    "id": f"payhip-{url.rsplit('/', 1)[-1].lower()}",
                    "division": "books",
                    "platform": "Payhip",
                    "title": title,
                    "category": classify_book_category(title),
                    "language": normalize_lang_code(row.get("Language", ""), title),
                    "languageLabel": row.get("Language", "").strip() or "English",
                    "priceUsd": price,
                    "format": row.get("Unit sold (what the buyer gets)", "Digital download").strip(),
                    "description": row.get("Description", "").strip(),
                    "url": url,
                    "status": "live",
                    "regions": "global",
                }
            else:
                desc = row.get("Description", "").strip()
                if desc and len(desc) > len(by_url[url]["description"]):
                    by_url[url]["description"] = desc
                if not by_url[url]["priceUsd"] and price:
                    by_url[url]["priceUsd"] = price
                fmt = row.get("Unit sold (what the buyer gets)", "").strip()
                if fmt and fmt != "Digital resource":
                    by_url[url]["format"] = fmt

        elif plat == "Amazon KDP" and "Live" in st:
            asin = url.rsplit("/dp/", 1)[-1].split("?")[0]
            title = row.get("Product name", "").strip()
            price = float(row["Price per unit (USD)"]) if row.get("Price per unit (USD)", "").strip() else 4.99
            by_url[url] = {
                "id": f"kdp-{asin.lower()}",
                "division": "books",
                "platform": "Amazon Kindle",
                "asin": asin,
                "title": title,
                "category": classify_book_category(title),
                "language": normalize_lang_code(row.get("Language", ""), title),
                "languageLabel": row.get("Language", "").strip() or "English",
                "priceUsd": price,
                "format": "Kindle eBook (Worldwide Amazon Storefronts)",
                "description": row.get("Description", "").strip(),
                "url": url,
                "status": "live",
                "regions": "amazon_localized",
            }

        elif plat.startswith("Draft2Digital") and url.startswith("https://books2read.com/"):
            slug = url.rsplit("/", 1)[-1]
            title = row.get("Product name", "").strip()
            price = float(row["Price per unit (USD)"]) if row.get("Price per unit (USD)", "").strip() else 4.99
            by_url[url] = {
                "id": f"d2d-{slug.lower()}",
                "division": "books",
                "platform": "Global Retailers (Apple Books, Kobo, B&N)",
                "title": title,
                "category": classify_book_category(title),
                "language": normalize_lang_code(row.get("Language", ""), title),
                "languageLabel": row.get("Language", "").strip() or "English",
                "priceUsd": price,
                "format": "Wide EPUB via Books2Read (150+ countries)",
                "description": row.get("Description", "").strip(),
                "url": url,
                "status": "live",
                "regions": "global",
            }

    CUSTOM_BOOK_COPY = {
        "payhip-bwprs": "Complete 9-book Berean Standard Bible devotional and Scripture study collection featuring 31 Days of Unshakeable Peace, Proverbs Wisdom in 3 Minutes, 40 Days Through the Wilderness, Blue-Collar & Entrepreneur Devotional, 100 Days of Gratitude & Praise, Names & Covenant Promises of God, Rooted in Christ, The Covenant Home, and Light in the Valley.",
        "payhip-zpmh7": "Complete 7-book Berean Standard Bible prayer library covering bold Scriptural prayers, midnight watch peace, praying God's promises for children and grandchildren, 5-minute morning resets, large-print bedside healing prayers, courtroom petition journals, and the prayers of Jesus and the apostles.",
        "payhip-twmu7": "Complete 7-book Christian deliverance and spiritual warfare library: 21-Day Deliverance Manual, Spiritual Warfare Pocket Guide, Breaking Strongholds, Prayers That Break Chains for Families, Armor of God Tactical Field Guide, Complete Scripture Deliverance Manual, and Psalms of Deliverance.",
        "payhip-uaqcx": "Flagship 12-title Berean Standard Bible study library anchored by the Momentum Bible (all 66 books ordered shortest-to-longest), Fast-Track New Testament, reading plans, workbooks, and Scripture study journals.",
        "payhip-p4t20": "Full 691-page Open English Bible (Commonwealth spelling edition) featuring the complete New Testament and selected Old Testament books formatted in a clean, distraction-free study PDF.",
        "payhip-bspnj": "Full 691-page Open English Bible (U.S. spelling edition) featuring the complete New Testament and selected Old Testament books formatted in a clean, distraction-free study PDF.",
    }
    internal_markers = (
        "payhip analytics",
        "independently checked",
        "seller visits",
        "checkout starts",
        "performance fields",
        "payhip active listing verified",
        "add to cart and buy now",
    )

    books = list(by_url.values())
    for b in books:
        raw_desc = (b.get("description") or "").strip()
        low = raw_desc.casefold()
        if b["id"] in CUSTOM_BOOK_COPY:
            b["description"] = CUSTOM_BOOK_COPY[b["id"]]
        elif not raw_desc or any(m in low for m in internal_markers):
            b["description"] = f"{b['title']} — {b['format']} ({b.get('languageLabel') or 'Multilingual'})."

    # Link sibling editions (Payhip + Amazon Kindle + Books2Read) across same normalized book title
    def _norm_book(t: str) -> str:
        t = re.sub(r"\(.*?\)", "", t).casefold()
        return re.sub(r"[^a-z0-9]+", " ", t).strip()

    groups: dict[str, list[dict]] = {}
    for b in books:
        groups.setdefault(_norm_book(b["title"]), []).append(b)
    for b in books:
        grp = groups.get(_norm_book(b["title"]), [b])
        links: list[dict] = []
        seen_u: set[str] = set()
        # Own primary link first
        primary_lbl = (
            "Payhip Instant Download" if b["platform"] == "Payhip"
            else ("Amazon Kindle Store" if b["platform"] == "Amazon Kindle" else "Books2Read (Apple/Kobo/B&N)")
        )
        links.append({"label": primary_lbl, "url": b["url"], "type": b["platform"].split()[0].lower()})
        seen_u.add(b["url"])
        for sib in grp:
            if sib["url"] in seen_u:
                continue
            seen_u.add(sib["url"])
            lbl = (
                "Payhip Instant Download" if sib["platform"] == "Payhip"
                else ("Amazon Kindle Store" if sib["platform"] == "Amazon Kindle" else "Books2Read (Apple/Kobo/B&N)")
            )
            entry_l: dict = {"label": lbl, "url": sib["url"], "type": sib["platform"].split()[0].lower()}
            if sib.get("asin"):
                entry_l["asin"] = sib["asin"]
            links.append(entry_l)
        b["links"] = links

    books.sort(key=lambda x: (-x["priceUsd"], x["title"].casefold()))
    return books


def convert_images() -> dict[str, str]:
    ASSETS_PRINTS.mkdir(parents=True, exist_ok=True)
    ASSETS_STUDIO.mkdir(parents=True, exist_ok=True)

    # Convert studio renders
    studio_map = {}
    for png in sorted(STUDIO_DIR.glob("*.png")):
        out = ASSETS_STUDIO / f"{png.stem}.webp"
        if not out.exists() or png.stat().st_mtime > out.stat().st_mtime:
            with Image.open(png) as im:
                im.thumbnail((1280, 960), Image.Resampling.LANCZOS)
                im.save(out, "WEBP", quality=82, method=4)
        studio_map[png.stem] = f"assets/studio/{out.name}"

    # Convert all 264 SKU CAD previews to compact 520x410 WebP
    for png in sorted(PREVIEWS_DIR.glob("*_cad.png")):
        sku = png.name.removesuffix("_cad.png")
        out = ASSETS_PRINTS / f"{sku}.webp"
        if not out.exists() or png.stat().st_mtime > out.stat().st_mtime:
            with Image.open(png) as im:
                im.thumbnail((520, 410), Image.Resampling.LANCZOS)
                im.save(out, "WEBP", quality=80, method=4)

    return studio_map


def build_prints_catalog(studio_map: dict[str, str]) -> list[dict]:
    raw = json.loads(PRINTS_JSON.read_text(encoding="utf-8"))
    out = []
    phase1_render = studio_map.get("phase1_planter_holiday", "")
    phase2_render = studio_map.get("phase2_white_clear_pa612cf", "")
    shared_studio = [
        studio_map.get("catalog_lookbook_grid", ""),
        studio_map.get("shop_hero_banner", ""),
        studio_map.get("social_promo_card", ""),
    ]

    stripe_by_sku: dict[str, str] = {}
    bundles_raw: list[dict] = []
    if STRIPE_EXPORT_JSON.exists():
        sp = json.loads(STRIPE_EXPORT_JSON.read_text(encoding="utf-8"))
        for row in sp.get("products", []):
            if row.get("sku") and row.get("payment_link"):
                stripe_by_sku[row["sku"]] = str(row["payment_link"]).strip()
        bundles_raw = sp.get("bundles", [])

    # Feature Holiday & Desk Stripe Bundles first with composite multi-SKU galleries
    bundle_meta = {
        "BUNDLE-XMAS-STOCKING": {
            "category": "Holiday & Winter Gift Bundles",
            "desc": "4-Pack Viral Christmas Stocking Stuffer Bundle: Secret Gift-Card Puzzle Box (BLK-MAZEBOX-21) + Pass-Through Vortex Cone (BLK-VORTEX-01) + Articulated Flexi Dragon (BLK-FLEX-REX) + Knurled Cryptex (BLK-CRYPTEX-14). Save 20% + stack XMAS20.",
            "note": "Save ~20% vs single items · Stack XMAS20 for extra 20% off",
        },
        "BUNDLE-XMAS-COZY": {
            "category": "Holiday & Winter Gift Bundles",
            "desc": "Cozy Holiday Home & Host 3-Pack: Modern Twisted Spiral Holiday Tree (BLK-XMAS-06) + 95mm Fluted Planter Pot (BLK-WAVE-05) + 4-Piece Hex Coasters (BLK-COAST-25). Save 20% + stack XMAS20.",
            "note": "Save ~20% vs single items · Stack XMAS20 for extra 20% off",
        },
        "BUNDLE-XMAS-TREE-ORNAMENTS": {
            "category": "Holiday & Winter Gift Bundles",
            "desc": "Winter Holiday Tree & Snowflake Ornament Set: Modern Twisted Holiday Tree (BLK-XMAS-06) + Faceted Winter Snowflake Ornament 6-Pack (BLK-SNOW-6PK). Save ~15% + stack XMAS20.",
            "note": "Save ~15% vs single items · Stack XMAS20 at checkout",
        },
        "BUNDLE-XMAS-APPLE-WFH": {
            "category": "Workspace & Desk Gift Bundles",
            "desc": "Apple 3-in-1 & Desk Command Holiday Bundle: 3-in-1 Phone, Watch & Earbuds Tree Stand (BLK-APL-3IN1) + 5-Slot Cable Anchor (BLK-CABLE-01) + Modular 3x2 EDC Valet & Gridfinity Tray (BLK-GRID-04). Save ~14% + stack XMAS20.",
            "note": "Save ~14% vs single items · Top Apple & WFH gift set",
        },
        "BUNDLE-XMAS-NASA-SPACE": {
            "category": "NASA & Aerospace Gift Bundles",
            "desc": "Space Explorer NASA Collector 3-Pack: Saturn V Silhouette Tower (BLK-NASA-SAT) + NASA Hubble 1:120 Model (BLK-NASA-HUB) + Lunar Crater Coaster Pair (BLK-NASA-MOON). Save ~15% + stack XMAS20.",
            "note": "Save ~15% vs single items · NASA collector holiday box",
        },
        "BUNDLE-XMAS-RPG-GAME": {
            "category": "Gaming & Battlestation Bundles",
            "desc": "Tabletop RPG & Card Gamer Gift Set: Baffle RPG Dice Tower + Tray (BLK-CASTLE-TOW) + 100-Card TCG Deck Box (BLK-DECK-26) + Dual 0-99 Rotary Health Counter Dial (BLK-LIFE-DIAL). Save ~15% + stack XMAS20.",
            "note": "Save ~15% vs single items · Ultimate gamer & D&D gift",
        },
        "BUNDLE-HOLIDAY-2PK": {
            "category": "Holiday & Winter Gift Bundles",
            "desc": "2-piece Matte Black PLA Holiday Shelf Pair: 95mm Fluted Ribbed Planter Pot (BLK-WAVE-05) + 125mm Modern Twisted Spiral Holiday Tree (BLK-XMAS-06). Save ~10% and ship together in 1 box with instant Stripe Checkout.",
            "note": "Save ~10% vs single items · Ships together before Christmas",
        },
        "BUNDLE-DESK-3PK": {
            "category": "Workspace & Desk Gift Bundles",
            "desc": "3-piece Matte Black PLA Desk Command Kit: 5-Slot Architectural Cable Anchor (BLK-CABLE-01), Under-Desk Headphone Hook (BLK-HEAD-02), and 62-Degree MagSafe Dock (BLK-DESK-03). Save ~10% with instant Stripe Checkout.",
            "note": "Save ~10% vs single items · Top tech gift bundle",
        },
        "BUNDLE-GAMER-3PK": {
            "category": "Gaming & Battlestation Bundles",
            "desc": "3-piece Matte Black PLA Gamer Command Pack: Dual Controller Vertical Tower (BLK-CTRL-13), Under-Desk Headphone Hook (BLK-HEAD-02), and 4-Piece Hex-Bevel Coaster Set (BLK-COAST-25). Save ~10% with instant Stripe Checkout.",
            "note": "Save ~10% vs single items · Ready-to-ship battlestation kit",
        },
        "BUNDLE-FIDGET-MEGA6": {
            "category": "Viral Fidgets & Puzzles",
            "desc": "6-Piece Viral Fidget Gift Box in Matte Black PLA: Vortex Spiral Cone (BLK-VORTEX-01), Twisted Pyramid (BLK-PYRAMID-02), Helical Ring Core (BLK-TORUS-05), 4-Ring Gimbal Gyro (BLK-GYRO-07), Planetary Gear Coaster (BLK-HERRCOAST-28) & Flexi Axolotl (BLK-FLEX-AXOL). Save ~19% + stack XMAS20.",
            "note": "Save ~19% vs single items · Ultimate holiday fidget box",
        },
        "BUNDLE-KITCHEN-BARISTA": {
            "category": "Home, Kitchen & Battery",
            "desc": "3-Piece Coffee & Kitchen Organizer Set in Matte Black PLA: 3-Lane Coffee Pod Gravity Organizer (BLK-COFFEE-30), 4-Pack Pantry Pour-Spout Nozzles (BLK-POURSPOUT) & 6-Pack Serrated Bag Clips (BLK-BAGCLIPS). Save ~17% + stack XMAS20.",
            "note": "Save ~17% vs single items · Kitchen & barista gift set",
        },
        "BUNDLE-PLANTER-TRIO": {
            "category": "Planters, Decor & Craft",
            "desc": "3-Piece Architectural Planter Trio in Matte Black PLA: Self-Watering Ribbed Planter Pot (BLK-SW-PLANTER), 120mm Tall Cylinder Planter (BLK-SUCC-FLUT) & 76mm Desktop Mini Planter (BLK-MINI-POT). Save ~16% + stack XMAS20.",
            "note": "Save ~16% vs single items · Architectural planter gift trio",
        },
        "BUNDLE-SKADIS-STUDIO": {
            "category": "Skadis & Printer Upgrades",
            "desc": "4-Piece IKEA Skadis Creator Wall Organizer Bundle in Matte Black PLA: Deep Tilted Cup (BLK-SKD-CUP), 160mm Floating Shelf (BLK-SKD-SHELF), 5-Peg Rail (BLK-SKD-HOOK5) & Over-Ear Headset Saddle (BLK-SKD-HEAD). Save ~16% + stack XMAS20.",
            "note": "Save ~16% vs single items · Complete Skadis creator pegboard kit",
        },
        "BUNDLE-GRIDFINITY-PRO": {
            "category": "Gridfinity Modular Systems",
            "desc": "4-Piece Gridfinity Workstation Bundle in Matte Black PLA: 4x4 Drawer Matrix Baseplate (BLK-GF-BP4X4), 1x2x4 Curved Scoop Bin (BLK-GF-1X2X4), 2x2x4 Quad-Cell Organizer (BLK-GF-2X2X4) & 25-Socket Hex Bit Block (BLK-GF-HEX25). Save ~17% + stack XMAS20.",
            "note": "Save ~17% vs single items · Maker & workshop Gridfinity starter box",
        },
    }
    for b in bundles_raw:
        bsku = str(b.get("id") or "").strip()
        pl_url = str(b.get("payment_link") or "").strip()
        if not bsku or not pl_url.startswith("https://buy.stripe.com/"):
            continue
        inc_imgs = [f"assets/prints/{it['sku']}.webp" for it in (b.get("items") or []) if it.get("sku") and (ASSETS_PRINTS / f"{it['sku']}.webp").exists()]
        gallery = list(dict.fromkeys([*inc_imgs, phase1_render, *shared_studio]))
        gallery = [x for x in gallery if x]
        bm = bundle_meta.get(bsku, {})
        out.append({
            "id": f"print-{bsku.lower()}",
            "sku": bsku,
            "division": "prints",
            "title": b.get("name") or bsku,
            "category": bm.get("category", "Holiday & Gift Bundles"),
            "filament": "Black PLA (Bundle Set)",
            "phase": 1,
            "isBundle": True,
            "availableNow": True,
            "priceUsd": round(float(b.get("unit_amount_cents", 0)) / 100.0, 2),
            "bundleNote": bm.get("note", "Save ~10% bundle discount · Ships together in 1 box"),
            "description": bm.get("desc") or f"ForgeLayer Studio multi-piece gift bundle ({bsku}).",
            "dims": "Multi-piece boxed set",
            "tags": ["christmas", "holiday", "gift", "bundle", bsku.lower()],
            "image": gallery[0] if gallery else phase1_render,
            "gallery": gallery,
            "language": "multi",
            "regions": "global",
            "status": "in_stock",
            "stripeUrl": pl_url,
            "url": pl_url,
            "links": [{"label": "Buy Now · Stripe Checkout", "url": pl_url, "type": "stripe"}],
        })

    for p in raw["products"]:
        sku = p["sku"]
        bbox = p.get("cad_stats", {}).get("bbox_mm", {})
        dims = f"{bbox.get('x', 0):.0f}×{bbox.get('y', 0):.0f}×{bbox.get('z', 0):.0f} mm" if bbox else ""
        mins = round((p.get("print_time_seconds") or 0) / 60)
        grams = p.get("slice_metrics", {}).get("filament_grams") or p.get("cad_stats", {}).get("estimated_filament_g")
        img_path = f"assets/prints/{sku}.webp"
        phase_render = phase1_render if p.get("available_now") else phase2_render
        gallery = [x for x in [img_path, phase_render, *shared_studio] if x]
        pl_url = (p.get("stripe_payment_link") or stripe_by_sku.get(sku) or "").strip()
        entry = {
            "id": f"print-{sku.lower()}",
            "sku": sku,
            "division": "prints",
            "title": p["name"],
            "category": p["category"],
            "filament": p["filament"],
            "phase": p["phase"],
            "availableNow": bool(p["available_now"]),
            "priceUsd": float(p["retail_price"]),
            "bundleNote": p.get("bundle_note", ""),
            "description": p.get("short_desc", ""),
            "dims": dims,
            "grams": round(float(grams), 1) if grams else None,
            "printMinutes": mins,
            "tags": p.get("tags", []),
            "image": img_path,
            "gallery": gallery,
            "language": "multi",
            "regions": "global",
            "status": "in_stock" if p["available_now"] else "phase2_upcoming",
        }
        if pl_url.startswith("https://buy.stripe.com/"):
            entry["stripeUrl"] = pl_url
            entry["url"] = pl_url
            entry["links"] = [{"label": "Buy Now · Stripe Checkout", "url": pl_url, "type": "stripe"}]
        out.append(entry)

    # Also include Instant Digital STL/3MF Creator Packs from digital_products.json
    if DIGITAL_PRINTS_JSON.exists():
        dig_raw = json.loads(DIGITAL_PRINTS_JSON.read_text(encoding="utf-8"))
        for d in dig_raw.get("digital_products", []):
            dsku = str(d.get("sku") or "").strip()
            pl_url = str(d.get("stripe_payment_link") or stripe_by_sku.get(dsku) or "").strip()
            if not dsku or not pl_url.startswith("https://buy.stripe.com/"):
                continue
            inc_imgs = [
                f"assets/prints/{inc}.webp"
                for inc in (d.get("included_skus") or [])
                if (ASSETS_PRINTS / f"{inc}.webp").exists()
            ]
            gallery = list(dict.fromkeys([*inc_imgs, phase1_render, *shared_studio]))
            gallery = [x for x in gallery if x]
            dentry = {
                "id": f"print-{dsku.lower()}",
                "sku": dsku,
                "division": "prints",
                "title": d.get("name") or dsku,
                "category": d.get("category", "Digital STL Instant Downloads"),
                "filament": d.get("filament", "Digital STL/3MF Instant Download"),
                "phase": 0,
                "isDigital": True,
                "fulfillmentType": "digital",
                "availableNow": True,
                "priceUsd": float(d.get("retail_price", 0.0)),
                "bundleNote": d.get("bundle_note", "Instant Digital STL + 3MF ZIP · No Shipping Wait"),
                "description": d.get("short_desc", ""),
                "dims": "Digital STL + 3MF Instant Download",
                "tags": [*list(d.get("tags", [])), "digital", "stl", "instant delivery"],
                "image": gallery[0] if gallery else phase1_render,
                "gallery": gallery,
                "language": "multi",
                "regions": "global",
                "status": "in_stock",
                "stripeUrl": pl_url,
                "url": pl_url,
                "links": [{"label": "Buy STL Pack · Instant Download", "url": pl_url, "type": "stripe"}],
            }
            out.append(dentry)

    # Prioritize Gift Bundles, Stripe Instant-Checkout Bestsellers, Digital STL Packs, Holiday SKUs, then Stock
    out.sort(key=lambda x: (
        not bool(x.get("isBundle")),
        not bool(x.get("isDigital")),
        not bool(x.get("stripeUrl")),
        not any(w in (x["title"] + " " + x["sku"]).lower() for w in ("xmas", "holiday", "snow", "3in1", "nasa", "castle", "flex", "vortex", "mazebox", "cryptex")),
        not bool(x.get("availableNow")),
    ))
    return out


def build_software_catalog() -> list[dict]:
    return [
        {
            "id": "soft-localkeep-ai",
            "division": "software",
            "category": "AI Workspace & Desktop",
            "title": "Local Keep AI",
            "subtitle": "Local-First Private AI Platform, Desktop Apps & CLI",
            "description": "Run open-weight AI models privately on your own hardware or connect cloud models. Ships with a Free browser tier, Desktop apps for macOS/Windows/Linux, Python CLI (local-keep-ai-cli), and 12 IDE/engine integrations.",
            "priceUsd": 0.0,
            "priceLabel": "Free tier · Plans from $19.99/mo",
            "pricingTiers": [
                "Free ($0/mo)",
                "Starter ($19.99/mo)",
                "Pro ($49.99/mo)",
                "Premium ($99.99/mo)",
                "Ultra ($199.99/mo)",
            ],
            "platforms": ["Web", "Windows (Microsoft Store)", "macOS / Linux / Windows (GitHub Releases)", "Python CLI (PyPI)"],
            "language": "multi",
            "languagesCount": 42,
            "status": "live",
            "url": "https://localkeep.ai",
            "links": [
                {"label": "Open Web App", "url": "https://localkeep.ai", "type": "web"},
                {"label": "Microsoft Store", "url": "https://apps.microsoft.com/detail/9nqwj9qjh409", "type": "msstore"},
                {"label": "Desktop Binaries (v1.28.52)", "url": "https://github.com/laynef/sage-desktop-releases/releases/latest", "type": "github"},
                {"label": "CLI on PyPI", "url": "https://pypi.org/project/local-keep-ai-cli/", "type": "pypi"},
            ],
        },
        {
            "id": "soft-fire-app",
            "division": "software",
            "category": "Mobile & Personal Finance",
            "title": "F.I.R.E. — Financial Independence Retire Early",
            "subtitle": "Stocks, Debt Payoff & Passive Income Android App",
            "description": "Track investments, reduce debt, model compound growth, and plan your path to financial independence and early retirement from Android.",
            "priceUsd": 0.0,
            "priceLabel": "Free on Google Play",
            "platforms": ["Android (Google Play)"],
            "language": "multi",
            "languagesCount": 80,
            "status": "live",
            "url": "https://play.google.com/store/apps/details?id=org.fireinvestments.prod",
            "playPackage": "org.fireinvestments.prod",
            "links": [
                {"label": "Google Play Store", "url": "https://play.google.com/store/apps/details?id=org.fireinvestments.prod", "type": "play"},
            ],
        },
        {
            "id": "soft-answermate-pro",
            "division": "software",
            "category": "Browser Extensions",
            "title": "AnswerMate Pro — AI Study Assistant",
            "subtitle": "100% Free AI Homework Helper & Study Extension",
            "description": "Get step-by-step study explanations, topic breakdowns, and instant question assistance directly in Chrome with zero ads.",
            "priceUsd": 0.0,
            "priceLabel": "Free on Chrome Web Store",
            "platforms": ["Google Chrome / Chromium"],
            "language": "multi",
            "status": "live",
            "url": "https://chromewebstore.google.com/detail/answermate-pro-ai-study-a/lgbagbdioahbpoodmihgdalmccfmdnph",
            "links": [
                {"label": "Chrome Web Store", "url": "https://chromewebstore.google.com/detail/answermate-pro-ai-study-a/lgbagbdioahbpoodmihgdalmccfmdnph", "type": "cws"},
            ],
        },
        {
            "id": "soft-hired-always",
            "division": "software",
            "category": "Browser Extensions",
            "title": "Hired Always — AI Job Application Assistant",
            "subtitle": "100% Free Forever Job Autofill & Application Tracker",
            "description": "Autofill job applications across Greenhouse, Lever, Workday, Ashby, BambooHR, Workable, Jobvite, and SmartRecruiters while tracking every application locally.",
            "priceUsd": 0.0,
            "priceLabel": "Free on Chrome Web Store",
            "platforms": ["Google Chrome / Chromium"],
            "language": "multi",
            "status": "live",
            "url": "https://chromewebstore.google.com/detail/free-ai-job-application-c/kedoofhdliinkiibdljbplolfnbhaiia",
            "links": [
                {"label": "Chrome Web Store", "url": "https://chromewebstore.google.com/detail/free-ai-job-application-c/kedoofhdliinkiibdljbplolfnbhaiia", "type": "cws"},
            ],
        },
        {
            "id": "soft-bibletrumper",
            "division": "software",
            "category": "Web Platforms & Study Tools",
            "title": "BibleTrumper Sanctuary",
            "subtitle": "Free Online Bible Reader & Original-Language Study Suite",
            "description": "Read Scripture online, compare translations, look up verses, and explore original-language Bible study resources completely free.",
            "priceUsd": 0.0,
            "priceLabel": "Free Forever",
            "platforms": ["Web / PWA"],
            "language": "multi",
            "status": "live",
            "url": "https://www.bibletrumper.net/",
            "links": [
                {"label": "Open BibleTrumper", "url": "https://www.bibletrumper.net/", "type": "web"},
            ],
        },
        # IDE, Game Engine & VCS Integrations (Local Keep AI)
        {
            "id": "int-vscode",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for VS Code",
            "subtitle": "Sidebar chat, inline refactoring & command palette for VS Code",
            "description": "Run local or cloud AI directly in Visual Studio Code 1.85+ via Local Keep AI CLI.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["VS Code"],
            "language": "multi",
            "status": "live",
            "url": "https://marketplace.visualstudio.com/items?itemName=LocalKeepAI.local-keep-ai",
            "links": [
                {"label": "VS Code Marketplace", "url": "https://marketplace.visualstudio.com/items?itemName=LocalKeepAI.local-keep-ai", "type": "marketplace"},
                {"label": "GitHub Source", "url": "https://github.com/laynef/localkeep-vscode", "type": "github"},
            ],
        },
        {
            "id": "int-cursor",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for Cursor",
            "subtitle": "Private offline LLM extension via Open VSX",
            "description": "Bring private local models into Cursor via Open VSX alongside Cursor's built-in features.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Cursor"],
            "language": "multi",
            "status": "live",
            "url": "https://open-vsx.org/extension/localkeepai/local-keep-ai-cursor",
            "links": [
                {"label": "Open VSX", "url": "https://open-vsx.org/extension/localkeepai/local-keep-ai-cursor", "type": "marketplace"},
                {"label": "GitHub Source", "url": "https://github.com/laynef/localkeep-cursor", "type": "github"},
            ],
        },
        {
            "id": "int-jetbrains",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for JetBrains IDEs",
            "subtitle": "IntelliJ, PyCharm, WebStorm, GoLand, CLion & Android Studio",
            "description": "Dedicated tool window and right-click Explain/Refactor actions across JetBrains 2023.1+ IDEs.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["JetBrains"],
            "language": "multi",
            "status": "live",
            "url": "https://plugins.jetbrains.com/plugin/33470-local-keep-ai",
            "links": [
                {"label": "JetBrains Marketplace", "url": "https://plugins.jetbrains.com/plugin/33470-local-keep-ai", "type": "marketplace"},
                {"label": "GitHub Source", "url": "https://github.com/laynef/localkeep-jetbrains", "type": "github"},
            ],
        },
        {
            "id": "int-eclipse",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for Eclipse",
            "subtitle": "Local-first AI chat, file explanation & test generation in Eclipse",
            "description": "Eclipse 2023-03+ plugin supporting 1,000+ local and hosted models via Eclipse Marketplace and GitHub Pages update site.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Eclipse IDE"],
            "language": "multi",
            "status": "live",
            "url": "https://marketplace.eclipse.org/content/local-keep-ai",
            "links": [
                {"label": "Eclipse Marketplace", "url": "https://marketplace.eclipse.org/content/local-keep-ai", "type": "marketplace"},
                {"label": "GitHub Source", "url": "https://github.com/laynef/localkeep-eclipse", "type": "github"},
            ],
        },
        {
            "id": "int-godot",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for Godot 4",
            "subtitle": "In-editor AI dock & script helper in Godot Asset Library",
            "description": "Godot 4.0+ editor addon to inspect and explain GDScript/C# scripts using local models.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Godot 4"],
            "language": "multi",
            "status": "live",
            "url": "https://godotengine.org/asset-library/asset/5402",
            "links": [
                {"label": "Godot Asset Library", "url": "https://godotengine.org/asset-library/asset/5402", "type": "marketplace"},
                {"label": "GitHub Source", "url": "https://github.com/laynef/localkeep-godot", "type": "github"},
            ],
        },
        {
            "id": "int-unity",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for Unity Editor",
            "subtitle": "C# script explanation, NUnit test generation & refactoring via OpenUPM",
            "description": "Dockable chat window and Assets context-menu tools for Unity 2021.3 LTS+.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Unity Editor"],
            "language": "multi",
            "status": "live",
            "url": "https://openupm.com/packages/ai.localkeep.unity/",
            "links": [
                {"label": "OpenUPM Registry", "url": "https://openupm.com/packages/ai.localkeep.unity/", "type": "marketplace"},
                {"label": "GitHub Source", "url": "https://github.com/laynef/localkeep-unity", "type": "github"},
            ],
        },
        {
            "id": "int-unreal",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for Unreal Engine",
            "subtitle": "Dockable UE 5.3+ C++ editor AI chat plugin",
            "description": "Async Unreal Editor slate panel backed by your local or cloud Local Keep AI CLI session.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Unreal Engine 5"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/localkeep-unreal/releases/latest",
            "links": [
                {"label": "Download Release", "url": "https://github.com/laynef/localkeep-unreal/releases/latest", "type": "github"},
            ],
        },
        {
            "id": "int-neovim",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "lk.nvim — Local Keep AI for Neovim / Vim",
            "subtitle": "Floating chat window & :Sage commands with zero daemon overhead",
            "description": "Install via lazy.nvim or vim-plug for Neovim 0.9+.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Neovim / Vim"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/lk.nvim",
            "links": [{"label": "GitHub Repo", "url": "https://github.com/laynef/lk.nvim", "type": "github"}],
        },
        {
            "id": "int-sublime",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for Sublime Text",
            "subtitle": "Command-palette AI coding commands for Sublime Text 4",
            "description": "Explain selection, refactor, generate tests, and run agentic tasks directly in Sublime Text build 4107+.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Sublime Text 4"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/localkeep-sublime",
            "links": [{"label": "GitHub Repo", "url": "https://github.com/laynef/localkeep-sublime", "type": "github"}],
        },
        {
            "id": "int-zed",
            "division": "software",
            "category": "IDE & Game Engine Plugins",
            "title": "Local Keep AI for Zed",
            "subtitle": "Context server extension for Zed's agent panel",
            "description": "Exposes local models and project file context inside Zed's native agent panel.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Zed Editor"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/localkeep-zed",
            "links": [{"label": "GitHub Repo", "url": "https://github.com/laynef/localkeep-zed", "type": "github"}],
        },
        {
            "id": "int-gh-cli",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "gh-lk — GitHub CLI Extension",
            "subtitle": "Review PRs, summarize diffs & draft descriptions locally",
            "description": "Run `gh extension install laynef/gh-lk` for private local AI PR reviews in your terminal.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["GitHub CLI"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/gh-lk",
            "links": [{"label": "GitHub Repo", "url": "https://github.com/laynef/gh-lk", "type": "github"}],
        },
        {
            "id": "int-git-hooks",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "Local Keep AI Git Hooks",
            "subtitle": "Automatic local commit message drafting from staged diffs",
            "description": "Lightweight git hooks that draft commit messages strictly from staged diffs.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Git"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/localkeep-git-hooks",
            "links": [{"label": "GitHub Repo", "url": "https://github.com/laynef/localkeep-git-hooks", "type": "github"}],
        },
        {
            "id": "dev-npm-cli-builder",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "@lfaler/cli-builder",
            "subtitle": "Build custom Node.js CLIs with automatic unit tests",
            "description": "Open-source npm package for scaffolding CLI commands with automatically generated tests.",
            "priceUsd": 0.0,
            "priceLabel": "Free · npm",
            "platforms": ["Node.js / npm"],
            "language": "multi",
            "status": "live",
            "url": "https://www.npmjs.com/package/@lfaler/cli-builder",
            "links": [
                {"label": "npm Package", "url": "https://www.npmjs.com/package/@lfaler/cli-builder", "type": "npm"},
                {"label": "GitHub", "url": "https://github.com/laynef/CLI-Builder", "type": "github"},
            ],
        },
        {
            "id": "dev-npm-csv-json",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "@lfaler/csv-to-json",
            "subtitle": "CLI CSV to JSON converter for database migrations",
            "description": "Fast Node.js CLI tool converting CSV datasets into JSON for Mongo/SQL migrations.",
            "priceUsd": 0.0,
            "priceLabel": "Free · npm",
            "platforms": ["Node.js / npm"],
            "language": "multi",
            "status": "live",
            "url": "https://www.npmjs.com/package/@lfaler/csv-to-json",
            "links": [
                {"label": "npm Package", "url": "https://www.npmjs.com/package/@lfaler/csv-to-json", "type": "npm"},
                {"label": "GitHub", "url": "https://github.com/laynef/CSV-to-JSON", "type": "github"},
            ],
        },
        {
            "id": "dev-npm-retro-rn",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "@lfaler/retro-react-native",
            "subtitle": "Convert web CSS into React Native StyleSheet JSON",
            "description": "Open-source utility transforming CSS stylesheets into React Native style objects.",
            "priceUsd": 0.0,
            "priceLabel": "Free · npm",
            "platforms": ["React Native / npm"],
            "language": "multi",
            "status": "live",
            "url": "https://www.npmjs.com/package/@lfaler/retro-react-native",
            "links": [
                {"label": "npm Package", "url": "https://www.npmjs.com/package/@lfaler/retro-react-native", "type": "npm"},
                {"label": "GitHub", "url": "https://github.com/laynef/Web-CSS-to-React-Native-Styles-Convertor", "type": "github"},
            ],
        },
        {
            "id": "dev-node-multithreaded",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "Make-Your-Nodejs-Server-Multithreaded",
            "subtitle": "Single-file multithreading scaling helper for Node.js servers",
            "description": "Drop-in worker/cluster utility for scaling Node.js HTTP servers across CPU cores.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Node.js"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/Make-Your-Nodejs-Server-Multithreaded",
            "links": [{"label": "GitHub Repo", "url": "https://github.com/laynef/Make-Your-Nodejs-Server-Multithreaded", "type": "github"}],
        },
        {
            "id": "dev-railsonnode",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "RailsOnNode & Scaffolding Suite",
            "subtitle": "Full-stack Node.js framework with automatic API docs & generators",
            "description": "Open-source backend scaffolding tools across Node.js (RailsOnNode), Ruby on Rails (RailsPlusPlus), and Laravel (LaravelPlusPlus).",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["Node.js / Rails / Laravel"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/RailsOnNode",
            "links": [
                {"label": "RailsOnNode", "url": "https://github.com/laynef/RailsOnNode", "type": "github"},
                {"label": "RailsPlusPlus", "url": "https://github.com/laynef/RailsPlusPlus", "type": "github"},
                {"label": "LaravelPlusPlus", "url": "https://github.com/laynef/LaravelPlusPlus", "type": "github"},
            ],
        },
        {
            "id": "dev-honeybee",
            "division": "software",
            "category": "Developer & Open-Source Tools",
            "title": "HoneyBee Spellchecker & Secure CORS",
            "subtitle": "Fast spellchecking & strict non-wildcard Node.js CORS middleware",
            "description": "Open-source developer utilities including HoneyBee Spellchecker and node-secure-cors.",
            "priceUsd": 0.0,
            "priceLabel": "Free · Open Source",
            "platforms": ["JavaScript / Node.js"],
            "language": "multi",
            "status": "live",
            "url": "https://github.com/laynef/HoneyBeeSpellchecker",
            "links": [
                {"label": "HoneyBee Spellchecker", "url": "https://github.com/laynef/HoneyBeeSpellchecker", "type": "github"},
                {"label": "node-secure-cors", "url": "https://github.com/laynef/node-secure-cors", "type": "github"},
            ],
        },
    ]


def attach_software_galleries(software: list[dict], sw_galleries: dict[str, list[str]]) -> list[str]:
    pkg_commands = {
        "dev-npm-cli-builder": ("npm install @lfaler/cli-builder", ["Fluent CLI command & flag builder", "Zero boilerplate argument parsing", "Automated help menus & validation"]),
        "dev-npm-csv-json": ("npm install @lfaler/csv-to-json", ["Streams large CSV files to clean JSON", "Automatic header normalization", "Node.js TypeScript/ESM ready"]),
        "dev-npm-retro-rn": ("npm install @lfaler/retro-react-native", ["Translates CSS rules into React Native styles", "Speeds up cross-platform UI styling", "Lightweight AST transform"]),
        "dev-node-multithreaded": ("git clone https://github.com/laynef/Make-Your-Nodejs-Server-Multithreaded", ["Drop-in cluster & worker scaling helper", "Distributes traffic across all CPU cores", "Zero rewrite needed for Node servers"]),
        "dev-railsonnode": ("git clone https://github.com/laynef/RailsOnNode", ["Full-stack Node.js MVC & API generator", "Paired RailsPlusPlus & LaravelPlusPlus suites", "Automatic route & OpenAPI scaffolding"]),
        "dev-honeybee": ("git clone https://github.com/laynef/HoneyBeeSpellchecker", ["Fast spellchecking & edit-distance scoring", "Includes node-secure-cors strict middleware", "Zero external runtime bloat"]),
    }
    fallback = sw_galleries.get("__fallback__", [])
    for s in software:
        if s["id"] in sw_galleries and sw_galleries[s["id"]]:
            gallery = sw_galleries[s["id"]]
        elif s["id"] in pkg_commands:
            cmd, feats = pkg_commands[s["id"]]
            gallery = media_builder.build_package_gallery(s["id"], s["title"], s.get("subtitle", ""), s.get("url", ""), cmd, feats)
        else:
            gallery = list(fallback)
        s["gallery"] = gallery
        s["image"] = gallery[0]
    return fallback


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    studio_map = convert_images()
    sw_galleries = media_builder.build_software_galleries()
    book_assets, _, book_fallback = media_builder.build_books_assets()

    software = build_software_catalog()
    sw_fallback = attach_software_galleries(software, sw_galleries)

    books = build_books_catalog()
    for b in books:
        g = media_builder.assign_book_gallery(b, book_assets, book_fallback)
        b["gallery"] = g
        b["image"] = g[0]

    prints = build_prints_catalog(studio_map)

    # Tag holiday gift funnels across all divisions for high-conversion Christmas filtering
    holiday_kws = ("xmas", "holiday", "snow", "tree", "candle", "controller", "magsafe", "coaster", "coffee", "bible", "prayer", "devotional", "library", "vault", "gift", "bundle", "local keep")
    for item in [*software, *books, *prints]:
        gtags: set[str] = set()
        text_hay = f"{item.get('title', '')} {item.get('sku', '')} {item.get('category', '')} {' '.join(item.get('tags', []))}".casefold()
        if item.get("isBundle") or "bundle" in text_hay or "library" in text_hay or "vault" in text_hay:
            gtags.add("bundle")
        if item.get("stripeUrl"):
            gtags.add("stripe-instant")
        if 0 < float(item.get("priceUsd") or 0) <= 20.0:
            gtags.add("under-20")
        if any(k in text_hay for k in holiday_kws) or item.get("isBundle") or item.get("stripeUrl"):
            gtags.add("holiday-gift")
        if item.get("division") in ("books", "software") or item.get("isDigital"):
            gtags.add("instant-digital")
        item["giftTags"] = sorted(gtags)
        item["detailPath"] = f"p/{item['id']}/"
        item["redirectPath"] = f"go/{item['id']}/"
        if item.get("sku"):
            item["skuRedirectPath"] = f"go/{item['sku'].lower()}/"
    print_fallback = [
        x for x in [
            studio_map.get("shop_hero_banner", ""),
            studio_map.get("catalog_lookbook_grid", ""),
            studio_map.get("phase1_planter_holiday", ""),
            studio_map.get("social_promo_card", ""),
        ] if x
    ]

    catalog = {
        "updatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "company": {
            "name": "Man Of Tech LLC",
            "owner": "Layne Faler",
            "domain": "manoftechllc.com",
            "email": "laynefaler@gmail.com",
            "productEmail": "info@localkeep.ai",
            "phone": "+1 (669) 649-8725",
            "address": "611 N Occidental Boulevard, Apt 9, Los Angeles, CA 90026, United States",
        },
        "studioImages": studio_map,
        "fallbackGalleries": {
            "software": sw_fallback,
            "books": book_fallback,
            "prints": print_fallback,
        },
        "counts": {
            "software": len(software),
            "books": len(books),
            "prints": len(prints),
            "total": len(software) + len(books) + len(prints),
        },
        "software": software,
        "books": books,
        "prints": prints,
    }
    out_file = DATA_DIR / "catalog.json"
    out_file.write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {out_file}: {catalog['counts']} ({out_file.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
