/**
 * Google Analytics 4 (GA4) storefront & e-commerce event helpers for manoftechllc.com.
 * Uses beacon transport on outbound checkouts and redirects so hits survive navigation.
 */

export const GA_MEASUREMENT_ID = "G-W7C7J6R4MB";

const EXTERNAL_MARKET_PATTERN =
  /buy\.stripe\.com|payhip\.com|gumroad\.com|amazon\.|books2read\.com|draft2digital\.com|archive\.org|distrokid\.com|open\.spotify\.com|music\.apple\.com|soundcloud\.com|youtube\.com|youtu\.be|drive\.google\.com|ko-fi\.com|lulu\.com|ingramspark\.com|etsy\.com|ebay\.com|squarespace\.com|shopify\.com|tiktok\.com|cults3d\.com|play\.google\.com|apps\.apple\.com|apps\.microsoft\.com|github\.com|npmjs\.com|pypi\.org|chromewebstore\.google\.com/i;

export function trackViewCart(items, valueUsd = 0) {
  if (!Array.isArray(items) || !items.length) return;
  const gaItems = items.map((entry) => {
    const qty = Math.max(1, Number(entry.qty || entry.quantity || 1));
    return toGaItem(entry.item || entry, qty);
  });
  trackEvent("view_cart", {
    currency: "USD",
    value: Number((Number(valueUsd) || 0).toFixed(2)),
    items: gaItems,
  });
}

export function trackRemoveFromCart(item, qty = 1) {
  if (!item) return;
  const count = Math.max(1, Number(qty) || 1);
  const gaItem = toGaItem(item, count);
  trackEvent("remove_from_cart", {
    currency: "USD",
    value: Number(((gaItem.price || 0) * count).toFixed(2)),
    items: [gaItem],
  });
}

/**
 * Safely emit a Google Analytics 4 event if gtag is loaded on the page.
 * @param {string} name
 * @param {Record<string, unknown>} [params]
 */
export function trackEvent(name, params = {}) {
  if (typeof window === "undefined" || typeof window.gtag !== "function") return;
  try {
    window.gtag("event", name, {
      transport_type: "beacon",
      ...params,
    });
  } catch {
    /* ignore blocked analytics */
  }
}

/**
 * Convert a catalog item record into a canonical GA4 e-commerce item object.
 * @param {Record<string, unknown> | null | undefined} item
 * @param {number} [quantity=1]
 */
export function toGaItem(item, quantity = 1) {
  if (!item || typeof item !== "object") return null;
  const price = Number(item.priceUsd ?? item.price ?? 0) || 0;
  return {
    item_id: String(item.sku || item.id || ""),
    item_name: String(item.title || item.id || ""),
    item_brand: "Man Of Tech LLC",
    item_category: String(item.division || ""),
    item_category2: String(item.category || ""),
    price: Number(price.toFixed(2)),
    quantity,
  };
}

/**
 * Record a GA4 view_item event for a product detail view or quick-view modal.
 * @param {Record<string, unknown> | null | undefined} item
 */
export function trackViewItem(item) {
  const gaItem = toGaItem(item);
  if (!gaItem) return;
  trackEvent("view_item", {
    currency: "USD",
    value: gaItem.price,
    items: [gaItem],
  });
}

/**
 * Record a GA4 select_item event when opening a product page or gallery view.
 * @param {Record<string, unknown> | null | undefined} item
 * @param {string} [listName="Catalog"]
 */
export function trackSelectItem(item, listName = "Catalog") {
  const gaItem = toGaItem(item);
  if (!gaItem) return;
  trackEvent("select_item", {
    item_list_name: listName,
    items: [gaItem],
  });
}

/**
 * Record a GA4 add_to_cart event for 3D print cart / inquiry selections.
 * @param {Record<string, unknown> | null | undefined} item
 * @param {number} [quantity=1]
 */
export function trackAddToCart(item, quantity = 1) {
  const gaItem = toGaItem(item, quantity);
  if (!gaItem) return;
  trackEvent("add_to_cart", {
    currency: "USD",
    value: Number((gaItem.price * quantity).toFixed(2)),
    items: [gaItem],
  });
}

/**
 * Record a GA4 begin_checkout event when clicking an external store/checkout channel.
 * @param {Record<string, unknown> | null | undefined} item
 * @param {string} [channel=""]
 * @param {string} [destinationUrl=""]
 */
export function trackBeginCheckout(item, channel = "", destinationUrl = "") {
  const gaItem = toGaItem(item);
  trackEvent("begin_checkout", {
    currency: "USD",
    value: gaItem ? gaItem.price : 0,
    channel: channel || undefined,
    destination_url: destinationUrl || undefined,
    items: gaItem ? [gaItem] : undefined,
  });
}

/**
 * Emit a debounced GA4 search event when the user enters a query string.
 * @param {string} query
 * @param {number} resultCount
 * @param {string} [scope="catalog"]
 */
export function trackSearch(query, resultCount, scope = "catalog") {
  const term = String(query || "").trim();
  if (term.length < 2) return;
  trackEvent("view_search_results", {
    search_term: term.slice(0, 100),
    result_count: resultCount,
    search_scope: scope,
  });
}

/**
 * Attach one delegated click listener to track outbound checkout, /go/, and /p/ clicks.
 * Prevents duplicate per-button listeners across dynamically re-rendered cards.
 * @param {(anchor: HTMLAnchorElement) => Record<string, unknown> | null | undefined} resolveItem
 */
export function initGlobalLinkTracking(resolveItem) {
  if (typeof document === "undefined" || document.documentElement.dataset.gaLinksBound === "1") return;
  document.documentElement.dataset.gaLinksBound = "1";

  document.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof Element)) return;
    const anchor = target.closest("a[href]");
    if (!(anchor instanceof HTMLAnchorElement)) return;

    const href = anchor.getAttribute("href") || "";
    const absHref = anchor.href || href;
    const label = (anchor.getAttribute("aria-label") || anchor.textContent || "").trim().slice(0, 120);
    const item = typeof resolveItem === "function" ? resolveItem(anchor) : null;

    if (EXTERNAL_MARKET_PATTERN.test(absHref) || anchor.hasAttribute("data-market-link")) {
      trackBeginCheckout(item, label, absHref);
      return;
    }

    if (anchor.classList.contains("market-pill-go") || /\/go\/[^/]+/.test(absHref)) {
      trackEvent("select_redirect", {
        item_id: item ? String(item.sku || item.id || "") : "",
        item_name: item ? String(item.title || "") : label,
        redirect_url: absHref,
      });
      return;
    }

    if (anchor.classList.contains("market-pill-detail") || anchor.classList.contains("card-title-link") || /\/p\/[^/]+/.test(absHref)) {
      trackSelectItem(item, "Storefront Links");
    }
  });
}
