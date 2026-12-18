#!/usr/bin/env python3
"""Generate all static HTML, SEO, and GitHub Pages routing files for manoftechllc.com."""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "catalog.json"
DOMAIN = "https://manoftechllc.com"
ASSET_VERSION = "20261211b"
GA_MEASUREMENT_ID = "G-W7C7J6R4MB"

DEFAULT_OG_IMAGE = f"{DOMAIN}/assets/studio/social_promo_card.jpg"
DEFAULT_OG_ALT = "Man Of Tech LLC showcase featuring ForgeLayer Studio architectural 3D prints, Local Keep AI tools, and Christian libraries"
DEFAULT_KEYWORDS = (
    "Man Of Tech LLC, Layne Faler, Local Keep AI, ForgeLayer Studio, A Follower of Christ, "
    "3D printed hardware, Gridfinity, IKEA Skadis, Christian books, Bibles, Chrome extensions, developer tools"
)
ORG_SAME_AS = [
    "https://localkeep.ai",
    "https://www.bibletrumper.net/",
    "https://github.com/laynef/manoftechllc",
    "https://apps.apple.com/us/app/local-keep-ai/id6766969757?uo=4",
    "https://play.google.com/store/apps/details?id=org.fireinvestments.prod",
]
OG_ALTERNATE_LOCALES = (
    "es_ES",
    "fr_FR",
    "de_DE",
    "pt_BR",
    "it_IT",
    "ja_JP",
    "ko_KR",
    "zh_CN",
    "ar_AR",
    "hi_IN",
)


def atomic_write_text(target: Path, content: str, *, encoding: str = "utf-8") -> None:
    """Write text into a PID-scoped temp file in target.parent and swap atomically only when changed."""
    if target.exists():
        try:
            if target.read_text(encoding=encoding) == content:
                return
        except OSError:
            pass
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(content, encoding=encoding)
        os.replace(tmp, target)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def _compute_frontend_asset_version() -> str:
    """Compute a deterministic cache-busting digest from css/ and js/ contents."""
    h = hashlib.sha256()
    for p in sorted([ROOT / "css" / "styles.css", *(ROOT / "js").glob("*.js")]):
        if p.is_file():
            h.update(p.name.encode("utf-8"))
            h.update(p.read_bytes())
    return h.hexdigest()[:10]


def json_ld_script(payload: dict) -> str:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/ld+json">{raw}</script>'


def _clean_text(val: str) -> str:
    return " ".join(html.unescape(str(val or "")).split())


def _breadcrumb_node(items: list[tuple[str, str]]) -> dict:
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": idx,
                "name": name,
                "item": url if url.startswith("http") else f"{DOMAIN}{url}",
            }
            for idx, (name, url) in enumerate(items, start=1)
        ],
    }


def _organization_node() -> dict:
    return {
        "@type": "Organization",
        "@id": f"{DOMAIN}/#organization",
        "name": "Man Of Tech LLC",
        "alternateName": ["Local Keep AI", "ForgeLayer Studio", "A Follower of Christ"],
        "url": f"{DOMAIN}/",
        "logo": {
            "@type": "ImageObject",
            "url": f"{DOMAIN}/assets/brand/icon-512.png",
            "width": 512,
            "height": 512,
        },
        "image": DEFAULT_OG_IMAGE,
        "founder": {"@type": "Person", "name": "Layne Faler"},
        "email": "laynefaler@gmail.com",
        "telephone": "+1-669-649-8725",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": "611 N Occidental Boulevard, Apt 9",
            "addressLocality": "Los Angeles",
            "addressRegion": "CA",
            "postalCode": "90026",
            "addressCountry": "US",
        },
        "contactPoint": [
            {
                "@type": "ContactPoint",
                "contactType": "customer support",
                "email": "laynefaler@gmail.com",
                "telephone": "+1-669-649-8725",
                "availableLanguage": ["English"],
            }
        ],
        "sameAs": ORG_SAME_AS,
    }


def _image_mime(url: str) -> str:
    low = url.lower().split("?")[0]
    if low.endswith(".png"):
        return "image/png"
    if low.endswith((".jpg", ".jpeg")):
        return "image/jpeg"
    if low.endswith(".svg"):
        return "image/svg+xml"
    return "image/webp"


def page_shell(
    *,
    title: str,
    description: str,
    canonical: str,
    active_nav: str,
    prefix: str,
    body_html: str,
    script_entry: str,
    extra_head: str = "",
    og_type: str = "website",
    og_image: str = DEFAULT_OG_IMAGE,
    og_image_alt: str = DEFAULT_OG_ALT,
    og_image_width: int = 1200,
    og_image_height: int = 630,
    robots: str = "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1",
    keywords: str = DEFAULT_KEYWORDS,
    json_ld: dict | None = None,
    include_hreflang: bool = True,
) -> str:
    def nav_attr(key: str) -> str:
        return ' aria-current="page"' if active_nav == key else ""

    v = ASSET_VERSION
    versioned_script = re.sub(r"\.js(['\"])", rf".js?v={v}\1", script_entry)

    clean_title = _clean_text(title)
    clean_desc = _clean_text(description)
    clean_keywords = _clean_text(keywords)
    clean_alt = _clean_text(og_image_alt) or clean_title

    title_text = html.escape(clean_title, quote=False)
    attr_title = html.escape(clean_title, quote=True)
    attr_desc = html.escape(clean_desc, quote=True)
    attr_keywords = html.escape(clean_keywords, quote=True)
    attr_robots = html.escape(robots, quote=True)
    canon_url = canonical if canonical.startswith("http") else f"{DOMAIN}{canonical}"
    attr_canon = html.escape(canon_url, quote=True)
    og_img_abs = og_image if og_image.startswith("http") else f"{DOMAIN}/{og_image.lstrip('/')}"
    attr_og_img = html.escape(og_img_abs, quote=True)
    attr_og_alt = html.escape(clean_alt, quote=True)
    og_mime = _image_mime(og_img_abs)
    schema_tag = f"\n  {json_ld_script(json_ld)}" if json_ld else ""
    discovery_links = (
        f'<link rel="canonical" href="{attr_canon}">\n'
        f'  <link rel="alternate" hreflang="x-default" href="{attr_canon}">\n'
        f'  <link rel="alternate" hreflang="en" href="{attr_canon}">\n  '
        if include_hreflang
        else ""
    )
    alt_locale_meta = (
        "\n  ".join(
            f'<meta property="og:locale:alternate" content="{loc}">' for loc in OG_ALTERNATE_LOCALES
        )
        + "\n  "
        if include_hreflang
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta http-equiv="Cache-Control" content="no-cache, must-revalidate">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta name="theme-color" content="#1d4ed8">
  <meta name="color-scheme" content="light">
  <meta name="format-detection" content="telephone=no">
  <title>{title_text}</title>
  <meta name="description" content="{attr_desc}">
  <meta name="keywords" content="{attr_keywords}">
  <meta name="author" content="Layne Faler, Man Of Tech LLC">
  <meta name="publisher" content="Man Of Tech LLC">
  <meta name="robots" content="{attr_robots}">
  <meta name="googlebot" content="{attr_robots}">
  <meta name="application-name" content="Man Of Tech LLC">
  <meta name="apple-mobile-web-app-title" content="Man Of Tech">
  {discovery_links}<link rel="icon" type="image/svg+xml" href="{prefix}assets/brand/logo.svg">
  <link rel="icon" type="image/png" sizes="192x192" href="{prefix}assets/brand/icon-192.png">
  <link rel="apple-touch-icon" sizes="180x180" href="{prefix}assets/brand/apple-touch-icon.png">
  <link rel="manifest" href="{prefix}site.webmanifest">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' 'unsafe-inline' https://www.googletagmanager.com https://unpkg.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; connect-src 'self' https://www.google-analytics.com https://analytics.google.com https://region1.google-analytics.com https://www.googletagmanager.com https://raw.githubusercontent.com https://api.github.com https://pypi.org https://itunes.apple.com https://registry.npmjs.org; object-src 'none'; base-uri 'self'; form-action 'self' https://buy.stripe.com https://checkout.stripe.com https://payhip.com; upgrade-insecure-requests">
  <link rel="preconnect" href="https://buy.stripe.com" crossorigin>
  <link rel="dns-prefetch" href="https://www.googletagmanager.com">
  <meta property="og:locale" content="en_US">
  {alt_locale_meta}<meta property="og:type" content="{html.escape(og_type, quote=True)}">
  <meta property="og:site_name" content="Man Of Tech LLC">
  <meta property="og:title" content="{attr_title}">
  <meta property="og:description" content="{attr_desc}">
  <meta property="og:url" content="{attr_canon}">
  <meta property="og:image" content="{attr_og_img}">
  <meta property="og:image:secure_url" content="{attr_og_img}">
  <meta property="og:image:type" content="{og_mime}">
  <meta property="og:image:width" content="{int(og_image_width)}">
  <meta property="og:image:height" content="{int(og_image_height)}">
  <meta property="og:image:alt" content="{attr_og_alt}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:domain" content="manoftechllc.com">
  <meta name="twitter:url" content="{attr_canon}">
  <meta name="twitter:title" content="{attr_title}">
  <meta name="twitter:description" content="{attr_desc}">
  <meta name="twitter:image" content="{attr_og_img}">
  <meta name="twitter:image:alt" content="{attr_og_alt}">
  {extra_head}{schema_tag}
  <script async src="https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', '{GA_MEASUREMENT_ID}');
  </script>
  <link rel="stylesheet" href="{prefix}css/styles.css?v={v}">
</head>
<body>
  <a href="#main-content" class="skip-link visually-hidden">Skip to main content</a>

  <header class="site-header">
    <div class="wrap header-inner">
      <a class="brand" href="{prefix}index.html">
        <img src="{prefix}assets/brand/logo.svg" alt="" width="32" height="32">
        <span data-i18n="brand">Man Of Tech LLC</span>
      </a>

      <nav class="site-nav" aria-label="Primary">
        <button
          class="menu-button"
          type="button"
          popovertarget="site-menu"
          popovertargetaction="toggle"
          aria-controls="site-menu"
        >
          <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M4 7h16M4 12h16M4 17h16"/>
          </svg>
          <span>Menu</span>
        </button>

        <ul id="site-menu" class="site-menu" popover="auto">
          <li><a href="{prefix}index.html#catalog" data-nav-division="all"{nav_attr("home")} data-i18n="navProducts">Products</a></li>
          <li><a href="{prefix}index.html#software" data-nav-division="software" data-i18n="navSoftware">Software &amp; AI</a></li>
          <li><a href="{prefix}index.html#books" data-nav-division="books" data-i18n="navBooks">Books</a></li>
          <li><a href="{prefix}index.html#prints" data-nav-division="prints" data-i18n="navPrints">3D Prints</a></li>
          <li><a href="{prefix}support/"{nav_attr("support")} data-i18n="navSupport">Support</a></li>
          <li><a href="{prefix}privacy/"{nav_attr("privacy")} data-i18n="navPrivacy">Privacy</a></li>
          <li><a href="{prefix}terms/"{nav_attr("terms")} data-i18n="navTerms">Terms</a></li>
          <li><a href="{prefix}refunds/"{nav_attr("refunds")} data-i18n="navRefunds">Refunds</a></li>
        </ul>
      </nav>
    </div>
  </header>
  <script>
    (function(){{var h=document.querySelector(".site-header"),i=h&&h.querySelector(".header-inner"),m=document.getElementById("site-menu");if(!h||!i||!m)return;h.classList.add("is-wide");m.removeAttribute("popover");if(i.scrollWidth>i.clientWidth){{h.classList.remove("is-wide");m.setAttribute("popover","auto");}}}})();
  </script>

  <section class="locale-bar" aria-label="Region and language preferences">
    <div class="wrap locale-inner">
      <div class="locale-status">
        <span id="locale-status-text">Your default region &amp; language: United States (USD) · English</span>
      </div>
      <div class="locale-controls">
        <div class="locale-field">
          <label for="country-select" data-i18n="countryLabel">Country</label>
          <select id="country-select" autocomplete="country"><option value="US" selected>United States (US)</option></select>
        </div>
        <div class="locale-field">
          <label for="language-select" data-i18n="languageLabel">Language</label>
          <select id="language-select"><option value="en" selected>English</option></select>
        </div>
      </div>
    </div>
  </section>

  {body_html}

  <footer class="site-footer">
    <div class="wrap">
      <div class="footer-grid">
        <div>
          <h3>Man Of Tech LLC</h3>
          <p class="card-desc">Legal Business Representative: Layne Faler<br>DBA / Statement Descriptor: <code>MAN OF TECH LLC</code></p>
          <p class="card-meta" style="margin-block-start: 0.65rem;">
            611 N Occidental Boulevard, Apt 9<br>
            Los Angeles, CA 90026, United States<br>
            <a href="tel:+16696498725">+1 (669) 649-8725</a> · <a href="mailto:laynefaler@gmail.com">laynefaler@gmail.com</a>
          </p>
        </div>
        <div>
          <h3>Product Divisions</h3>
          <ul>
            <li><a href="{prefix}index.html#software">Software, AI &amp; IDE Plugins</a></li>
            <li><a href="{prefix}index.html#books">Books, Bibles &amp; Digital Libraries</a></li>
            <li><a href="{prefix}index.html#prints">ForgeLayer Studio 3D Prints</a></li>
            <li><a href="{prefix}markets/">All Product URLs &amp; Redirects Directory</a></li>
            <li><a href="https://localkeep.ai" target="_blank" rel="noopener noreferrer">Local Keep AI Platform</a></li>
          </ul>
        </div>
        <div>
          <h3>Customer Care &amp; Legal</h3>
          <ul>
            <li><a href="{prefix}support/">Customer Support</a></li>
            <li><a href="{prefix}privacy/">Privacy Policy</a></li>
            <li><a href="{prefix}terms/">Terms of Service</a></li>
            <li><a href="{prefix}refunds/">Refund, Cancellation &amp; Shipping Policy</a></li>
          </ul>
        </div>
      </div>
      <div class="footer-bottom">
        <span>&copy; 2026 Man Of Tech LLC (Layne Faler). All rights reserved.</span>
        <span>Hosted free forever on static GitHub Pages CDN · Supports 44 UI languages &amp; 249 countries/territories.</span>
      </div>
    </div>
  </footer>

  <script type="module">
    {versioned_script}
  </script>
</body>
</html>
"""


def build_home(catalog: dict) -> str:
    counts = catalog["counts"]
    body = f"""
  <main id="main-content" class="wrap" tabindex="-1">
    <section class="hero" aria-labelledby="hero-title">
      <div class="hero-copy">
        <span class="eyebrow" data-i18n="eyebrow">Official Catalog · Free Worldwide Access</span>
        <h1 id="hero-title" data-i18n="heroTitle">Software, AI Tools, Books &amp; Architectural 3D Prints</h1>
        <p data-i18n="heroBody">Every product from Man Of Tech LLC in one permanent, non-Google, free-hosted storefront—localized for your language and country by default.</p>
        <div class="hero-actions">
          <a class="btn btn-primary" href="#catalog" data-i18n="ctaBrowse">Browse All Products</a>
          <a class="btn btn-secondary" href="markets/">All Market URLs &amp; Redirects</a>
          <a class="btn btn-secondary" href="support/" data-i18n="ctaSupport">Customer Support</a>
          <button type="button" class="btn btn-secondary" id="open-cart-btn">
            <span data-i18n="viewCart">3D Print Order Cart</span> (<span id="cart-count">0</span>)
          </button>
        </div>
      </div>
      <div class="hero-media">
        <img
          src="assets/studio/shop_hero_banner.webp"
          alt="Man Of Tech LLC showcase featuring Local Keep AI digital ecosystem and ForgeLayer Studio matte black architectural 3D printed hardware"
          width="1280"
          height="714"
          fetchpriority="high"
        >
      </div>
    </section>

    <section class="stat-row" aria-label="Catalog highlights">
      <div class="stat-card">
        <strong id="stat-software">{counts['software']}</strong>
        <span data-i18n="statSoftware">Software, Apps &amp; Plugins</span>
      </div>
      <div class="stat-card">
        <strong id="stat-books">{counts['books']}</strong>
        <span data-i18n="statBooks">Live Digital Books &amp; Bundles</span>
      </div>
      <div class="stat-card">
        <strong id="stat-prints">{counts['prints']}</strong>
        <span data-i18n="statPrints">Original 3D Printed SKUs</span>
      </div>
      <div class="stat-card">
        <strong>44 / 249</strong>
        <span data-i18n="statGlobal">Languages &amp; Countries Supported</span>
      </div>
    </section>

    <section class="holiday-bar" id="seasonal-holiday-bar" aria-label="Seasonal Promotion">
      <div>
        <strong id="seasonal-bar-title">Christmas 2026 Sale · Use Code <code>XMAS20</code> for 20% OFF + Free US Shipping</strong>
        <p id="seasonal-bar-copy">Order physical 3D-printed gifts &amp; Holiday Bundles by Dec 17 with Free Standard US Shipping or optional $9.95 Priority Christmas Rush (Apple Pay, Klarna, Afterpay, Affirm, Cash App &amp; Cards), or download STL Packs, Books &amp; AI tools 24/7 right through Christmas Day. Year-round 15% off with <code>SAVE15</code> or <code>NEWYEAR15</code>.</p>
      </div>
      <div class="holiday-actions">
        <button type="button" class="btn btn-primary" id="copy-xmas-code-btn" data-promo="XMAS20">Copy Code: XMAS20 (20% Off)</button>
        <button type="button" class="btn btn-secondary" data-jump-gift="bundle">Shop Gift Bundles</button>
        <button type="button" class="btn btn-secondary" data-jump-gift="stripe-instant">1-Click Checkout</button>
        <a class="btn btn-secondary" href="https://buy.stripe.com/4gM5kC9yx4RB6U60Ho9k41y" target="_blank" rel="noopener noreferrer">2-3 Day Rush ($9.95)</a>
      </div>
    </section>

    <section id="catalog" aria-labelledby="catalog-heading">
      <h2 id="catalog-heading">All Man Of Tech LLC Products</h2>

      <div class="tabs-wrap">
        <div class="tablist" role="tablist" aria-label="Product divisions">
          <button type="button" role="tab" id="tab-all" data-division="all" aria-selected="true" tabindex="0" data-i18n="tabAll">All Products</button>
          <button type="button" role="tab" id="tab-software" data-division="software" aria-selected="false" tabindex="-1" data-i18n="tabSoftware">Software, AI &amp; Plugins</button>
          <button type="button" role="tab" id="tab-books" data-division="books" aria-selected="false" tabindex="-1" data-i18n="tabBooks">Books &amp; Bibles</button>
          <button type="button" role="tab" id="tab-prints" data-division="prints" aria-selected="false" tabindex="-1" data-i18n="tabPrints">3D Printed Hardware</button>
        </div>
      </div>

      <div id="gift-filter-bar" class="gift-chips" role="group" aria-label="Holiday gift collections">
        <button type="button" class="gift-chip" data-gift="all" aria-pressed="true">All Items</button>
        <button type="button" class="gift-chip" data-gift="bundle" aria-pressed="false">Gift Bundles (<span id="bundle-chip-count">{counts.get('bundles', 63)}</span> Sets · Up to 28% Off)</button>
        <button type="button" class="gift-chip" data-gift="stripe-instant" aria-pressed="false">1-Click Stripe Checkout (<span id="stripe-chip-count">{counts.get('stripe', 1092)}</span> Links)</button>
        <button type="button" class="gift-chip" data-gift="under-20" aria-pressed="false">Under $20 Stocking Stuffers</button>
        <button type="button" class="gift-chip" data-gift="holiday-gift" aria-pressed="false">Christmas &amp; Gift Picks</button>
        <button type="button" class="gift-chip" data-gift="instant-digital" aria-pressed="false">Instant Digital Delivery</button>
      </div>

      <div id="material-filter-bar" class="mat-chips" role="group" aria-label="3D Print Material and Color Options">
        <span class="card-markets-label">3D Print Finish:</span>
        <button type="button" class="mat-chip" data-material="all" aria-pressed="true">All 3 Finishes (White PLA First)</button>
        <button type="button" class="mat-chip" data-material="white_pla" aria-pressed="false"><span class="swatch-dot swatch-white_pla" aria-hidden="true"></span>White PLA (Loaded Now)</button>
        <button type="button" class="mat-chip" data-material="black_pla" aria-pressed="false"><span class="swatch-dot swatch-black_pla" aria-hidden="true"></span>Black PLA</button>
        <button type="button" class="mat-chip" data-material="pa612_cf" aria-pressed="false"><span class="swatch-dot swatch-pa612_cf" aria-hidden="true"></span>Black PA 612 CF</button>
      </div>

      <search>
        <div class="filter-bar">
          <label class="visually-hidden" for="catalog-search">Search catalog</label>
          <input id="catalog-search" type="search" data-i18n-placeholder="searchPlaceholder" placeholder="Search products, languages, SKUs, or platforms...">

          <label class="visually-hidden" for="category-filter">Filter by category</label>
          <select id="category-filter"><option value="">All categories</option></select>

          <label class="visually-hidden" for="product-language-filter">Filter by product language</label>
          <select id="product-language-filter"><option value="">All product languages</option></select>

          <label class="toggle-pill" for="prioritize-locale">
            <input id="prioritize-locale" type="checkbox" checked>
            <span data-i18n="priorityToggle">Prioritize my language &amp; country first</span>
          </label>
        </div>
      </search>

      <div class="result-summary">
        <span id="result-count" role="status" aria-live="polite">Loading catalog...</span>
        <span id="live-sync-status">Live catalog · Localized currency estimates active</span>
      </div>

      <div id="catalog-grid" class="catalog-grid"></div>

      <div class="load-more-wrap">
        <button type="button" id="load-more-btn" class="btn btn-secondary" hidden>Show more products</button>
      </div>
    </section>
  </main>

  <dialog id="detail-dialog" aria-labelledby="detail-title" closedby="any">
    <div class="dialog-head">
      <h2 id="detail-title">Product Details</h2>
      <button type="button" class="btn btn-secondary" data-close-dialog aria-label="Close product details">Close</button>
    </div>
    <div id="detail-body"></div>
    <div id="detail-actions" class="hero-actions" style="margin-block-start: 1.25rem;"></div>
  </dialog>

  <dialog id="cart-dialog" aria-labelledby="cart-title" closedby="any">
    <div class="dialog-head">
      <h2 id="cart-title">ForgeLayer Studio 3D Print Order &amp; Quote</h2>
      <button type="button" class="btn btn-secondary" data-close-dialog aria-label="Close order cart">Close</button>
    </div>
    <div id="cart-summary"></div>
    <form id="order-inquiry-form" class="form-grid" style="margin-block-start: 1rem;">
      <div class="field">
        <label for="order-name">Full name</label>
        <input id="order-name" name="name" type="text" autocomplete="name" required>
      </div>
      <div class="field">
        <label for="order-email">Email address</label>
        <input id="order-email" name="email" type="email" autocomplete="email" required>
      </div>
      <div class="field">
        <label for="order-country">Shipping country</label>
        <input id="order-country" name="country" type="text" autocomplete="country-name" required>
      </div>
      <div class="field">
        <label for="order-address">Shipping address (Street, City, State/Region, Postal Code)</label>
        <input id="order-address" name="address" type="text" autocomplete="street-address" required>
      </div>
      <div class="field">
        <label for="order-notes">Custom requests or bundle notes (optional)</label>
        <textarea id="order-notes" name="notes"></textarea>
      </div>
      <div class="hero-actions">
        <button type="submit" class="btn btn-primary">Send Order Request via Email</button>
        <button type="button" class="btn btn-secondary" data-close-dialog>Cancel</button>
      </div>
    </form>
  </dialog>
"""
    title = "Man Of Tech LLC | Software, AI Tools, Books & Architectural 3D Prints"
    desc = (
        f"Official global product storefront for Man Of Tech LLC (Layne Faler): "
        f"{counts['software']} software & AI tools, {counts['books']} live digital books, albums & graphic Bible vaults, "
        f"and {counts['prints']} architectural 3D printed hardware products & kits."
    )
    featured_items = (
        list(catalog.get("software") or [])[:3]
        + list(catalog.get("books") or [])[:3]
        + [p for p in (catalog.get("prints") or []) if not p.get("isBundle")][:6]
    )
    home_ld = {
        "@context": "https://schema.org",
        "@graph": [
            _organization_node(),
            {
                "@type": "WebSite",
                "@id": f"{DOMAIN}/#website",
                "url": f"{DOMAIN}/",
                "name": "Man Of Tech LLC",
                "description": desc,
                "inLanguage": "en",
                "publisher": {"@id": f"{DOMAIN}/#organization"},
                "potentialAction": {
                    "@type": "SearchAction",
                    "target": {
                        "@type": "EntryPoint",
                        "urlTemplate": f"{DOMAIN}/?q={{search_term_string}}#catalog",
                    },
                    "query-input": "required name=search_term_string",
                },
            },
            {
                "@type": "CollectionPage",
                "@id": f"{DOMAIN}/#webpage",
                "url": f"{DOMAIN}/",
                "name": title,
                "description": desc,
                "inLanguage": "en",
                "isPartOf": {"@id": f"{DOMAIN}/#website"},
                "about": {"@id": f"{DOMAIN}/#organization"},
                "primaryImageOfPage": {"@type": "ImageObject", "url": DEFAULT_OG_IMAGE, "width": 1200, "height": 630},
                "mainEntity": {
                    "@type": "ItemList",
                    "name": "Man Of Tech LLC Complete Storefront Catalog",
                    "itemListOrder": "https://schema.org/ItemListOrderAscending",
                    "numberOfItems": counts.get("total", counts["software"] + counts["books"] + counts["prints"]),
                    "itemListElement": [
                        {
                            "@type": "ListItem",
                            "position": idx,
                            "name": _clean_text(it.get("title", "")),
                            "url": f"{DOMAIN}/{it['detailPath']}",
                        }
                        for idx, it in enumerate(featured_items, start=1)
                        if it.get("detailPath")
                    ],
                },
            },
        ],
    }
    return page_shell(
        title=title,
        description=desc,
        canonical="/",
        active_nav="home",
        prefix="",
        body_html=body,
        script_entry="import { initStorefront } from './js/storefront.js'; initStorefront('');",
        extra_head=(
            '<link rel="preload" as="image" href="assets/studio/shop_hero_banner.webp" fetchpriority="high">\n'
            '  <link rel="alternate" type="application/rss+xml" title="Man Of Tech LLC Google Shopping Product Feed" href="merchant-feed.xml">'
        ),
        json_ld=home_ld,
    )


def build_support(prefix: str) -> str:
    body = f"""
  <main id="main-content" class="wrap" tabindex="-1">
    <article class="legal-doc">
      <span class="eyebrow">Customer Support</span>
      <h1 data-i18n="supportTitle">Customer Support</h1>
      <p class="card-desc" style="margin-block: 0.75rem 1.25rem;">
        Direct customer care for all software, AI subscriptions, mobile apps, browser extensions, digital book downloads, and 3D printed products sold by <strong>Man Of Tech LLC</strong> (statement descriptor: <code>MAN OF TECH LLC</code>).
      </p>

      <div class="info-grid">
        <section class="card">
          <h2>Direct Contact Details</h2>
          <dl class="contact-list">
            <dt>Legal Business Name &amp; Representative</dt>
            <dd>Layne Faler (DBA Man Of Tech LLC)</dd>
            <dt>Customer Support Email</dt>
            <dd><a href="mailto:laynefaler@gmail.com">laynefaler@gmail.com</a> (General, Billing, Orders, Refunds)</dd>
            <dt>Local Keep AI Product Desk</dt>
            <dd><a href="mailto:info@localkeep.ai">info@localkeep.ai</a></dd>
            <dt>Customer Support Phone</dt>
            <dd><a href="tel:+16696498725">+1 (669) 649-8725</a></dd>
            <dt>Mailing &amp; Business Address</dt>
            <dd>611 N Occidental Boulevard, Apt 9, Los Angeles, CA 90026, United States</dd>
            <dt>Typical Response Time</dt>
            <dd>1–2 business days (Monday–Friday, Pacific Time)</dd>
          </dl>
        </section>

        <section class="card">
          <h2>Self-Service Help &amp; Policies</h2>
          <ul>
            <li><strong>Software &amp; Subscription Billing:</strong> Manage or cancel anytime from your account billing screen, or email <a href="mailto:laynefaler@gmail.com">laynefaler@gmail.com</a> with your receipt email. See our <a href="{prefix}refunds/">Refund &amp; Cancellation Policy</a>.</li>
            <li><strong>Digital Books &amp; Downloads:</strong> Need a fresh download link or missing EPUB/PDF file? Send your Payhip/Amazon/Books2Read order confirmation email.</li>
            <li><strong>Physical 3D Printed Hardware:</strong> Report damaged shipments or request custom quotes within 30 days of delivery.</li>
            <li><strong>Privacy &amp; Data Requests:</strong> Review our <a href="{prefix}privacy/">Privacy Policy</a> and <a href="{prefix}terms/">Terms of Service</a>.</li>
          </ul>
        </section>
      </div>

      <section aria-labelledby="support-form-heading">
        <h2 id="support-form-heading">Submit a Support Request</h2>
        <p>Fill out the form below to open a pre-formatted message directly to our support team in your email client, pre-tagged with your language and country.</p>
        <form id="support-form" class="form-grid" style="margin-block-start: 1rem;">
          <input type="hidden" id="support-lang" name="language" value="en">
          <input type="hidden" id="support-country" name="country" value="United States">
          <div class="field">
            <label for="sup-name">Your full name</label>
            <input id="sup-name" name="name" type="text" autocomplete="name" required>
          </div>
          <div class="field">
            <label for="sup-email">Your email address</label>
            <input id="sup-email" name="email" type="email" autocomplete="email" required>
          </div>
          <div class="field">
            <label for="sup-product">Product or service</label>
            <select id="sup-product" name="product">
              <option value="Local Keep AI">Local Keep AI (Web / Desktop / CLI / Plugins)</option>
              <option value="F.I.R.E. Android App">F.I.R.E. Personal Finance App</option>
              <option value="AnswerMate Pro Extension">AnswerMate Pro Chrome Extension</option>
              <option value="Hired Always Extension">Hired Always Chrome Extension</option>
              <option value="BibleTrumper Sanctuary">BibleTrumper Sanctuary</option>
              <option value="Books & Digital Libraries (Payhip / Amazon / D2D)">Books, Bibles &amp; Digital Libraries</option>
              <option value="ForgeLayer Studio 3D Prints">ForgeLayer Studio 3D Printed Hardware</option>
              <option value="Other / General Billing">Other / General Billing Inquiry</option>
            </select>
          </div>
          <div class="field">
            <label for="sup-topic">Topic</label>
            <select id="sup-topic" name="topic">
              <option value="Billing, Charge or Refund">Billing, Charge or Refund</option>
              <option value="Order Delivery or Download Link">Order Delivery or Download Link</option>
              <option value="Product Question or Bug Report">Product Question or Bug Report</option>
              <option value="Privacy or Account Deletion Request">Privacy or Account Deletion Request</option>
              <option value="Custom Quote or Bulk License">Custom Quote or Bulk License</option>
            </select>
          </div>
          <div class="field">
            <label for="sup-order">Order ID, SKU, or transaction reference (optional)</label>
            <input id="sup-order" name="order_id" type="text">
          </div>
          <div class="field">
            <label for="sup-msg">How can we help?</label>
            <textarea id="sup-msg" name="message" required></textarea>
          </div>
          <div class="hero-actions">
            <button type="submit" class="btn btn-primary">Send Support Email</button>
          </div>
        </form>
      </section>
    </article>
  </main>
"""
    support_ld = {
        "@context": "https://schema.org",
        "@graph": [
            _organization_node(),
            {
                "@type": "ContactPage",
                "url": f"{DOMAIN}/support/",
                "name": "Customer Support | Man Of Tech LLC",
                "description": "Customer support contact details, billing assistance, order delivery help, and support request form for Man Of Tech LLC.",
                "inLanguage": "en",
                "mainEntity": {"@id": f"{DOMAIN}/#organization"},
            },
            {
                "@type": "FAQPage",
                "@id": f"{DOMAIN}/support/#faq",
                "url": f"{DOMAIN}/support/",
                "inLanguage": "en",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": "How quickly does Man Of Tech LLC Customer Support respond?",
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": "Typical response time is 1-2 business days (Monday-Friday, Pacific Time) via laynefaler@gmail.com or +1 (669) 649-8725.",
                        },
                    },
                    {
                        "@type": "Question",
                        "name": "How do I manage or cancel a Local Keep AI subscription?",
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": "Cancel anytime from your account billing screen or email laynefaler@gmail.com with your receipt email. First-time paid upgrades include a 14-day refund guarantee.",
                        },
                    },
                    {
                        "@type": "Question",
                        "name": "How can I get a fresh digital book or STL pack download link?",
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": "Email laynefaler@gmail.com with your Payhip, Amazon, or Books2Read order confirmation email for immediate replacement EPUB, PDF, or ZIP delivery.",
                        },
                    },
                    {
                        "@type": "Question",
                        "name": "What is the return and replacement policy for physical 3D-printed hardware?",
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": "Unused items may be returned within 30 days of delivery, and damaged or defective shipments qualify for a free replacement or full refund when reported within 30 days with photos and your order ID.",
                        },
                    },
                ],
            },
            _breadcrumb_node([("Home", "/"), ("Customer Support", "/support/")]),
        ],
    }
    return page_shell(
        title="Customer Support | Man Of Tech LLC",
        description="Customer support contact details, billing assistance, order delivery help, and support request form for Man Of Tech LLC.",
        canonical="/support/",
        active_nav="support",
        prefix=prefix,
        body_html=body,
        script_entry=f"import {{ initSecondaryPage }} from '{prefix}js/secondary.js'; initSecondaryPage();",
        keywords="Man Of Tech LLC support, Local Keep AI billing, ForgeLayer Studio customer care, order help, refunds",
        json_ld=support_ld,
    )


def build_privacy(prefix: str) -> str:
    body = f"""
  <main id="main-content" class="wrap" tabindex="-1">
    <article class="legal-doc">
      <span class="eyebrow">Legal · Last Updated December 10, 2026</span>
      <h1 data-i18n="privacyTitle">Privacy Policy</h1>
      <p>
        This Privacy Policy explains how <strong>Man Of Tech LLC</strong> (owned and operated by Layne Faler, doing business as <strong>Man Of Tech LLC</strong>, <strong>Local Keep AI</strong>, <strong>A Follower of Christ</strong>, and <strong>ForgeLayer Studio</strong>; website <a href="https://manoftechllc.com">https://manoftechllc.com</a>) collects, uses, discloses, and safeguards personal information across our websites, desktop/mobile apps, browser extensions, digital publications, and physical 3D-printed product orders.
      </p>

      <div class="notice">
        <strong>Summary:</strong> We collect only the information needed to fulfill orders, operate software features, understand aggregate site traffic, and answer support requests. We <strong>never sell personal data</strong>, never store raw payment card numbers on our servers, and never sell personal browsing profiles to third-party ad brokers.
      </div>

      <section>
        <h2>1. Information We Collect</h2>
        <h3>Information You Provide Directly</h3>
        <ul>
          <li><strong>Contact &amp; Account Information:</strong> Name, email address, phone number (if provided), and correspondence when you contact support, create an account on affiliated web apps (such as <code>localkeep.ai</code>), or request a custom order.</li>
          <li><strong>Order &amp; Shipping Details:</strong> Billing/shipping address, recipient name, ordered product SKUs, and fulfillment instructions for physical 3D-printed items or commercial license quotes.</li>
          <li><strong>Payment Information:</strong> Purchases are processed by third-party payment processors (such as Stripe, PayPal, Payhip, Apple App Store, Google Play, Microsoft Store, and Amazon). We receive transaction confirmation metadata (last 4 digits, card brand, currency, tax/receipt ID, and billing country), while full payment card numbers and bank credentials are collected directly by those PCI-DSS compliant processors.</li>
          <li><strong>Support Submissions:</strong> Questions, screenshots, order numbers, or bug reports you choose to send to <a href="mailto:laynefaler@gmail.com">laynefaler@gmail.com</a> or <a href="mailto:info@localkeep.ai">info@localkeep.ai</a>.</li>
        </ul>
        <h3>Information Processed Locally or Automatically</h3>
        <ul>
          <li><strong>Browser &amp; Local Preferences:</strong> On <code>manoftechllc.com</code>, your selected language and country code are read from standard browser headers/settings (<code>navigator.languages</code>, timezone) and saved in browser <code>localStorage</code> solely to display your preferred region and currency estimate.</li>
          <li><strong>First-Party Site Analytics (Google Analytics 4):</strong> <code>manoftechllc.com</code> uses Google Analytics 4 (Measurement ID <code>{GA_MEASUREMENT_ID}</code>, property managed by Layne Faler / Man Of Tech LLC) with standard measurement cookies (<code>_ga</code>, <code>_ga_*</code>) to understand aggregate page views, catalog searches, and outbound store link engagement. We do not use this data for third-party ad-network data sales, and you can disable analytics cookies in your browser settings or via the <a href="https://tools.google.com/dlpage/gaoptout" target="_blank" rel="noopener noreferrer">Google Analytics Opt-out Browser Add-on</a>.</li>
          <li><strong>Local-First Software &amp; Extensions:</strong> <em>Local Keep AI</em> local/offline models, <em>Hired Always</em> job autofill data, and <em>AnswerMate Pro</em> local state operate primarily on your own device. When you explicitly invoke cloud inference or sync features inside an app, prompts and account tokens are sent only to the provider you selected.</li>
          <li><strong>Static Web Hosting Logs:</strong> GitHub Pages (our static CDN provider) processes standard HTTP request metadata (IP address, user agent, timestamp) transiently for security, DDoS protection, and delivery.</li>
        </ul>
      </section>

      <section>
        <h2>2. How We Use Information</h2>
        <p>We use collected information strictly for legitimate business operations, including to:</p>
        <ul>
          <li>Process payments, deliver digital books/software licenses, and ship physical 3D-printed products;</li>
          <li>Provide customer support, handle returns, replacements, refunds, and billing inquiries;</li>
          <li>Operate, authenticate, and maintain our software applications, APIs, and CLI sessions;</li>
          <li>Detect, investigate, and prevent fraud, unauthorized transactions, chargebacks, or abuse; and</li>
          <li>Satisfy applicable tax, accounting, sanctions, and statutory recordkeeping obligations.</li>
        </ul>
      </section>

      <section>
        <h2>3. Parties to Whom Information Is Disclosed</h2>
        <p>We do <strong>not</strong> sell or rent personal information to data brokers or advertisers. We disclose information only to the following categories of recipients as needed to deliver our products and comply with law:</p>
        <ul>
          <li><strong>Payment Processors &amp; Merchant Platforms:</strong> Stripe, PayPal, Payhip, Apple, Google, Microsoft, Amazon, and Draft2Digital/Books2Read to process transactions, prevent fraud, handle tax calculation, and resolve disputes.</li>
          <li><strong>Shipping &amp; Logistics Carriers:</strong> USPS, UPS, FedEx, DHL, or customs brokers solely to deliver physical 3D-printed orders to your requested shipping address.</li>
          <li><strong>Infrastructure &amp; Cloud Hosting Providers:</strong> Static web hosting (GitHub Pages) and, when using hosted AI/web app features on affiliated domains, authenticated cloud compute/database and upstream AI model inference providers chosen by your session.</li>
          <li><strong>Legal &amp; Regulatory Authorities:</strong> Competent courts, law enforcement, or tax agencies when required by valid subpoena, court order, or statutory mandate, or to protect legal rights and safety.</li>
        </ul>
      </section>

      <section>
        <h2>4. Method of Disclosure</h2>
        <p>
          All disclosures to third-party service providers occur electronically via encrypted transport protocols (HTTPS / TLS 1.2+ APIs and signed payment webhooks), tokenized checkout redirects (so raw card details bypass our servers entirely), or restricted-access fulfillment manifests containing only the specific fields (such as recipient name, shipping address, and item SKU) required for that provider to perform its contracted task.
        </p>
      </section>

      <section>
        <h2>5. Security Practices to Safeguard Information</h2>
        <ul>
          <li><strong>Encryption in Transit:</strong> All storefront pages, checkout redirects, and API communications require HTTPS/TLS encryption with strict transport security.</li>
          <li><strong>PCI-DSS Payment Isolation:</strong> Credit card, debit card, and digital wallet credentials are tokenized and processed exclusively by certified Level 1 PCI-DSS partners (including Stripe); Man Of Tech LLC never stores raw card numbers or CVV codes.</li>
          <li><strong>Minimal Data Architecture:</strong> <code>manoftechllc.com</code> is a static HTML/CSS/JS site with no server-side customer database, eliminating central database exposure for catalog browsing.</li>
          <li><strong>Access Controls &amp; Local-First Design:</strong> Administrative access to merchant dashboards, fulfillment logs, and email accounts uses multi-factor authentication and least-privilege controls, while desktop/extension tools store user preferences locally whenever possible.</li>
        </ul>
      </section>

      <section>
        <h2>6. Data Retention, International Rights &amp; Contact</h2>
        <p>
          We retain order and billing records only as long as necessary to provide support, honor warranties/refunds, and comply with tax and accounting laws (typically up to 7 years for financial records). Depending on your country or state (including the EEA, UK, Switzerland, Canada, Brazil, and California under CCPA/CPRA), you may request access, correction, portability, or deletion of personal data we hold.
        </p>
        <p>
          <strong>Privacy Contact:</strong> Layne Faler, Man Of Tech LLC · 611 N Occidental Boulevard, Apt 9, Los Angeles, CA 90026, United States · Email: <a href="mailto:laynefaler@gmail.com">laynefaler@gmail.com</a> · Phone: <a href="tel:+16696498725">+1 (669) 649-8725</a>.
        </p>
      </section>
    </article>
  </main>
"""
    return page_shell(
        title="Privacy Policy | Man Of Tech LLC",
        description="Privacy Policy for Man Of Tech LLC describing information collected, usage, third-party disclosures, method of disclosure, and security safeguards.",
        canonical="/privacy/",
        active_nav="privacy",
        prefix=prefix,
        body_html=body,
        script_entry=f"import {{ initSecondaryPage }} from '{prefix}js/secondary.js'; initSecondaryPage();",
        keywords="Man Of Tech LLC privacy policy, Local Keep AI data security, ForgeLayer Studio privacy",
        json_ld={
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "WebPage",
                    "url": f"{DOMAIN}/privacy/",
                    "name": "Privacy Policy | Man Of Tech LLC",
                    "inLanguage": "en",
                    "publisher": {"@id": f"{DOMAIN}/#organization"},
                },
                _breadcrumb_node([("Home", "/"), ("Privacy Policy", "/privacy/")]),
            ],
        },
    )


def build_terms(prefix: str) -> str:
    body = f"""
  <main id="main-content" class="wrap" tabindex="-1">
    <article class="legal-doc">
      <span class="eyebrow">Legal · Last Updated December 8, 2026</span>
      <h1 data-i18n="termsTitle">Terms of Service</h1>
      <p>
        These Terms of Service (&ldquo;Terms&rdquo;) govern your access to <a href="https://manoftechllc.com">https://manoftechllc.com</a> and all software applications, AI tools, browser extensions, digital publications, and physical 3D-printed hardware products offered by <strong>Man Of Tech LLC</strong> (operated by Layne Faler, doing business as <strong>Man Of Tech LLC</strong>, <strong>Local Keep AI</strong>, <strong>A Follower of Christ</strong>, and <strong>ForgeLayer Studio</strong>), located at 611 N Occidental Boulevard, Apt 9, Los Angeles, CA 90026, United States.
      </p>
      <p>By browsing this website, downloading software, purchasing digital books, or ordering physical products, you agree to be bound by these Terms and our <a href="{prefix}privacy/">Privacy Policy</a> and <a href="{prefix}refunds/">Refund Policy</a>.</p>

      <section>
        <h2>1. Eligibility &amp; Geographic Availability</h2>
        <p>
          You must be at least 18 years old (or the age of legal majority in your jurisdiction, with parental/guardian consent where permitted) to purchase paid products or enter into binding agreements. Products are offered globally subject to applicable export-control, sanctions, and marketplace territory restrictions.
        </p>
      </section>

      <section>
        <h2>2. Products, Pricing &amp; Currencies</h2>
        <ul>
          <li><strong>Software &amp; AI Services:</strong> Free software, CLI tools, and browser extensions are provided at no cost. Paid cloud subscription tiers for <em>Local Keep AI</em> (Starter $19.99/mo, Pro $49.99/mo, Premium $99.99/mo, Ultra $199.99/mo, or annual equivalents) renew automatically until canceled.</li>
          <li><strong>Digital Books &amp; Resources:</strong> E-books, printable coloring packs, study libraries, and songbooks sold via Payhip, Amazon KDP, or Draft2Digital/Books2Read are delivered digitally in PDF, EPUB, or ZIP formats.</li>
          <li><strong>Physical 3D-Printed Products:</strong> <em>ForgeLayer Studio</em> architectural desk accessories, Gridfinity trays, planters, and carbon-nylon hardware are printed to order in Matte Black PLA, White PLA, Clear PLA, or Charcoal PA 612 CF.</li>
          <li><strong>Currency Display:</strong> Base list prices are stated in U.S. Dollars (USD). Localized currency figures displayed on this site for non-US countries are approximate estimates; final checkout amounts and exchange rates are determined at checkout by the applicable payment processor or marketplace (Stripe, Payhip, Amazon, Microsoft Store, or Google Play) plus any applicable sales tax, VAT, or GST.</li>
        </ul>
      </section>

      <section>
        <h2>3. Licenses &amp; Intellectual Property</h2>
        <ul>
          <li><strong>Software &amp; Extensions:</strong> Open-source plugins and packages remain governed by their repository licenses (e.g., MIT/Apache-2.0 as stated in each repository). Proprietary apps and cloud services are licensed on a limited, non-exclusive, non-transferable, revocable basis for lawful use.</li>
          <li><strong>Digital Publications &amp; Print Licenses:</strong> Unless a listing explicitly grants a Church, Classroom, or Unlimited Single-Organization Print License, digital books and coloring packs are licensed solely for personal, household, non-commercial use. Redistribution, resale, or public re-hosting of paid PDF/EPUB files is prohibited.</li>
          <li><strong>Trademarks &amp; Copyright:</strong> All original artwork, CAD designs, software code, and branding belong to Man Of Tech LLC or its licensors. To submit a DMCA copyright notice, email <a href="mailto:laynefaler@gmail.com">laynefaler@gmail.com</a>.</li>
        </ul>
      </section>

      <section>
        <h2>4. Subscriptions, Billing &amp; Refunds</h2>
        <p>
          Card and wallet charges processed directly through Man Of Tech LLC appear under the statement descriptor <code>MAN OF TECH LLC</code>. Subscriptions renew until canceled via your billing portal or by emailing <a href="mailto:laynefaler@gmail.com">laynefaler@gmail.com</a> prior to the renewal date. Refund eligibility, digital download re-delivery, and 3D-printed product return terms are governed by our <a href="{prefix}refunds/">Refund, Cancellation &amp; Shipping Policy</a>.
        </p>
      </section>

      <section>
        <h2>5. Acceptable Use &amp; Safety Warnings</h2>
        <p>
          You agree not to use our software, AI tools, or websites for unlawful, abusive, infringing, or automated scraping/denial-of-service purposes. For physical 3D-printed PLA products, do not expose parts to sustained temperatures above 130&deg;F / 55&deg;C (such as closed hot vehicle dashboards in summer) or open flames; use PA 612 CF carbon-nylon parts where high heat resistance is required.
        </p>
      </section>

      <section>
        <h2>6. Disclaimers &amp; Limitation of Liability</h2>
        <p>
          TO THE MAXIMUM EXTENT PERMITTED BY LAW, ALL WEBSITES, SOFTWARE, AI OUTPUTS, AND DIGITAL CONTENT ARE PROVIDED &ldquo;AS IS&rdquo; AND &ldquo;AS AVAILABLE&rdquo; WITHOUT WARRANTIES OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, OR NON-INFRINGEMENT. AI-GENERATED OUTPUTS MUST BE INDEPENDENTLY VERIFIED BEFORE RELIANCE IN CRITICAL, LEGAL, MEDICAL, FINANCIAL, OR ENGINEERING CONTEXTS. TO THE FULLEST EXTENT PERMITTED BY LAW, MAN OF TECH LLC&rsquo;S AGGREGATE LIABILITY FOR ANY CLAIM ARISING FROM A PRODUCT OR SERVICE SHALL NOT EXCEED THE AMOUNT YOU ACTUALLY PAID TO MAN OF TECH LLC FOR THAT PRODUCT OR SERVICE DURING THE TWELVE (12) MONTHS PRECEDING THE CLAIM.
        </p>
      </section>

      <section>
        <h2>7. Governing Law &amp; Contact</h2>
        <p>
          These Terms are governed by the laws of the State of California, United States, without regard to conflict-of-law principles, except where mandatory consumer protection laws in your country of residence apply. Questions may be directed to:
        </p>
        <p>
          <strong>Man Of Tech LLC (Layne Faler)</strong><br>
          611 N Occidental Boulevard, Apt 9, Los Angeles, CA 90026, United States<br>
          Email: <a href="mailto:laynefaler@gmail.com">laynefaler@gmail.com</a> · Phone: <a href="tel:+16696498725">+1 (669) 649-8725</a>
        </p>
      </section>
    </article>
  </main>
"""
    return page_shell(
        title="Terms of Service | Man Of Tech LLC",
        description="Terms of Service for Man Of Tech LLC covering software, AI subscriptions, digital books, 3D printed hardware, licensing, billing, and California governing law.",
        canonical="/terms/",
        active_nav="terms",
        prefix=prefix,
        body_html=body,
        script_entry=f"import {{ initSecondaryPage }} from '{prefix}js/secondary.js'; initSecondaryPage();",
        keywords="Man Of Tech LLC terms of service, licensing, Local Keep AI terms, ForgeLayer Studio terms",
        json_ld={
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "WebPage",
                    "url": f"{DOMAIN}/terms/",
                    "name": "Terms of Service | Man Of Tech LLC",
                    "inLanguage": "en",
                    "publisher": {"@id": f"{DOMAIN}/#organization"},
                },
                _breadcrumb_node([("Home", "/"), ("Terms of Service", "/terms/")]),
            ],
        },
    )


def build_refunds(prefix: str) -> str:
    body = f"""
  <main id="main-content" class="wrap" tabindex="-1">
    <article class="legal-doc">
      <span class="eyebrow">Customer Protection · Last Updated December 8, 2026</span>
      <h1 data-i18n="refundsTitle">Refund, Cancellation &amp; Shipping Policy</h1>
      <p>
        We want every purchase from <strong>Man Of Tech LLC</strong> (<code>MAN OF TECH LLC</code>) to be clear, predictable, and fair—whether you are subscribing to software, downloading a book library, or ordering 3D printed hardware.
      </p>

      <section>
        <h2>1. Software &amp; AI Subscriptions (Local Keep AI)</h2>
        <ul>
          <li><strong>Free Plan Always Available:</strong> Evaluate core local and browser models at $0/month before upgrading.</li>
          <li><strong>14-Day First-Purchase Guarantee:</strong> If you upgrade to a paid plan and decide it is not right for you within 14 days of your first paid charge, email <a href="mailto:laynefaler@gmail.com">laynefaler@gmail.com</a> or <a href="mailto:info@localkeep.ai">info@localkeep.ai</a> for a full refund.</li>
          <li><strong>Cancel Anytime:</strong> Cancel recurring subscriptions anytime before the next billing cycle from your billing dashboard or by contacting support; access remains active through the end of the current paid period.</li>
          <li><strong>Always Refunded:</strong> Duplicate charges, billing errors, charges occurring after timely cancellation, or unauthorized transactions are refunded in full upon verification.</li>
        </ul>
      </section>

      <section>
        <h2>2. Digital Books, Study Packs &amp; Instant Downloads</h2>
        <ul>
          <li><strong>Immediate Re-Delivery Guarantee:</strong> If a download link expires, fails to arrive, or a ZIP/PDF/EPUB archive is corrupted, contact <a href="mailto:laynefaler@gmail.com">laynefaler@gmail.com</a> with your order email for immediate replacement files.</li>
          <li><strong>Refunds:</strong> Because digital files cannot be returned once downloaded, sales are generally final except for accidental duplicate orders, defective/unreadable files we cannot resolve within 48 hours, or mandatory statutory withdrawal rights in your jurisdiction (such as EU/UK rules where applicable before download begins).</li>
          <li><strong>Third-Party Marketplaces:</strong> Purchases made through Amazon Kindle, Apple Books, Google Play, Microsoft Store, or Kobo are additionally governed by that platform&rsquo;s refund workflow.</li>
        </ul>
      </section>

      <section>
        <h2>3. Physical 3D-Printed Products (ForgeLayer Studio)</h2>
        <ul>
          <li><strong>Made-to-Order Dispatch:</strong> In-stock Phase 1 Matte Black PLA items typically print, inspect, and ship within 1–3 business days from Los Angeles, California, with carrier tracking sent by email.</li>
          <li><strong>Pre-Print Cancellation:</strong> Contact us within 12 hours of placing an order (or before printing begins) for a full cancellation and refund.</li>
          <li><strong>Damaged or Defective Shipments:</strong> If a part arrives cracked, warped, or incorrect, email photos and your order ID within 30 days of delivery for a free replacement or full refund.</li>
          <li><strong>30-Day Standard Returns:</strong> Unused items in original condition may be returned within 30 days of delivery (buyer pays return shipping unless the item was defective or sent in error).</li>
        </ul>
      </section>

      <section>
        <h2>4. How to Request a Refund or Dispute Resolution</h2>
        <p>
          Before opening a bank dispute, please contact us directly so we can resolve your request promptly (typically within 2 business days; approved refunds return to the original payment method within 3–10 business days depending on your bank).
        </p>
        <p>
          <strong>Support Email:</strong> <a href="mailto:laynefaler@gmail.com">laynefaler@gmail.com</a><br>
          <strong>Support Phone:</strong> <a href="tel:+16696498725">+1 (669) 649-8725</a><br>
          <strong>Address:</strong> 611 N Occidental Boulevard, Apt 9, Los Angeles, CA 90026, United States
        </p>
      </section>
    </article>
  </main>
"""
    return page_shell(
        title="Refund, Cancellation & Shipping Policy | Man Of Tech LLC",
        description="Refund, subscription cancellation, digital delivery, and physical 3D print shipping policy for Man Of Tech LLC.",
        canonical="/refunds/",
        active_nav="refunds",
        prefix=prefix,
        body_html=body,
        script_entry=f"import {{ initSecondaryPage }} from '{prefix}js/secondary.js'; initSecondaryPage();",
        keywords="Man Of Tech LLC refund policy, cancellation, shipping policy, 30-day returns",
        json_ld={
            "@context": "https://schema.org",
            "@graph": [
                _organization_node(),
                {
                    "@type": "WebPage",
                    "url": f"{DOMAIN}/refunds/",
                    "name": "Refund, Cancellation & Shipping Policy | Man Of Tech LLC",
                    "inLanguage": "en",
                    "publisher": {"@id": f"{DOMAIN}/#organization"},
                    "mainEntity": {"@id": f"{DOMAIN}/#return-policy"},
                },
                {
                    "@type": "MerchantReturnPolicy",
                    "@id": f"{DOMAIN}/#return-policy",
                    "name": "Man Of Tech LLC 30-Day Physical Hardware Return Policy",
                    "url": f"{DOMAIN}/refunds/",
                    "applicableCountry": "US",
                    "returnPolicyCategory": "https://schema.org/MerchantReturnFiniteReturnWindow",
                    "merchantReturnDays": 30,
                    "returnMethod": "https://schema.org/ReturnByMail",
                    "returnFees": "https://schema.org/ReturnShippingFees",
                    "refundType": "https://schema.org/FullRefund",
                },
                _breadcrumb_node([("Home", "/"), ("Refund Policy", "/refunds/")]),
            ],
        },
    )


def build_404() -> str:
    body = """
  <main id="main-content" class="wrap" tabindex="-1">
    <article class="legal-doc">
      <span class="eyebrow">404 · Page Not Found</span>
      <h1>Page Not Found</h1>
      <p>The page you requested has moved or does not exist. Explore all Man Of Tech LLC products or contact customer support below.</p>
      <div class="hero-actions" style="margin-block-start: 1.25rem;">
        <a class="btn btn-primary" href="/index.html">View All Products</a>
        <a class="btn btn-secondary" href="/support/">Customer Support</a>
      </div>
    </article>
  </main>
"""
    return page_shell(
        title="Page Not Found | Man Of Tech LLC",
        description="Man Of Tech LLC page not found. Browse all products or contact customer support.",
        canonical="/404.html",
        active_nav="",
        prefix="/",
        body_html=body,
        script_entry="import { initSecondaryPage } from '/js/secondary.js'; initSecondaryPage();",
        robots="noindex, follow",
        include_hreflang=False,
    )


def build_llms_txt(catalog: dict) -> str:
    counts = catalog.get("counts") or {}
    promo = catalog.get("promo") or {}
    lines = [
        "# Man Of Tech LLC (manoftechllc.com)",
        "",
        "> Official global storefront operated by Layne Faler (DBA Man Of Tech LLC, Local Keep AI, ForgeLayer Studio, A Follower of Christ), based in Los Angeles, California.",
        "",
        "Man Of Tech LLC sells ForgeLayer Studio 3D-printed hardware, Local Keep AI software & IDE plugins, and Christian books, Bibles, and sacred music libraries with permanent catalog routing and checkout links.",
        "",
        "## Catalog Overview",
        f"- Total verified products: {counts.get('total', 0)}",
        f"- Software, AI & IDE Plugins: {counts.get('software', 0)}",
        f"- Books, Bibles, Music Albums & Visual Libraries: {counts.get('books', 0)}",
        f"- ForgeLayer Studio 3D Printed Hardware & STL Vaults: {counts.get('prints', 0)} ({counts.get('bundles', 0)} bundles)",
        f"- Seasonal Promotion: Code `{promo.get('code', 'XMAS20')}` ({promo.get('percentOff', 20)}% off) + Free Standard US Shipping on every physical US order (plus optional $9.95 2-3 Day Rush); year-round 15% off with `SAVE15` / `NEWYEAR15`.",
        "",
        "## Machine-Readable Catalog & Feed Endpoints",
        f"- [Storefront Home]({DOMAIN}/): Interactive storefront with currency estimates and 44 UI languages.",
        f"- [All Market URLs & Redirects Directory]({DOMAIN}/markets/): Searchable product link index and CSV export.",
        f"- [Full Product Catalog JSON]({DOMAIN}/data/catalog.json): Complete structured inventory across all divisions.",
        f"- [Complete Redirect & Product Links JSON]({DOMAIN}/data/links.json): Canonical /p/ and /go/ redirect mappings.",
        f"- [Google Shopping & Merchant Center XML Feed]({DOMAIN}/merchant-feed.xml): RSS 2.0 product feed for all in-stock physical 3D prints.",
        f"- [XML Sitemap with Product Images]({DOMAIN}/sitemap.xml): Full crawl sitemap with image extensions.",
        "",
        "## Policies & Support",
        f"- [Customer Support]({DOMAIN}/support/): Contact Layne Faler (laynefaler@gmail.com | +1 669-649-8725).",
        f"- [Privacy Policy]({DOMAIN}/privacy/): Data handling and security disclosures.",
        f"- [Terms of Service]({DOMAIN}/terms/): Software, digital publication, and physical hardware terms.",
        f"- [Refund, Cancellation & Shipping Policy]({DOMAIN}/refunds/): 14-day subscription guarantee and 30-day physical hardware returns.",
        "",
        "## Flagship Redirects",
        f"- [Local Keep AI]({DOMAIN}/go/localkeep/): Private local-first AI platform, desktop apps, and CLI.",
        f"- [Holiday Gift Event]({DOMAIN}/go/christmas/): Christmas 2026 bundles and gift collections.",
        f"- [Complete All-8 Digital STL Vault]({DOMAIN}/go/stl-vault/): Instant digital 3D-printable STL/3MF master pack.",
        f"- [Priority Christmas Rush Upgrade]({DOMAIN}/go/rush-shipping/): Optional $9.95 2-3 day carrier upgrade.",
        f"- [Free Bible Study & Genesis Starter Pack]({DOMAIN}/go/free-starter/): $0 digital starter download.",
    ]
    return "\n".join(lines) + "\n"


def write_pair(slug: str, builder) -> None:
    # Write both /<slug>/index.html (clean directory URL) and /<slug>.html (direct file URL)
    sub_dir = ROOT / slug
    sub_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_text(sub_dir / "index.html", builder("../"))
    atomic_write_text(ROOT / f"{slug}.html", builder(""))


def main() -> None:
    global ASSET_VERSION
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    ASSET_VERSION = _compute_frontend_asset_version()
    atomic_write_text(ROOT / "index.html", build_home(catalog))
    write_pair("support", build_support)
    write_pair("privacy", build_privacy)
    write_pair("terms", build_terms)
    write_pair("refunds", build_refunds)
    atomic_write_text(ROOT / "404.html", build_404())
    atomic_write_text(ROOT / ".nojekyll", "")
    atomic_write_text(
        ROOT / "robots.txt",
        "User-agent: *\nAllow: /\nSitemap: https://manoftechllc.com/sitemap.xml\n",
    )
    atomic_write_text(ROOT / "llms.txt", build_llms_txt(catalog))

    import sys as _sys  # noqa: PLC0415
    _sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_product_routes  # noqa: PLC0415
    build_product_routes.generate_all_routes(catalog, page_shell)
    print("Generated all pages, sitemap.xml, robots.txt, and .nojekyll")


if __name__ == "__main__":
    main()
