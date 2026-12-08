#!/usr/bin/env python3
"""Build verified static catalog JSON and optimized WebP assets for manoftechllc.com."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSETS_PRINTS = ROOT / "assets" / "prints"
ASSETS_STUDIO = ROOT / "assets" / "studio"
DATA_DIR = ROOT / "data"

CHANNEL_CSV = (
    Path.home()
    / "Desktop"
    / "A Follower of Christ"
    / "Publishing_Pipelines"
    / "automation_state"
    / "product_channel_catalog.csv"
)
LIVE_CSV = (
    Path.home()
    / "Desktop"
    / "A Follower of Christ"
    / "Publishing_Pipelines"
    / "LIVE_AND_SUBMITTED_PRODUCTS_2026-12-07.csv"
)
PRINTS_JSON = (
    Path.home() / "Documents" / "3-D Printed Items" / "3d_print_shop" / "catalog" / "products.json"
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
    c1 = list(csv.DictReader(CHANNEL_CSV.open(newline="", encoding="utf-8-sig")))
    c2 = list(csv.DictReader(LIVE_CSV.open(newline="", encoding="utf-8-sig")))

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

    books = list(by_url.values())
    for b in books:
        if not b["description"]:
            b["description"] = f"{b['title']} — {b['format']}."
    books.sort(key=lambda x: (-x["priceUsd"], x["title"].casefold()))
    return books


def convert_images() -> dict[str, str]:
    ASSETS_PRINTS.mkdir(parents=True, exist_ok=True)
    ASSETS_STUDIO.mkdir(parents=True, exist_ok=True)

    # Convert studio renders
    studio_map = {}
    for png in sorted(STUDIO_DIR.glob("*.png")):
        out = ASSETS_STUDIO / f"{png.stem}.webp"
        with Image.open(png) as im:
            im.thumbnail((1280, 960), Image.Resampling.LANCZOS)
            im.save(out, "WEBP", quality=82, method=6)
        studio_map[png.stem] = f"assets/studio/{out.name}"

    # Convert all 264 SKU CAD previews to compact 520x410 WebP
    for png in sorted(PREVIEWS_DIR.glob("*_cad.png")):
        sku = png.name.removesuffix("_cad.png")
        out = ASSETS_PRINTS / f"{sku}.webp"
        with Image.open(png) as im:
            im.thumbnail((520, 410), Image.Resampling.LANCZOS)
            im.save(out, "WEBP", quality=80, method=6)

    return studio_map


def build_prints_catalog() -> list[dict]:
    raw = json.loads(PRINTS_JSON.read_text(encoding="utf-8"))
    out = []
    for p in raw["products"]:
        sku = p["sku"]
        bbox = p.get("cad_stats", {}).get("bbox_mm", {})
        dims = f"{bbox.get('x', 0):.0f}×{bbox.get('y', 0):.0f}×{bbox.get('z', 0):.0f} mm" if bbox else ""
        mins = round((p.get("print_time_seconds") or 0) / 60)
        grams = p.get("slice_metrics", {}).get("filament_grams") or p.get("cad_stats", {}).get("estimated_filament_g")
        img_path = f"assets/prints/{sku}.webp"
        out.append({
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
            "language": "multi",
            "regions": "global",
            "status": "in_stock" if p["available_now"] else "phase2_upcoming",
        })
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


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    studio_map = convert_images()
    software = build_software_catalog()
    books = build_books_catalog()
    prints = build_prints_catalog()

    catalog = {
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
