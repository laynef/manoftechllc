#!/usr/bin/env python3
"""Sync Man Of Tech LLC catalog JSON with live public APIs (zero Google dependencies)."""

from __future__ import annotations

import base64
import copy
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "catalog.json"
USER_AGENT = "Mozilla/5.0 (compatible; ManOfTechCatalogSync/1.0; +https://manoftechllc.com)"
LAUNCH_CUTOFF_ISO = "2026-12-08T00:00:00Z"

PENDING_PLAY_APPS = [
    {
        "id": "soft-local-keep-mobile",
        "package": "com.sageworksai.mobile",
        "category": "AI Workspace & Desktop",
        "title": "Local Keep AI Mobile",
        "subtitle": "On-Device & Cloud Private AI Assistant for Android",
        "description": "Mobile companion for Local Keep AI across Android devices.",
        "priceUsd": 0.0,
        "priceLabel": "Free on Google Play",
        "platforms": ["Android (Google Play)"],
        "language": "multi",
    },
    {
        "id": "soft-budget-helper",
        "package": "com.budgethelper.app",
        "category": "Mobile & Personal Finance",
        "title": "Budget Helper",
        "subtitle": "Simple Personal & Household Budget Planner",
        "description": "Track monthly income, expenses, and savings targets privately.",
        "priceUsd": 0.0,
        "priceLabel": "Free on Google Play",
        "platforms": ["Android (Google Play)"],
        "language": "multi",
    },
    {
        "id": "soft-graphix-camera",
        "package": "com.graphix.camera",
        "category": "Creative & Media Apps",
        "title": "Graphix Camera",
        "subtitle": "Creative Photography & Camera Effects App",
        "description": "Capture stylized photography and visual effects on Android.",
        "priceUsd": 0.0,
        "priceLabel": "Free on Google Play",
        "platforms": ["Android (Google Play)"],
        "language": "multi",
    },
    {
        "id": "soft-music-transposer",
        "package": "org.musictransposer.production",
        "category": "Creative & Media Apps",
        "title": "Music Transposer",
        "subtitle": "Instant Key & Chord Transposition Tool",
        "description": "Transpose songs, chord charts, and keys accurately on Android.",
        "priceUsd": 0.0,
        "priceLabel": "Free on Google Play",
        "platforms": ["Android (Google Play)"],
        "language": "multi",
    },
]


def fetch_json(url: str, headers: dict[str, str] | None = None) -> dict | list | None:
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    for attempt in range(2):
        req = urllib.request.Request(url, headers=req_headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                if resp.status != 200:
                    return None
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError):
            if attempt == 0:
                import time  # noqa: PLC0415
                time.sleep(0.5)
                continue
            return None
    return None


def url_is_live(url: str) -> bool:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            return resp.status == 200
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
        return False


def github_headers() -> dict[str, str]:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        try:
            import subprocess  # noqa: PLC0415
            gh_bin = "/usr/local/bin/gh" if Path("/usr/local/bin/gh").exists() else "gh"
            proc = subprocess.run([gh_bin, "auth", "token"], capture_output=True, text=True, timeout=4, check=False)
            if proc.returncode == 0 and proc.stdout.strip():
                token = proc.stdout.strip()
        except Exception:
            pass
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def normalize_gh_slug(url: str) -> str | None:
    if "github.com/" not in url:
        return None
    parts = urllib.parse.urlparse(url).path.strip("/").split("/")
    if len(parts) >= 2:
        return f"{parts[0].lower()}/{parts[1].lower()}"
    return None


def sync_localkeep_live(software: list[dict]) -> None:
    item = next((x for x in software if x.get("id") == "soft-localkeep-ai"), None)
    if not item:
        return

    rel = fetch_json("https://api.github.com/repos/laynef/sage-desktop-releases/releases/latest", github_headers())
    if isinstance(rel, dict) and rel.get("tag_name"):
        tag = str(rel["tag_name"]).strip()
        for lnk in item.get("links", []):
            if lnk.get("type") == "github":
                lnk["label"] = f"Desktop Binaries ({tag})"
                lnk["url"] = rel.get("html_url") or "https://github.com/laynef/sage-desktop-releases/releases/latest"

    pypi = fetch_json("https://pypi.org/pypi/local-keep-ai-cli/json")
    if isinstance(pypi, dict) and isinstance(pypi.get("info"), dict) and pypi["info"].get("version"):
        ver = str(pypi["info"]["version"]).strip()
        for lnk in item.get("links", []):
            if lnk.get("type") == "pypi":
                lnk["label"] = f"CLI on PyPI (v{ver})"

    itunes = fetch_json("https://itunes.apple.com/lookup?id=6766969757")
    if isinstance(itunes, dict):
        results = itunes.get("results") or []
        links = item.setdefault("links", [])
        platforms = item.setdefault("platforms", [])
        if results:
            app_url = str(results[0].get("trackViewUrl") or "https://apps.apple.com/us/app/local-keep-ai/id6766969757")
            app_link = next((x for x in links if x.get("type") == "appstore"), None)
            if app_link:
                app_link["url"] = app_url
            else:
                links.insert(1, {"label": "Apple App Store", "url": app_url, "type": "appstore"})
            if "Apple App Store" not in platforms:
                platforms.append("Apple App Store")


def sync_pending_play_apps(software: list[dict]) -> None:
    existing_ids = {x.get("id") for x in software}
    existing_urls = {x.get("url") for x in software}
    for app in PENDING_PLAY_APPS:
        play_url = f"https://play.google.com/store/apps/details?id={app['package']}"
        if app["id"] in existing_ids or play_url in existing_urls:
            continue
        if url_is_live(play_url):
            software.append({
                "id": app["id"],
                "division": "software",
                "category": app["category"],
                "title": app["title"],
                "subtitle": app["subtitle"],
                "description": app["description"],
                "priceUsd": app["priceUsd"],
                "priceLabel": app["priceLabel"],
                "platforms": app["platforms"],
                "language": app["language"],
                "status": "live",
                "playPackage": app["package"],
                "url": play_url,
                "links": [{"label": "Google Play Store", "url": play_url, "type": "play"}],
            })


def sync_npm_packages(software: list[dict]) -> None:
    res = fetch_json("https://registry.npmjs.org/-/v1/search?text=maintainer:lfaler&size=50")
    if not isinstance(res, dict):
        return
    existing_npm = {}
    for item in software:
        for lnk in item.get("links", []):
            if lnk.get("type") == "npm" or "npmjs.com/package/" in (lnk.get("url") or ""):
                pkg_name = urllib.parse.unquote((lnk.get("url") or "").split("/package/")[-1].strip("/"))
                existing_npm[pkg_name] = item
        if "npmjs.com/package/" in (item.get("url") or ""):
            pkg_name = urllib.parse.unquote(item["url"].split("/package/")[-1].strip("/"))
            existing_npm[pkg_name] = item

    for obj in res.get("objects") or []:
        pkg = obj.get("package") or {}
        name = pkg.get("name")
        version = pkg.get("version")
        if not name or not version:
            continue
        npm_url = pkg.get("links", {}).get("npm") or f"https://www.npmjs.com/package/{name}"
        if name in existing_npm:
            item = existing_npm[name]
            item["priceLabel"] = f"Free · npm v{version}"
            if pkg.get("description") and not item.get("description"):
                item["description"] = pkg["description"]
            continue

        # Automatically publish newly created packages or scoped @lfaler/* tools
        date_str = str(pkg.get("date") or "")
        if name.startswith("@lfaler/") or date_str >= LAUNCH_CUTOFF_ISO:
            slug = name.lstrip("@").replace("/", "-")
            links = [{"label": f"npm (v{version})", "url": npm_url, "type": "npm"}]
            repo_url = pkg.get("links", {}).get("repository")
            if repo_url and "yourusername" not in repo_url and str(repo_url).startswith(("http://", "https://")):
                links.append({"label": "Source Repo", "url": repo_url, "type": "github"})
            software.append({
                "id": f"npm-{slug}",
                "division": "software",
                "category": "Developer & Open-Source Tools",
                "title": name,
                "subtitle": pkg.get("description") or f"Published npm package v{version}",
                "description": pkg.get("description") or f"{name} published by Man Of Tech LLC on npm.",
                "priceUsd": 0.0,
                "priceLabel": f"Free · npm v{version}",
                "platforms": ["Node.js / npm"],
                "language": "multi",
                "status": "live",
                "url": npm_url,
                "links": links,
            })


def _trim_words(text: str, max_chars: int = 90) -> str:
    clean = " ".join(str(text or "").split())
    if len(clean) <= max_chars:
        return clean
    cut = clean[: max(1, max_chars - 1)].rsplit(" ", 1)[0].rstrip(",;:-")
    return f"{cut}…" if cut else clean[: max_chars - 1] + "…"


def sync_github_repos(software: list[dict]) -> None:
    known_slugs: set[str] = {"laynef/manoftechllc"}
    for item in software:
        for u in [item.get("url", ""), *(x.get("url", "") for x in item.get("links", []))]:
            slug = normalize_gh_slug(u)
            if slug:
                known_slugs.add(slug)

    repos: list[dict] = []
    for page in (1, 2):
        chunk = fetch_json(
            f"https://api.github.com/users/laynef/repos?sort=updated&per_page=100&type=owner&page={page}",
            github_headers(),
        )
        if not isinstance(chunk, list) or not chunk:
            break
        repos.extend(chunk)
        if len(chunk) < 100:
            break

    for r in repos:
        if r.get("fork") or r.get("archived"):
            continue
        full_name = str(r.get("full_name") or "").lower()
        name = str(r.get("name") or "")
        if not full_name or full_name in known_slugs:
            continue

        topics = {str(t).lower() for t in (r.get("topics") or [])}
        created_at = str(r.get("created_at") or "")
        desc = str(r.get("description") or "").strip()
        is_explicit_product = (
            bool({"manoftechllc", "product", "localkeep"} & topics)
            or name.lower().startswith(("localkeep-", "sage-"))
            or (created_at >= LAUNCH_CUTOFF_ISO and bool(desc))
        )
        if not is_explicit_product:
            continue

        html_url = r.get("html_url")
        if not html_url:
            continue
        links = [{"label": "GitHub Repo", "url": html_url, "type": "github"}]
        homepage = str(r.get("homepage") or "").strip()
        if homepage.startswith("https://") and homepage != html_url:
            links.insert(0, {"label": "Product Site", "url": homepage, "type": "web"})
        software.append({
            "id": f"gh-{name.lower()}",
            "division": "software",
            "category": "AI & Developer Integrations" if "localkeep" in name.lower() else "Developer & Open-Source Tools",
            "title": name,
            "subtitle": _trim_words(desc, 90) if desc else "Open-source software by Man Of Tech LLC",
            "description": desc or f"Public GitHub repository {full_name} by Man Of Tech LLC.",
            "priceUsd": 0.0,
            "priceLabel": "Free · GitHub",
            "platforms": [r.get("language") or "GitHub"],
            "language": "multi",
            "status": "live",
            "url": links[0]["url"],
            "links": links,
        })
        known_slugs.add(full_name)


def sync_stripe_products(catalog: dict) -> None:
    stripe_key = os.environ.get("STRIPE_READONLY_KEY", "").strip()
    if not stripe_key:
        return
    auth = base64.b64encode(f"{stripe_key}:".encode("utf-8")).decode("ascii")
    headers = {"Authorization": f"Basic {auth}"}

    prods = fetch_json("https://api.stripe.com/v1/products?active=true&limit=100&expand[]=data.default_price", headers)
    if not isinstance(prods, dict):
        return
    links_resp = fetch_json(
        "https://api.stripe.com/v1/payment_links?active=true&limit=100&expand[]=data.line_items",
        headers,
    )
    payment_url_by_price: dict[str, str] = {}
    if isinstance(links_resp, dict):
        for pl in links_resp.get("data") or []:
            pl_url = pl.get("url")
            if not pl_url:
                continue
            for li in (pl.get("line_items") or {}).get("data") or []:
                price_id = (li.get("price") or {}).get("id")
                if price_id:
                    payment_url_by_price[price_id] = pl_url

    software = catalog.setdefault("software", [])
    books = catalog.setdefault("books", [])
    prints = catalog.setdefault("prints", [])
    existing_by_stripe_id: dict[str, dict] = {}
    for lst in (software, books, prints):
        for item in lst:
            if item.get("stripeProductId"):
                existing_by_stripe_id[item["stripeProductId"]] = item

    for p in prods.get("data") or []:
        sid = p.get("id")
        if not sid:
            continue
        dp = p.get("default_price") if isinstance(p.get("default_price"), dict) else {}
        unit_amount = dp.get("unit_amount")
        price_usd = round(float(unit_amount) / 100.0, 2) if isinstance(unit_amount, (int, float)) else 0.0
        buy_url = payment_url_by_price.get(dp.get("id", "")) or p.get("url") or "https://manoftechllc.com/support/"
        meta = p.get("metadata") or {}
        division = meta.get("division") if meta.get("division") in ("software", "books", "prints") else "software"

        if sid in existing_by_stripe_id:
            target = existing_by_stripe_id[sid]
            target["title"] = p.get("name") or target["title"]
            if p.get("description"):
                target["description"] = p["description"]
            target["priceUsd"] = price_usd
            if buy_url.startswith("https://buy.stripe.com/"):
                target["url"] = buy_url
                target["links"] = [{"label": "Checkout with Stripe", "url": buy_url, "type": "stripe"}]
            continue

        entry = {
            "id": f"stripe-{sid.lower()}",
            "stripeProductId": sid,
            "division": division,
            "category": meta.get("category") or "Direct Storefront Products",
            "title": p.get("name") or "Man Of Tech LLC Product",
            "subtitle": meta.get("subtitle") or "Direct Stripe Catalog Product",
            "description": p.get("description") or "Official Man Of Tech LLC product.",
            "priceUsd": price_usd,
            "language": meta.get("language") or "multi",
            "status": "live",
            "url": buy_url,
            "links": [{"label": "Buy via Stripe" if "buy.stripe.com" in buy_url else "Request / Order", "url": buy_url, "type": "stripe"}],
        }
        catalog[division].append(entry)


def main() -> int:
    if not CATALOG_PATH.exists():
        raise SystemExit(f"Missing catalog JSON at {CATALOG_PATH}")

    raw_text = CATALOG_PATH.read_text(encoding="utf-8")
    catalog = json.loads(raw_text)
    before = copy.deepcopy({
        "software": catalog.get("software", []),
        "books": catalog.get("books", []),
        "prints": catalog.get("prints", []),
    })

    sync_localkeep_live(catalog["software"])
    sync_pending_play_apps(catalog["software"])
    sync_npm_packages(catalog["software"])
    sync_github_repos(catalog["software"])
    sync_stripe_products(catalog)

    # Guarantee every product has its own unique bespoke multi-image gallery (ZERO shared fallbacks)
    try:
        import sys as _sys  # noqa: PLC0415
        _sys.path.insert(0, str(Path(__file__).resolve().parent))
        import media_builder  # noqa: PLC0415
    except Exception:
        media_builder = None

    for div in ("software", "books", "prints"):
        for item in catalog.get(div) or []:
            gal = [x for x in (item.get("gallery") or ([item["image"]] if item.get("image") else [])) if x]
            if media_builder is not None and len(gal) < 5:
                cmd = f"npm install {item['title']}" if item["id"].startswith("npm-") else item.get("url", "")
                pkg_gal = media_builder.build_package_gallery(
                    item["id"],
                    item.get("title", "Man Of Tech Tool"),
                    _trim_words(item.get("subtitle", "Official Man Of Tech LLC Software"), 100),
                    item.get("url", "https://manoftechllc.com"),
                    cmd,
                    [
                        _trim_words(item.get("description", "Maintained by Man Of Tech LLC"), 115),
                        f"Category: {item.get('category', 'Software')}",
                        f"Platform: {', '.join(item.get('platforms', ['Cross-Platform']))}",
                    ],
                )
                gal = list(dict.fromkeys([*gal, *pkg_gal]))
            item["gallery"] = gal
            if gal:
                item["image"] = gal[0]
            item["detailPath"] = f"p/{item['id']}/"
            item["redirectPath"] = f"go/{item['id']}/"
            if item.get("sku"):
                item["skuRedirectPath"] = f"go/{item['sku'].lower()}/"

    # Enforce strict zero-shared-image invariant across all divisions
    owners: dict[str, list[str]] = {}
    under_five: list[tuple[str, int]] = []
    for div in ("software", "books", "prints"):
        for item in catalog.get(div) or []:
            gal = [x for x in (item.get("gallery") or []) if x]
            if len(gal) < 5:
                under_five.append((item["id"], len(gal)))
            for im in gal:
                owners.setdefault(im, []).append(item["id"])
    shared = {k: v for k, v in owners.items() if len(v) > 1}
    if shared:
        raise RuntimeError(f"Shared image detected after live sync ({len(shared)}): {list(shared.items())[:5]}")
    if under_five:
        raise RuntimeError(f"Items with < 5 images after live sync ({len(under_five)}): {under_five[:5]}")

    stripe_count = sum(1 for div in ("software", "books", "prints") for x in catalog.get(div) or [] if x.get("stripeUrl"))
    bundle_count = sum(1 for div in ("software", "books", "prints") for x in catalog.get(div) or [] if x.get("isBundle"))
    catalog["fallbackGalleries"] = {"software": [], "books": [], "prints": []}
    catalog["counts"] = {
        "software": len(catalog["software"]),
        "books": len(catalog["books"]),
        "prints": len(catalog["prints"]),
        "stripe": stripe_count,
        "bundles": bundle_count,
        "total": len(catalog["software"]) + len(catalog["books"]) + len(catalog["prints"]),
    }

    after = {
        "software": catalog["software"],
        "books": catalog["books"],
        "prints": catalog["prints"],
    }

    if after == before:
        print("Live sync complete: no catalog changes.")
        return 0

    catalog["updatedAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    CATALOG_PATH.write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Live sync updated catalog: {catalog['counts']} at {catalog['updatedAt']}")

    import sys  # noqa: PLC0415
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_pages  # noqa: PLC0415
    build_pages.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
