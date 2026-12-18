#!/usr/bin/env python3
"""Generate static SEO product detail pages (/p/<id>/), redirect URLs (/go/<slug>/),
market directory (/markets/), data/links.json, and full sitemap.xml for manoftechllc.com."""

from __future__ import annotations

import html
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Callable

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_pages import GA_MEASUREMENT_ID, atomic_write_text  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "https://manoftechllc.com"


def _image_dimensions(rel_path: str, cache: dict[str, tuple[int, int]]) -> tuple[int, int]:
    if rel_path in cache:
        return cache[rel_path]
    fp = ROOT / rel_path
    dims = (1200, 900)
    if fp.exists():
        try:
            with Image.open(fp) as im:
                if im.width > 0 and im.height > 0:
                    dims = (int(im.width), int(im.height))
        except Exception:
            pass
    cache[rel_path] = dims
    return dims

AMAZON_DOMAINS = {
    "US": "amazon.com", "CA": "amazon.ca", "MX": "amazon.com.mx", "BR": "amazon.com.br",
    "GB": "amazon.co.uk", "UK": "amazon.co.uk", "IE": "amazon.co.uk",
    "DE": "amazon.de", "AT": "amazon.de", "CH": "amazon.de",
    "FR": "amazon.fr", "ES": "amazon.es", "IT": "amazon.it", "NL": "amazon.nl",
    "BE": "amazon.com.be", "SE": "amazon.se", "PL": "amazon.pl", "TR": "amazon.com.tr",
    "SA": "amazon.sa", "AE": "amazon.ae", "EG": "amazon.eg",
    "JP": "amazon.co.jp", "IN": "amazon.in", "AU": "amazon.com.au", "SG": "amazon.sg",
}


def _slugify(val: str) -> str:
    return re.sub(r"[^a-z0-9-]+", "-", val.lower()).strip("-")


def _resolve_primary_target(item: dict) -> dict:
    if item.get("stripeUrl"):
        return {"label": "Buy Now · Stripe Checkout", "url": item["stripeUrl"], "type": "stripe"}
    links = item.get("links") or []
    if links:
        return links[0]
    if item.get("url"):
        return {"label": "Open Storefront", "url": item["url"], "type": "web"}
    return {"label": "Order / Request Product", "url": f"{DOMAIN}/p/{item['id']}/#order", "type": "detail"}


def _write_redirect_page(slug: str, target_url: str, title: str, *, asin: str = "", play_pkg: str = "", msstore: bool = False) -> str:
    slug = slug.strip("/")
    out_dir = ROOT / "go" / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    esc_url = html.escape(target_url, quote=True)
    esc_title = html.escape(title)

    loc_js = ""
    if asin or play_pkg or msstore:
        amz_json = json.dumps(AMAZON_DOMAINS, separators=(",", ":"))
        loc_js = f"""
    const amazonMap = {amz_json};
    const qCountry = new URLSearchParams(location.search).get("country") || localStorage.getItem("mot_country") || "";
    const navLang = navigator.language || "en-US";
    const guessCountry = (qCountry || (navLang.includes("-") ? navLang.split("-")[1] : "US")).toUpperCase();
    const lang = new URLSearchParams(location.search).get("lang") || localStorage.getItem("mot_lang") || navLang;
    {"dest = 'https://www.' + (amazonMap[guessCountry] || 'amazon.com') + '/dp/' + " + json.dumps(asin) + ";" if asin else ""}
    {"dest = 'https://play.google.com/store/apps/details?id=' + " + json.dumps(play_pkg) + " + '&hl=' + encodeURIComponent(lang.replace('-', '_')) + '&gl=' + encodeURIComponent(guessCountry);" if play_pkg else ""}
    {"dest = dest.split('?')[0] + '?hl=' + encodeURIComponent(lang) + '&gl=' + encodeURIComponent(guessCountry);" if msstore else ""}
"""

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="robots" content="noindex, nofollow">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' 'unsafe-inline' https://www.googletagmanager.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; connect-src 'self' https://www.google-analytics.com https://analytics.google.com https://region1.google-analytics.com https://www.googletagmanager.com; object-src 'none'; base-uri 'self'; upgrade-insecure-requests">
  <title>Redirecting to {esc_title} | Man Of Tech LLC</title>
  <meta http-equiv="refresh" content="1;url={esc_url}">
  <link rel="stylesheet" href="/css/styles.css">
  <script async src="https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}"></script>
  <script>
    (function(){{
      var dest = {json.dumps(target_url)};{loc_js}
      var done = false;
      function go(){{
        if (done) return;
        done = true;
        window.location.replace(dest);
      }}
      window.dataLayer = window.dataLayer || [];
      function gtag(){{dataLayer.push(arguments);}}
      gtag('js', new Date());
      gtag('config', '{GA_MEASUREMENT_ID}', {{ send_page_view: false }});
      gtag('event', 'redirect_outbound', {{
        redirect_slug: {json.dumps(slug)},
        destination_url: dest,
        page_title: {json.dumps(title)},
        transport_type: 'beacon',
        event_callback: go
      }});
      setTimeout(go, 180);
    }})();
  </script>
</head>
<body>
  <main class="wrap" style="padding-block: 4rem;">
    <article class="legal-doc">
      <span class="eyebrow">Man Of Tech LLC · Official Product Redirect</span>
      <h1>{esc_title}</h1>
      <p>Redirecting you directly to the verified official storefront link:</p>
      <p><a class="btn btn-primary" href="{esc_url}" rel="noopener noreferrer">Continue to Destination &rarr;</a></p>
      <p class="card-meta" style="margin-block-start: 1rem;">Destination URL: <code>{esc_url}</code></p>
    </article>
  </main>
</body>
</html>
"""
    atomic_write_text(out_dir / "index.html", doc)
    return f"{DOMAIN}/go/{slug}/"


def _build_product_detail_html(
    item: dict,
    link_record: dict,
    page_shell: Callable[..., str],
    family_variants: list[dict] | None = None,
    related_items: list[dict] | None = None,
    img_dim_cache: dict[str, tuple[int, int]] | None = None,
) -> str:
    pid = item["id"]
    title = item["title"]
    esc_title = html.escape(title)
    desc = item.get("description") or f"{title} by Man Of Tech LLC."
    meta_desc = desc[:280]
    gallery = item.get("gallery") or ([item["image"]] if item.get("image") else [])
    primary_img = gallery[0] if gallery else "assets/studio/shop_hero_banner.webp"
    og_img_url = f"{DOMAIN}/{primary_img}"
    img_w, img_h = _image_dimensions(primary_img, img_dim_cache if img_dim_cache is not None else {})

    price_usd = float(item.get("priceUsd") or 0)
    price_disp = item.get("priceLabel") or ("Free" if price_usd <= 0 else f"${price_usd:,.2f} USD")
    is_preorder = item.get("status") == "phase2_upcoming"
    og_avail = "preorder" if is_preorder else "instock"
    if item.get("isDigital") or item.get("division") == "books":
        avail_label = "Instant Digital Download"
    elif is_preorder:
        avail_label = "Upcoming Release"
    elif item.get("filamentKey") == "white_pla":
        avail_label = "In Stock · White PLA (Loaded Now)"
    elif item.get("filament"):
        avail_label = f"In Stock · {item['filament']}"
    else:
        avail_label = "In Stock"

    extra_head_parts = [
        f'<link rel="preload" as="image" href="../../{html.escape(primary_img, quote=True)}" fetchpriority="high">',
        '<meta property="og:brand" content="Man Of Tech LLC">',
        '<meta property="product:brand" content="Man Of Tech LLC">',
        f'<meta property="product:category" content="{html.escape(str(item.get("category") or "Products"), quote=True)}">',
        '<meta property="product:condition" content="new">',
        f'<meta property="product:availability" content="{og_avail}">',
        f'<meta property="product:price:amount" content="{price_usd:.2f}">',
        '<meta property="product:price:currency" content="USD">',
        f'<meta property="product:retailer_item_id" content="{html.escape(str(item.get("sku") or pid), quote=True)}">',
        '<meta name="twitter:label1" content="Price">',
        f'<meta name="twitter:data1" content="{html.escape(price_disp, quote=True)}">',
        '<meta name="twitter:label2" content="Availability">',
        f'<meta name="twitter:data2" content="{html.escape(avail_label, quote=True)}">',
    ]
    if item.get("filament"):
        extra_head_parts.append(f'<meta property="product:material" content="{html.escape(str(item["filament"]), quote=True)}">')
    extra_head = "\n  ".join(extra_head_parts)

    # Rich Schema.org JSON-LD Graph (Product + BreadcrumbList)
    is_digital_item = bool(item.get("isDigital")) or item.get("division") == "books" or (price_usd > 0 and item.get("division") == "software")
    offer_obj: dict[str, object] = {
        "@type": "Offer",
        "priceCurrency": "USD",
        "price": f"{price_usd:.2f}",
        "priceValidUntil": "2027-12-31",
        "availability": "https://schema.org/PreOrder" if is_preorder else "https://schema.org/InStock",
        "itemCondition": "https://schema.org/NewCondition",
        "seller": {"@type": "Organization", "name": "Man Of Tech LLC", "url": f"{DOMAIN}/"},
        "url": link_record["markets"][0]["targetUrl"] if link_record["markets"] else f"{DOMAIN}/p/{pid}/",
        "hasMerchantReturnPolicy": (
            {
                "@type": "MerchantReturnPolicy",
                "applicableCountry": "US",
                "returnPolicyCategory": "https://schema.org/MerchantReturnNotPermitted",
                "merchantReturnLink": f"{DOMAIN}/refunds/",
            }
            if is_digital_item
            else {
                "@type": "MerchantReturnPolicy",
                "applicableCountry": "US",
                "returnPolicyCategory": "https://schema.org/MerchantReturnFiniteReturnWindow",
                "merchantReturnDays": 30,
                "returnMethod": "https://schema.org/ReturnByMail",
                "returnFees": "https://schema.org/ReturnShippingFees",
                "merchantReturnLink": f"{DOMAIN}/refunds/",
            }
        ),
    }
    if item.get("division") == "prints" and not item.get("isDigital"):
        offer_obj["shippingDetails"] = {
            "@type": "OfferShippingDetails",
            "shippingRate": {"@type": "MonetaryAmount", "value": "0.00", "currency": "USD"},
            "shippingDestination": {"@type": "DefinedRegion", "addressCountry": "US"},
            "deliveryTime": {
                "@type": "ShippingDeliveryTime",
                "handlingTime": {"@type": "QuantitativeValue", "minValue": 1, "maxValue": 3, "unitCode": "DAY"},
                "transitTime": {"@type": "QuantitativeValue", "minValue": 2, "maxValue": 5, "unitCode": "DAY"},
            },
        }
    kw_tokens = list(
        dict.fromkeys(
            tok
            for tok in [
                title,
                str(item.get("sku") or ""),
                str(item.get("category") or ""),
                str(item.get("division") or ""),
                str(item.get("filament") or ""),
                str(item.get("platform") or ""),
                str(item.get("languageLabel") or ""),
                *(str(t) for t in (item.get("tags") or [])),
                *(str(p) for p in (item.get("platforms") or [])),
                "Man Of Tech LLC",
            ]
            if tok and tok.strip()
        )
    )
    add_props: list[dict] = []
    for prop_key, prop_name in (
        ("dims", "Dimensions"),
        ("filament", "Material"),
        ("format", "Format"),
        ("languageLabel", "Edition Language"),
        ("platform", "Platform"),
    ):
        if item.get(prop_key):
            add_props.append({"@type": "PropertyValue", "name": prop_name, "value": str(item[prop_key])})

    product_node: dict[str, object] = {
        "@type": "Product",
        "@id": f"{DOMAIN}/p/{pid}/#product",
        "name": title,
        "description": desc,
        "image": [f"{DOMAIN}/{g}" for g in gallery],
        "brand": {"@type": "Brand", "name": "Man Of Tech LLC"},
        "manufacturer": {"@type": "Organization", "name": "Man Of Tech LLC", "url": f"{DOMAIN}/"},
        "category": item.get("category", "Products"),
        "itemCondition": "https://schema.org/NewCondition",
        "keywords": ", ".join(kw_tokens[:14]),
        "url": f"{DOMAIN}/p/{pid}/",
        "offers": offer_obj,
    }
    if item.get("sku"):
        product_node["sku"] = item["sku"]
        product_node["mpn"] = item["sku"]
    else:
        product_node["sku"] = pid
    if item.get("language") and item["language"] != "multi":
        product_node["inLanguage"] = item["language"]
    if item.get("filament"):
        product_node["material"] = item["filament"]
    if item.get("grams") and float(item.get("grams") or 0) > 0:
        product_node["weight"] = {"@type": "QuantitativeValue", "value": float(item["grams"]), "unitCode": "GRM"}
    if add_props:
        product_node["additionalProperty"] = add_props
    if item.get("designFamily") and len(family_variants or []) > 1:
        product_node["inProductGroupWithID"] = str(item["designFamily"])

    div_slug = str(item.get("division") or "all")
    div_label = div_slug.title() if div_slug else "Catalog"
    schema_obj = {
        "@context": "https://schema.org",
        "@graph": [
            product_node,
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "All Products", "item": f"{DOMAIN}/"},
                    {"@type": "ListItem", "position": 2, "name": div_label, "item": f"{DOMAIN}/#{div_slug}"},
                    {"@type": "ListItem", "position": 3, "name": title, "item": f"{DOMAIN}/p/{pid}/"},
                ],
            },
        ],
    }

    specs: list[tuple[str, str]] = [
        ("Division", item.get("division", "").title()),
        ("Category", item.get("category", "")),
        ("Price (USD)", price_disp),
    ]
    for k, label in [
        ("sku", "SKU"),
        ("platform", "Platform"),
        ("filament", "Material"),
        ("dims", "Dimensions"),
        ("format", "Format"),
        ("languageLabel", "Edition Language"),
        ("bundleNote", "Bundle Savings"),
    ]:
        if item.get(k):
            specs.append((label, str(item[k])))
    if item.get("platforms"):
        specs.append(("Platforms", ", ".join(item["platforms"])))
    if item.get("pricingTiers"):
        specs.append(("Pricing Tiers", " · ".join(item["pricingTiers"])))

    spec_html = "\n".join(
        f"<dt>{html.escape(k)}</dt><dd>{html.escape(v)}</dd>" for k, v in specs if v
    )

    action_buttons: list[str] = []
    for idx_m, m in enumerate(link_record["markets"]):
        m_url = html.escape(m["targetUrl"], quote=True)
        m_lbl = html.escape(m["label"])
        is_rush_addon = "rush priority shipping" in m["label"].lower()
        btn_cls = "btn btn-secondary" if (is_rush_addon or idx_m > 0 and item.get("stripeUrl")) else "btn btn-primary"
        attrs = [f'class="{btn_cls}"', f'href="{m_url}"', 'target="_blank"', 'rel="noopener noreferrer"', "data-market-link"]
        if m.get("asin"):
            attrs.append(f'data-asin="{html.escape(m["asin"], quote=True)}"')
        if item.get("playPackage") and "play.google.com" in m["targetUrl"]:
            attrs.append(f'data-play="{html.escape(item["playPackage"], quote=True)}"')
        attrs.append(f'data-base-url="{m_url}"')
        action_buttons.append(f"<a {' '.join(attrs)}>{m_lbl}</a>")

    if item.get("division") == "prints" and not item.get("stripeUrl"):
        action_buttons.append(f'<a class="btn btn-primary" href="../../index.html#prints">Order on Storefront</a>')

    market_rows = [
        f"""<tr>
          <td>Product Detail Page</td>
          <td><a href="{html.escape(link_record['detailUrl'], quote=True)}">{html.escape(link_record['detailUrl'])}</a></td>
          <td><button type="button" class="btn-mini" data-copy-url="{html.escape(link_record['detailUrl'], quote=True)}">Copy</button></td>
        </tr>""",
        f"""<tr>
          <td>Primary Branded Redirect</td>
          <td><a href="{html.escape(link_record['primaryRedirectUrl'], quote=True)}">{html.escape(link_record['primaryRedirectUrl'])}</a></td>
          <td><button type="button" class="btn-mini" data-copy-url="{html.escape(link_record['primaryRedirectUrl'], quote=True)}">Copy</button></td>
        </tr>""",
    ]
    for alias in link_record.get("aliasRedirects", []):
        market_rows.append(
            f"""<tr>
              <td>Short SKU Redirect</td>
              <td><a href="{html.escape(alias, quote=True)}">{html.escape(alias)}</a></td>
              <td><button type="button" class="btn-mini" data-copy-url="{html.escape(alias, quote=True)}">Copy</button></td>
            </tr>"""
        )
    for m in link_record["markets"]:
        market_rows.append(
            f"""<tr>
              <td>{html.escape(m['label'])} (Redirect)</td>
              <td><a href="{html.escape(m['redirectUrl'], quote=True)}">{html.escape(m['redirectUrl'])}</a></td>
              <td><button type="button" class="btn-mini" data-copy-url="{html.escape(m['redirectUrl'], quote=True)}">Copy</button></td>
            </tr>"""
        )
        market_rows.append(
            f"""<tr>
              <td>{html.escape(m['label'])} (Direct URL)</td>
              <td><a href="{html.escape(m['targetUrl'], quote=True)}" target="_blank" rel="noopener noreferrer">{html.escape(m['targetUrl'])}</a></td>
              <td><button type="button" class="btn-mini" data-copy-url="{html.escape(m['targetUrl'], quote=True)}">Copy</button></td>
            </tr>"""
        )

    def _asset_role_label(path: str, idx: int) -> str:
        low = path.lower()
        if idx == 0 or "-hero." in low:
            return "Studio Main"
        role_map = (
            ("-lifestyle.", "Realistic Scene"),
            ("-measurements.", "Measurements & Blueprint"),
            ("-features.", "Commercial Features"),
            ("-promo.", "Holiday Promo (XMAS20)"),
            ("-formats.", "Formats & Specs"),
            ("-value.", "Bundle Value"),
            ("-spec.", "Tech Specs"),
            ("-specs.", "Bundle Specs"),
            ("-ecosystem.", "Ecosystem"),
            ("-quickstart.", "Quick Start"),
            ("-20.", "Sheet Music"),
            ("-10.", "Inside Spread"),
        )
        for token, label in role_map:
            if token in low:
                return label
        if "-piece-" in low:
            num = low.split("-piece-")[-1].split(".")[0]
            return f"Piece #{num}"
        return f"Gallery Asset {idx + 1}"

    fallback_imgs = "\n".join(
        f'<figure class="visual-asset-tile"><img src="../../{html.escape(g, quote=True)}" alt="{esc_title} · {html.escape(_asset_role_label(g, i), quote=True)}" width="320" height="240" loading="lazy"><figcaption><span>{i+1}. {html.escape(_asset_role_label(g, i))}</span><a href="../../{html.escape(g, quote=True)}" target="_blank" rel="noopener noreferrer" download>Save</a></figcaption></figure>'
        for i, g in enumerate(gallery)
    )

    product_payload = json.dumps(item, ensure_ascii=False).replace("</", "<\\/")

    related_html = ""
    if related_items:
        rel_cards = []
        for rel in related_items[:4]:
            r_id = rel["id"]
            r_title = html.escape(rel.get("title", r_id))
            r_img = rel.get("image") or ((rel.get("gallery") or [primary_img])[0])
            r_price = float(rel.get("priceUsd") or 0)
            r_price_disp = rel.get("priceLabel") or ("Free" if r_price <= 0 else f"${r_price:,.2f} USD")
            rel_cards.append(
                f'<article class="visual-asset-tile related-card">'
                f'<a class="visual-asset-preview" href="../../p/{html.escape(r_id, quote=True)}/">'
                f'<img src="../../{html.escape(r_img, quote=True)}" alt="{r_title}" width="320" height="240" loading="lazy">'
                f'</a>'
                f'<figcaption class="related-card-body">'
                f'<a class="card-title-link" href="../../p/{html.escape(r_id, quote=True)}/">{r_title}</a>'
                f'<span class="card-meta">{html.escape(r_price_disp)}</span>'
                f'</figcaption>'
                f'</article>'
            )
        related_html = f"""
      <section class="visual-grid-section" aria-labelledby="related-products-heading">
        <h2 id="related-products-heading">Pairs Well With &amp; Popular Holiday Picks</h2>
        <div class="visual-asset-grid related-grid">
          {''.join(rel_cards)}
        </div>
      </section>"""

    pdp_cart_controls = ""
    if item.get("division") == "prints" and item.get("sku"):
        pdp_cart_controls = (
            f'<button type="button" class="btn btn-secondary" id="pdp-add-cart-btn" '
            f'data-sku="{html.escape(str(item["sku"]), quote=True)}" data-product-title="{esc_title}">'
            f'Add to Order Cart (<span id="pdp-cart-count">0</span>)</button>'
            f'<a class="btn btn-secondary" id="pdp-view-cart-link" href="../../index.html?cart=1#catalog">View Cart</a>'
        )

    body = f"""
  <main id="main-content" class="wrap" tabindex="-1">
    <nav aria-label="Breadcrumb" class="breadcrumb">
      <a href="../../index.html">All Products</a>
      <span aria-hidden="true">/</span>
      <a href="../../index.html#{html.escape(item.get('division', 'all'))}">{html.escape(item.get('division', '').title())}</a>
      <span aria-hidden="true">/</span>
      <span>{esc_title}</span>
    </nav>

    <article class="product-detail-shell">
      <div class="product-detail-top">
        <div id="product-gallery-mount">
          <img src="../../{html.escape(primary_img, quote=True)}" alt="{esc_title}" width="{img_w}" height="{img_h}" fetchpriority="high" style="width:100%;height:auto;border-radius:0.625rem;">
        </div>

        <div class="product-detail-summary">
          <div class="card-badges">
            <span class="badge badge-live">{html.escape(item.get('status', 'live').replace('_', ' ').title())}</span>
            <span class="badge">{html.escape(item.get('category', ''))}</span>
            <span class="badge badge-match">{len(gallery)} Visual Assets</span>
          </div>
          <h1>{esc_title}</h1>
          <p class="card-price" id="product-price-box">{html.escape(price_disp)}</p>
          <p>{html.escape(desc)}</p>

          {"".join([
              '<div class="variant-pills" aria-label="Material & Finish Options">'
              + "".join(
                  f'<a class="btn {"btn-primary" if v["id"] == pid else "btn-secondary"} variant-pill variant-{html.escape(str(v.get("filamentKey") or "black_pla"), quote=True)}" '
                  f'href="../../p/{html.escape(v["id"], quote=True)}/">'
                  f'<span class="swatch-dot swatch-{html.escape(str(v.get("filamentKey") or "black_pla"), quote=True)}" aria-hidden="true"></span>'
                  f'<span>{html.escape(str(v.get("filament") or v.get("sku") or "").replace(" (Bundle Set)", ""))} · ${float(v.get("priceUsd") or 0):.2f}'
                  f'{" (Loaded Now)" if v.get("filamentKey") == "white_pla" else ""}</span>'
                  f'</a>'
                  for v in (family_variants or [])
              )
              + '</div>'
          ]) if len(family_variants or []) > 1 else ""}

          <div class="hero-actions" style="margin-block: 1rem;">
            {''.join(action_buttons)}
            {pdp_cart_controls}
            <a class="btn btn-secondary" href="../../markets/">All Market Links</a>
            <a id="download-current-asset" class="btn btn-secondary" href="../../{html.escape(primary_img, quote=True)}" target="_blank" rel="noopener noreferrer" download>Download Current Image</a>
            <span class="copy">
              <button type="button" class="btn btn-secondary copy-button" id="share-product-btn" data-share-url="{DOMAIN}/p/{html.escape(pid, quote=True)}/" data-share-title="{esc_title}">Share / Copy Link</button>
              <span class="tip" role="status" id="share-product-status"></span>
            </span>
          </div>
          <div class="holiday-promo-strip" aria-label="Holiday offer and fast dispatch">
            <span class="promo-badge">XMAS20 · 20% OFF</span>
            <span>Use code <strong>XMAS20</strong> on Stripe &amp; digital editions · Free Standard US Shipping included</span>
            <a href="../../p/print-ship-priority-xmas/">Add 2-3 Day Rush Shipping ($9.95)</a>
          </div>

          <dl class="contact-list">
            {spec_html}
          </dl>
        </div>
      </div>

      <div id="product-all-assets-mount">
        <section class="visual-grid-section">
          <h2>All Product Visual Assets ({len(gallery)})</h2>
          <div class="visual-asset-grid">
            {fallback_imgs}
          </div>
        </section>
      </div>

      <section class="visual-grid-section" aria-labelledby="market-urls-heading" id="order">
        <h2 id="market-urls-heading">All Market URLs &amp; Redirect Links</h2>
        <p class="card-desc">Every official destination URL and permanent <code>manoftechllc.com/go/</code> redirect link for this product.</p>
        <div class="table-wrap">
          <table class="market-url-table">
            <thead>
              <tr><th>Channel / Link Type</th><th>URL</th><th>Action</th></tr>
            </thead>
            <tbody>
              {''.join(market_rows)}
            </tbody>
          </table>
        </div>
      </section>
      {related_html}
    </article>

    <script type="application/json" id="product-json-data">{product_payload}</script>
  </main>
"""
    return page_shell(
        title=f"{title} | Man Of Tech LLC",
        description=meta_desc,
        canonical=f"/p/{pid}/",
        active_nav="home",
        prefix="../../",
        body_html=body,
        script_entry=f"import {{ initProductPage }} from '../../js/product.js'; initProductPage({json.dumps(pid)}, '../../');",
        extra_head=extra_head,
        og_type="product",
        og_image=og_img_url,
        og_image_alt=f"{title} — Man Of Tech LLC",
        og_image_width=img_w,
        og_image_height=img_h,
        keywords=", ".join(kw_tokens[:12]),
        json_ld=schema_obj,
    )


def build_markets_page(prefix: str, counts: dict, page_shell: Callable[..., str]) -> str:
    body = f"""
  <main id="main-content" class="wrap" tabindex="-1">
    <article class="legal-doc" style="max-inline-size: none;">
      <span class="eyebrow">Marketing &amp; Sales Hub · {counts['total']} Verified Products</span>
      <h1>All Product Detail Pages, Market URLs &amp; Redirect Links</h1>
      <p>
        Complete index of every product page (<code>/p/&lt;id&gt;/</code>), branded redirect link (<code>/go/&lt;slug&gt;/</code>), and direct marketplace checkout URL (Stripe, Payhip, Amazon Kindle, Books2Read, Apple/Google/Microsoft/Chrome stores, GitHub, PyPI, npm, and IDE registries).
      </p>

      <div class="hero-actions" style="margin-block: 1rem;">
        <a class="btn btn-primary" href="{prefix}data/links.json" target="_blank" rel="noopener noreferrer" download>Download Full Links JSON</a>
        <button type="button" class="btn btn-secondary" id="export-markets-csv">Export Promo Links CSV</button>
        <a class="btn btn-secondary" href="{prefix}merchant-feed.xml" target="_blank" rel="noopener noreferrer">Google Shopping XML Feed</a>
        <a class="btn btn-secondary" href="{prefix}go/holiday-bundle/">Test Holiday Bundle Redirect (/go/holiday-bundle/)</a>
        <a class="btn btn-secondary" href="{prefix}index.html">Back to Visual Storefront</a>
      </div>

      <div class="filter-bar">
        <label class="visually-hidden" for="markets-search">Search products, SKUs, or market URLs</label>
        <input id="markets-search" type="search" placeholder="Search by product title, SKU, Stripe URL, Payhip URL, or /go/ redirect...">
        <label class="visually-hidden" for="markets-division">Filter by division</label>
        <select id="markets-division">
          <option value="">All divisions ({counts['total']})</option>
          <option value="software">Software, AI &amp; Plugins ({counts['software']})</option>
          <option value="books">Books &amp; Bibles ({counts['books']})</option>
          <option value="prints">3D Printed Hardware ({counts['prints']})</option>
        </select>
      </div>

      <p id="markets-count" class="card-meta" role="status" aria-live="polite">Loading directory...</p>
      <div id="markets-list" class="link-dir-grid"></div>
      <div class="load-more-wrap">
        <button type="button" id="markets-load-more" class="btn btn-secondary" hidden>Show More Products</button>
      </div>
    </article>
  </main>
"""
    markets_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "url": f"{DOMAIN}/markets/",
                "name": "All Product Detail Pages, Market URLs & Redirects | Man Of Tech LLC",
                "description": f"Complete directory of {counts['total']} verified Man Of Tech LLC product pages, marketplace checkout links, and branded redirect URLs.",
                "inLanguage": "en",
                "mainEntity": {"@type": "ItemList", "numberOfItems": counts["total"]},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "All Products", "item": f"{DOMAIN}/"},
                    {"@type": "ListItem", "position": 2, "name": "Markets Directory", "item": f"{DOMAIN}/markets/"},
                ],
            },
        ],
    }
    return page_shell(
        title="All Product Detail Pages, Market URLs & Redirects | Man Of Tech LLC",
        description=f"Searchable directory of all {counts['total']} Man Of Tech LLC product detail pages, Stripe & marketplace checkout URLs, and branded /go/ redirect links.",
        canonical="/markets/",
        active_nav="home",
        prefix=prefix,
        body_html=body,
        script_entry=f"import {{ initMarketsDirectory }} from '{prefix}js/markets.js'; initMarketsDirectory('{prefix}');",
        keywords="Man Of Tech LLC directory, product URLs, Stripe checkout links, Payhip books, Books2Read, 3D print SKUs, branded redirects",
        json_ld=markets_ld,
    )


def _prune_stale_subdirs(parent: Path, valid_names: set[str]) -> None:
    if not parent.is_dir():
        return
    for child in list(parent.iterdir()):
        if child.name == ".DS_Store" or child.name in valid_names:
            continue
        if child.is_dir():
            shutil.rmtree(child, ignore_errors=True)
        else:
            try:
                child.unlink()
            except OSError:
                pass


def generate_all_routes(catalog: dict, page_shell: Callable[..., str]) -> None:
    p_root = ROOT / "p"
    go_root = ROOT / "go"
    p_root.mkdir(parents=True, exist_ok=True)
    go_root.mkdir(parents=True, exist_ok=True)

    img_dim_cache: dict[str, tuple[int, int]] = {}
    valid_p_ids: set[str] = set()
    lastmod_day = str(catalog.get("updatedAt") or "2026-12-11")[:10]

    all_items = [
        *catalog.get("software", []),
        *catalog.get("books", []),
        *catalog.get("prints", []),
    ]
    mat_order = {"white_pla": 0, "black_pla": 1, "pa612_cf": 2, "clear_pla": 3}
    variants_by_family: dict[str, list[dict]] = {}
    for p_it in catalog.get("prints", []):
        fam = str(p_it.get("designFamily") or "").strip()
        if fam and not p_it.get("isDigital"):
            variants_by_family.setdefault(fam, []).append(p_it)
    for fam_list in variants_by_family.values():
        fam_list.sort(key=lambda x: mat_order.get(str(x.get("filamentKey") or ""), 9))

    # Pre-index category items and flagship bundles for deterministic related cross-sell suggestions
    by_category: dict[str, list[dict]] = {}
    holiday_bundles: list[dict] = []
    for it in all_items:
        by_category.setdefault(str(it.get("category") or ""), []).append(it)
        if it.get("isBundle") and it.get("filamentKey", "black_pla") in ("white_pla", "black_pla"):
            holiday_bundles.append(it)

    def _pick_related(target_item: dict) -> list[dict]:
        tid = target_item["id"]
        tfam = str(target_item.get("designFamily") or "")
        seen_ids = {tid}
        seen_fams = {tfam} if tfam else set()
        picked: list[dict] = []
        candidates = [
            *by_category.get(str(target_item.get("category") or ""), []),
            *holiday_bundles,
        ]
        for cand in candidates:
            cid = cand["id"]
            cfam = str(cand.get("designFamily") or "")
            if cid in seen_ids or (cfam and cfam in seen_fams) or cand.get("filamentKey") == "clear_pla":
                continue
            seen_ids.add(cid)
            if cfam:
                seen_fams.add(cfam)
            picked.append(cand)
            if len(picked) >= 4:
                break
        return picked

    link_records: list[dict] = []
    used_redirect_slugs: set[str] = set()
    sitemap_entries: list[tuple[str, str, str, list[tuple[str, str]]]] = [
        (
            f"{DOMAIN}/",
            "1.0",
            "daily",
            [
                (f"{DOMAIN}/assets/studio/social_promo_card.jpg", "Man Of Tech LLC Official Catalog"),
                (f"{DOMAIN}/assets/studio/shop_hero_banner.webp", "Man Of Tech LLC Storefront"),
            ],
        ),
        (f"{DOMAIN}/markets/", "0.9", "daily", []),
        (f"{DOMAIN}/support/", "0.8", "monthly", []),
        (f"{DOMAIN}/privacy/", "0.8", "monthly", []),
        (f"{DOMAIN}/terms/", "0.8", "monthly", []),
        (f"{DOMAIN}/refunds/", "0.7", "monthly", []),
    ]

    for item in all_items:
        pid = item["id"]
        primary = _resolve_primary_target(item)
        primary_url = primary["url"]

        # Primary redirect /go/<id>/
        primary_redir = _write_redirect_page(
            pid,
            primary_url,
            item["title"],
            asin=item.get("asin", "") if primary.get("type") == "amazon" or item.get("asin") else "",
            play_pkg=item.get("playPackage", ""),
            msstore=("apps.microsoft.com/detail/" in primary_url),
        )
        used_redirect_slugs.add(pid)

        # Short SKU alias redirect /go/<sku-lower>/
        alias_redirs: list[str] = []
        if item.get("sku"):
            sku_slug = _slugify(item["sku"])
            if sku_slug and sku_slug not in used_redirect_slugs:
                alias_redirs.append(
                    _write_redirect_page(sku_slug, primary_url, item["title"])
                )
                used_redirect_slugs.add(sku_slug)

        # Market-specific redirects /go/<id>-<market>/
        raw_links = list(item.get("links") or [])
        if not raw_links:
            raw_links = [primary]

        market_entries: list[dict] = []
        for idx, lnk in enumerate(raw_links):
            l_url = lnk.get("url") or primary_url
            l_type = _slugify(lnk.get("type") or lnk.get("label") or f"m{idx+1}")
            candidate = f"{pid}-{l_type}"
            n = 2
            while candidate in used_redirect_slugs:
                candidate = f"{pid}-{l_type}-{n}"
                n += 1
            used_redirect_slugs.add(candidate)

            l_asin = lnk.get("asin") or (item.get("asin") if "amazon." in l_url else "")
            redir = _write_redirect_page(
                candidate,
                l_url,
                f"{item['title']} ({lnk.get('label', 'Store')})",
                asin=l_asin or "",
                play_pkg=item.get("playPackage", "") if "play.google.com" in l_url else "",
                msstore=("apps.microsoft.com/detail/" in l_url),
            )
            m_rec = {
                "label": lnk.get("label") or "Official Link",
                "type": lnk.get("type") or "web",
                "targetUrl": l_url,
                "redirectUrl": redir,
            }
            if l_asin:
                m_rec["asin"] = l_asin
            market_entries.append(m_rec)

        rec = {
            "id": pid,
            "sku": item.get("sku"),
            "division": item.get("division"),
            "title": item.get("title"),
            "detailPath": f"p/{pid}/",
            "detailUrl": f"{DOMAIN}/p/{pid}/",
            "primaryRedirectUrl": primary_redir,
            "aliasRedirects": alias_redirs,
            "markets": market_entries,
            "image": item.get("image", ""),
            "imageCount": len(item.get("gallery") or []),
            "images": [f"{DOMAIN}/{g}" for g in (item.get("gallery") or [])],
        }
        link_records.append(rec)

        # Product detail page /p/<id>/index.html
        p_dir = p_root / pid
        p_dir.mkdir(parents=True, exist_ok=True)
        valid_p_ids.add(pid)
        fam_vars = variants_by_family.get(str(item.get("designFamily") or ""), [])
        rel_vars = _pick_related(item)
        atomic_write_text(
            p_dir / "index.html",
            _build_product_detail_html(
                item,
                rec,
                page_shell,
                fam_vars,
                rel_vars,
                img_dim_cache=img_dim_cache,
            ),
        )
        sm_imgs = [(f"{DOMAIN}/{g}", item["title"]) for g in (item.get("gallery") or [])[:8]]
        sitemap_entries.append((f"{DOMAIN}/p/{pid}/", "0.8", "weekly", sm_imgs))

    # Branded flagship campaign redirects
    promo_targets = [
        ("christmas", f"{DOMAIN}/?gift=holiday-gift#catalog", "Christmas 2026 Gift Event | Man Of Tech LLC"),
        ("save15", f"{DOMAIN}/?gift=stripe-instant#catalog", "Save 15% Year-Round (Code SAVE15) | Man Of Tech LLC"),
        ("newyear15", f"{DOMAIN}/?gift=stripe-instant#catalog", "New Year Sale (Code NEWYEAR15) | Man Of Tech LLC"),
        ("stl-vault", "https://buy.stripe.com/4gM8wO121bfZ7YagGm9k43V", "Complete ForgeLayer All-8 Digital STL/3MF Master Vault"),
        ("fidget-bundle", "https://buy.stripe.com/bJe3cu8ut1Fpbam9dU9k41D", "Viral Tactile & Pass-Through Fidget 6-Pack Gift Box"),
        ("gridfinity-bundle", "https://buy.stripe.com/14A6oGbGF4RB6U675M9k41z", "Gridfinity Complete Workstation 4-Piece Bundle"),
        ("skadis-bundle", "https://buy.stripe.com/bJeeVc9yxgAjbam0Ho9k41A", "IKEA Skadis Creator Pegboard Wall 4-Pack Bundle"),
        ("planter-bundle", "https://buy.stripe.com/bJe5kC5ih0Bl5Q2cq69k41B", "Architectural Fluted & Self-Watering Planter Trio"),
        ("barista-bundle", "https://buy.stripe.com/00w5kC7qpbfZ5Q2gGm9k41C", "Coffee Station & Pantry Organizer 3-Pack Bundle"),
        ("holiday-bundle", "https://buy.stripe.com/6oUaEWeSR83N2DQ75M9k40n", "Holiday Modern Shelf Pair (2-Pack Bundle)"),
        ("desk-bundle", "https://buy.stripe.com/14A7sK9yxfwfa6iahY9k40m", "Matte Black Desk Command Kit (3-Pack Bundle)"),
        ("gamer-bundle", "https://buy.stripe.com/dRm00i4ed0BlguG1Ls9k40o", "Gamer Command Pack (3-Pack Bundle)"),
        ("rush-shipping", "https://buy.stripe.com/4gM5kC9yx4RB6U60Ho9k41y", "2-3 Day Holiday Express Priority Rush Upgrade ($9.95)"),
        ("priority-shipping", "https://buy.stripe.com/4gM5kC9yx4RB6U60Ho9k41y", "2-3 Day Holiday Express Priority Rush Upgrade ($9.95)"),
        ("free-starter", "https://payhip.com/b/aXHcg", "Free Bible Study & Genesis Coloring Starter Pack ($0)"),
        ("gumroad-starter", "https://laynefaler.gumroad.com/l/reecso", "Free Bible Study & Genesis Coloring Starter Pack ($0+ Gumroad)"),
        ("gumroad-comic-starter", "https://laynefaler.gumroad.com/l/gbopo", "Free Genesis Bible Comic & Study Starter Pack ($0+ Gumroad)"),
        ("gumroad-izdpkk", f"{DOMAIN}/p/payhip-rpn03/", "Traditional Christian Worship & Revival Hymns (Payhip + Gumroad)"),
        ("gumroad-ggkxw", f"{DOMAIN}/p/payhip-gvsas/", "Heritage Hymns, Spirituals & Sacred Carols (Payhip + Gumroad)"),
        ("gumroad-gissbg", f"{DOMAIN}/p/payhip-e4ux7/", "Complete Biblical Psalms Vol. II (Payhip + Gumroad)"),
        ("gumroad-apsjiq", f"{DOMAIN}/p/payhip-bgsih/", "Traditional Hymns & Worship Songs Vol. I (Payhip + Gumroad)"),
        ("localkeep", "https://localkeep.ai", "Local Keep AI Platform"),
        ("fire", "https://play.google.com/store/apps/details?id=org.fireinvestments.prod", "F.I.R.E. Android App"),
        ("answermate", "https://chromewebstore.google.com/detail/answermate-pro-ai-study-a/lgbagbdioahbpoodmihgdalmccfmdnph", "AnswerMate Pro Extension"),
        ("hired-always", "https://chromewebstore.google.com/detail/free-ai-job-application-c/kedoofhdliinkiibdljbplolfnbhaiia", "Hired Always Extension"),
        ("bibletrumper", "https://www.bibletrumper.net/", "BibleTrumper Sanctuary"),
        ("markets", f"{DOMAIN}/markets/", "All Markets & Redirects Directory"),
        ("support", f"{DOMAIN}/support/", "Customer Support"),
        ("privacy", f"{DOMAIN}/privacy/", "Privacy Policy"),
        ("terms", f"{DOMAIN}/terms/", "Terms of Service"),
        ("refunds", f"{DOMAIN}/refunds/", "Refund, Cancellation & Shipping Policy"),
    ]
    for slug, url, title in promo_targets:
        if slug not in used_redirect_slugs:
            _write_redirect_page(slug, url, title)
            used_redirect_slugs.add(slug)

    # /markets/ directory page
    markets_dir = ROOT / "markets"
    markets_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_text(markets_dir / "index.html", build_markets_page("../", catalog["counts"], page_shell))
    atomic_write_text(ROOT / "markets.html", build_markets_page("", catalog["counts"], page_shell))

    # Remove only stale /p/ and /go/ directories after atomic replacement is finished
    _prune_stale_subdirs(p_root, valid_p_ids)
    _prune_stale_subdirs(go_root, used_redirect_slugs)

    # Machine-readable links JSON
    atomic_write_text(
        ROOT / "data" / "links.json",
        json.dumps(
            {
                "updatedAt": catalog.get("updatedAt"),
                "domain": DOMAIN,
                "counts": {
                    "products": len(link_records),
                    "redirectUrls": len(used_redirect_slugs),
                },
                "promoRedirects": [f"{DOMAIN}/go/{s}/" for s, _, _ in promo_targets],
                "products": link_records,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
    )

    # Full XML Sitemap with Image Extensions
    sm_rows_list: list[str] = []
    for loc, prio, freq, imgs in sitemap_entries:
        img_xml = "".join(
            f"<image:image><image:loc>{html.escape(il)}</image:loc><image:title>{html.escape(it)}</image:title></image:image>"
            for il, it in imgs
        )
        sm_rows_list.append(
            f"  <url><loc>{html.escape(loc)}</loc><lastmod>{html.escape(lastmod_day)}</lastmod><changefreq>{freq}</changefreq><priority>{prio}</priority>{img_xml}</url>"
        )
    sm_rows = "\n".join(sm_rows_list)
    atomic_write_text(
        ROOT / "sitemap.xml",
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
        f"{sm_rows}\n</urlset>\n",
    )

    # Google Merchant Center / Shopping RSS 2.0 XML Product Feed for stocked physical hardware
    def _feed_img(rel_path: str) -> str:
        jpg_cand = ROOT / "assets" / "prints-jpg" / f"{Path(rel_path).stem}.jpg"
        if jpg_cand.exists():
            return f"{DOMAIN}/assets/prints-jpg/{jpg_cand.name}"
        return f"{DOMAIN}/{rel_path}"

    def _color_label(fil: str, fkey: str) -> str:
        if fkey == "white_pla" or "white" in fil.lower():
            return "Matte White"
        if fkey == "pa612_cf" or "612" in fil:
            return "Matte Charcoal Black"
        return "Matte Black"

    feed_items_xml: list[str] = []
    for item in catalog.get("prints", []):
        if item.get("isDigital") or not item.get("stripeUrl"):
            continue
        sku = str(item.get("sku") or "").strip()
        price_val = float(item.get("priceUsd") or 0)
        if not sku or sku == "SHIP-PRIORITY-XMAS" or price_val <= 0:
            continue
        gal = item.get("gallery") or ([item["image"]] if item.get("image") else [])
        if not gal:
            continue
        main_img = _feed_img(gal[0])
        add_imgs = "".join(
            f"<g:additional_image_link>{html.escape(_feed_img(g))}</g:additional_image_link>"
            for g in gal[1:5]
        )
        fil = str(item.get("filament") or "PLA")
        fkey = str(item.get("filamentKey") or "")
        fam = str(item.get("designFamily") or "").strip()
        fam_tag = f"<g:item_group_id>{html.escape(fam)}</g:item_group_id>" if fam else ""
        grams = item.get("grams")
        weight_tag = f"<g:shipping_weight>{float(grams):.1f} g</g:shipping_weight>" if grams and float(grams) > 0 else ""
        avail = "preorder" if item.get("status") == "phase2_upcoming" else "in_stock"
        desc_clean = html.escape(" ".join(str(item.get("description") or item["title"]).split())[:4500])
        cat_clean = html.escape(str(item.get("category") or "Hardware"))
        feed_items_xml.append(
            "    <item>\n"
            f"      <g:id>{html.escape(sku)}</g:id>\n"
            f"      <title>{html.escape(str(item['title'])[:150])}</title>\n"
            f"      <g:title>{html.escape(str(item['title'])[:150])}</g:title>\n"
            f"      <description>{desc_clean}</description>\n"
            f"      <g:description>{desc_clean}</g:description>\n"
            f"      <link>{DOMAIN}/p/{html.escape(item['id'])}/</link>\n"
            f"      <g:link>{DOMAIN}/p/{html.escape(item['id'])}/</g:link>\n"
            f"      <g:image_link>{html.escape(main_img)}</g:image_link>\n"
            f"      {add_imgs}\n"
            "      <g:condition>new</g:condition>\n"
            f"      <g:availability>{avail}</g:availability>\n"
            f"      <g:price>{price_val:.2f} USD</g:price>\n"
            "      <g:brand>Man Of Tech LLC</g:brand>\n"
            f"      <g:mpn>{html.escape(sku)}</g:mpn>\n"
            "      <g:identifier_exists>false</g:identifier_exists>\n"
            "      <g:google_product_category>Home &amp; Garden &gt; Decor</g:google_product_category>\n"
            f"      <g:product_type>{cat_clean}</g:product_type>\n"
            f"      <g:material>{html.escape(fil)}</g:material>\n"
            f"      <g:color>{html.escape(_color_label(fil, fkey))}</g:color>\n"
            f"      {fam_tag}{weight_tag}\n"
            "      <g:shipping><g:country>US</g:country><g:service>Standard US Shipping</g:service><g:price>0.00 USD</g:price></g:shipping>\n"
            "    </item>"
        )

    merchant_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:g="http://base.google.com/ns/1.0">\n'
        "  <channel>\n"
        "    <title>Man Of Tech LLC — ForgeLayer Studio Product Feed</title>\n"
        f"    <link>{DOMAIN}/</link>\n"
        "    <description>Official Google Merchant Center product feed for in-stock ForgeLayer Studio 3D printed hardware and gift bundles from Man Of Tech LLC (code XMAS20 for 20% off).</description>\n"
        + "\n".join(feed_items_xml)
        + "\n  </channel>\n</rss>\n"
    )
    atomic_write_text(ROOT / "merchant-feed.xml", merchant_xml)
    print(f"Generated {len(link_records)} product pages (/p/), {len(used_redirect_slugs)} redirects (/go/), /markets/, data/links.json, and {len(feed_items_xml)} Google Shopping feed items (merchant-feed.xml)")
