import {
  formatPrice,
  initLocaleControls,
  initResponsiveNavbar,
  localizeProductUrl,
} from "./i18n.js?v=3";
import { createSlideGallery, createVisualGrid } from "./gallery.js?v=3";
import { initGlobalLinkTracking, trackEvent, trackViewItem } from "./analytics.js?v=4";

export function initProductPage(productId, rootPrefix = "../../") {
  initResponsiveNavbar();

  let stateLocale = { lang: "en", country: "US" };
  let itemData = null;

  const updateLocalizedView = (loc) => {
    stateLocale = loc;
    if (!itemData) return;
    const priceBox = document.getElementById("product-price-box");
    if (priceBox) {
      if (itemData.priceLabel) {
        priceBox.textContent = itemData.priceLabel;
      } else {
        const fmt = formatPrice(itemData.priceUsd, loc.country, loc.lang);
        priceBox.textContent = fmt.estimate ? `${fmt.primary} (${fmt.estimate})` : fmt.primary;
      }
    }
    document.querySelectorAll("[data-market-link]").forEach((a) => {
      const baseHref = a.getAttribute("data-base-url") || a.getAttribute("href") || "";
      const asin = a.getAttribute("data-asin") || "";
      const playPkg = a.getAttribute("data-play") || "";
      const mockItem = {
        ...itemData,
        url: baseHref,
        asin: asin || undefined,
        playPackage: playPkg || undefined,
      };
      a.setAttribute("href", localizeProductUrl(mockItem, loc.lang, loc.country));
    });
  };

  stateLocale = initLocaleControls(updateLocalizedView);

  const dataScript = document.getElementById("product-json-data");
  if (dataScript) {
    try {
      itemData = JSON.parse(dataScript.textContent);
    } catch { /* ignore */ }
  }

  const RAW_CATALOG_URL = "https://raw.githubusercontent.com/laynef/manoftechllc/main/data/catalog.json";
  let currentUpdatedMs = Date.parse(itemData?.catalogUpdatedAt || "") || 0;
  let lastSnapshotJson = itemData ? JSON.stringify({
    priceUsd: itemData.priceUsd,
    priceLabel: itemData.priceLabel,
    stripeUrl: itemData.stripeUrl,
    links: itemData.links,
    gallery: itemData.gallery,
  }) : "";
  let galleryCtrl = null;
  let lastLiveCheck = 0;

  const renderGalleryAndAssets = () => {
    const galleryMount = document.getElementById("product-gallery-mount");
    const allAssetsMount = document.getElementById("product-all-assets-mount");
    if (!itemData || !galleryMount) return;
    const dlLink = document.getElementById("download-current-asset");
    galleryCtrl = createSlideGallery(itemData, {
      rootPrefix,
      large: true,
      onSlideChange: (src) => {
        if (dlLink) dlLink.href = src;
      },
    });
    galleryMount.replaceChildren(galleryCtrl.element);
    if (dlLink) dlLink.href = galleryCtrl.currentSrc();

    if (allAssetsMount) {
      const gridEl = createVisualGrid(itemData, galleryCtrl.slides, {
        rootPrefix,
        headingTag: "h2",
        onSelectSlide: (idx) => {
          galleryCtrl.setSlide(idx);
          galleryMount.scrollIntoView({ behavior: "smooth", block: "nearest" });
        },
      });
      allAssetsMount.replaceChildren(gridEl);
    }
  };

  renderGalleryAndAssets();

  document.addEventListener("keydown", (e) => {
    if (!galleryCtrl || (e.target && ["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName))) return;
    if (e.key === "ArrowLeft") galleryCtrl.step(-1);
    else if (e.key === "ArrowRight") galleryCtrl.step(1);
  });

  const pollLiveProduct = async () => {
    lastLiveCheck = Date.now();
    const fetchJson = async (url) => {
      try {
        const res = await fetch(url, { cache: "no-store", priority: "low" });
        return res.ok ? await res.json() : null;
      } catch {
        return null;
      }
    };
    const bust = Math.floor(lastLiveCheck / 60000);
    const [rawCat, localCat] = await Promise.all([
      fetchJson(`${RAW_CATALOG_URL}?t=${bust}`),
      fetchJson(`${rootPrefix}data/catalog.json?t=${bust}`),
    ]);
    const cat = [rawCat, localCat]
      .filter((c) => c && Array.isArray(c.prints))
      .sort((a, b) => (Date.parse(b.updatedAt || "") || 0) - (Date.parse(a.updatedAt || "") || 0))[0];
    if (!cat) return;
    const candidateMs = Date.parse(cat.updatedAt || "") || 0;
    if (currentUpdatedMs && candidateMs && candidateMs <= currentUpdatedMs) return;
    const pool = [...(cat.software || []), ...(cat.books || []), ...(cat.prints || [])];
    const fresh = pool.find((x) => x.id === productId);
    if (!fresh) return;
    if (candidateMs > currentUpdatedMs) currentUpdatedMs = candidateMs;
    const nextSnap = JSON.stringify({
      priceUsd: fresh.priceUsd,
      priceLabel: fresh.priceLabel,
      stripeUrl: fresh.stripeUrl,
      links: fresh.links,
      gallery: fresh.gallery,
    });
    if (nextSnap !== lastSnapshotJson) {
      lastSnapshotJson = nextSnap;
      itemData = fresh;
      updateLocalizedView(stateLocale);
      renderGalleryAndAssets();
    }
  };

  void pollLiveProduct();
  window.setInterval(() => {
    if (document.visibilityState === "visible") void pollLiveProduct();
  }, 60 * 1000);
  const onResume = () => {
    if (document.visibilityState === "visible" && Date.now() - lastLiveCheck > 20000) {
      void pollLiveProduct();
    }
  };
  document.addEventListener("visibilitychange", onResume);
  window.addEventListener("focus", onResume);

  const legacyCopy = (text) => {
    const prevFocus = document.activeElement;
    const field = Object.assign(document.createElement("textarea"), { value: text });
    field.setAttribute("readonly", "");
    field.style.cssText = "position:fixed;inset-block-start:0;opacity:0";
    document.body.append(field);
    field.select();
    try {
      return document.execCommand("copy");
    } finally {
      field.remove();
      prevFocus?.focus?.({ preventScroll: true });
    }
  };

  let lastStatusMsg = "";
  let shareTimer = null;
  const reportCopy = (btn, statusEl, ok, okLabel = "Copied") => {
    window.clearTimeout(shareTimer);
    btn.removeAttribute("data-copied");
    btn.removeAttribute("data-failed");
    let msg = ok ? okLabel : "Copy failed";
    if (msg === lastStatusMsg) msg += "\u00A0";
    lastStatusMsg = msg;
    if (statusEl) statusEl.textContent = "";
    void btn.offsetWidth;
    btn.setAttribute(ok ? "data-copied" : "data-failed", "");
    if (statusEl) {
      requestAnimationFrame(() => { statusEl.textContent = msg; });
    }
    shareTimer = window.setTimeout(() => {
      btn.removeAttribute("data-copied");
      btn.removeAttribute("data-failed");
      if (statusEl) statusEl.textContent = "";
    }, 2200);
  };

  const shareBtn = document.getElementById("share-product-btn");
  const shareStatus = document.getElementById("share-product-status");
  if (shareBtn) {
    shareBtn.addEventListener("click", async () => {
      const targetUrl = shareBtn.getAttribute("data-share-url") || window.location.href;
      const shareTitle = shareBtn.getAttribute("data-share-title") || document.title;
      try {
        if (navigator.share && window.matchMedia?.("(pointer: coarse)")?.matches) {
          await navigator.share({ title: shareTitle, url: targetUrl });
          reportCopy(shareBtn, shareStatus, true, "Shared");
          trackEvent("share", { method: "web_share", content_type: "product", item_id: itemData?.sku || itemData?.id || productId });
          return;
        }
        await navigator.clipboard.writeText(targetUrl);
        reportCopy(shareBtn, shareStatus, true, "Link copied");
        trackEvent("share", { method: "clipboard", content_type: "product", item_id: itemData?.sku || itemData?.id || productId });
      } catch {
        const fallbackOk = legacyCopy(targetUrl);
        reportCopy(shareBtn, shareStatus, fallbackOk, "Link copied");
      }
    });
  }

  document.querySelectorAll("[data-copy-url]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const target = btn.getAttribute("data-copy-url") || "";
      if (!target) return;
      const orig = btn.textContent;
      try {
        await navigator.clipboard.writeText(target);
        btn.textContent = "Copied!";
        trackEvent("copy_market_url", { target_url: target, item_id: itemData?.sku || itemData?.id || productId });
        setTimeout(() => { btn.textContent = orig; }, 1600);
      } catch {
        if (legacyCopy(target)) {
          btn.textContent = "Copied!";
          setTimeout(() => { btn.textContent = orig; }, 1600);
        }
      }
    });
  });

  if (itemData) {
    updateLocalizedView(stateLocale);
    trackViewItem(itemData);
  }

  const CART_STORAGE_KEY = "mot_cart_v1";
  const readCart = () => {
    try {
      const raw = JSON.parse(localStorage.getItem(CART_STORAGE_KEY) || "{}");
      return raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {};
    } catch {
      return {};
    }
  };
  const writeCart = (cart) => {
    try {
      localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(cart));
    } catch { /* ignore */ }
  };
  const syncPdpCartCount = () => {
    const countEl = document.getElementById("pdp-cart-count");
    if (!countEl) return;
    const total = Object.values(readCart()).reduce((a, b) => a + (Math.max(0, Math.floor(Number(b) || 0))), 0);
    countEl.textContent = String(total);
  };
  syncPdpCartCount();
  window.addEventListener("storage", (e) => {
    if (e.key === CART_STORAGE_KEY) syncPdpCartCount();
  });

  const pdpCartBtn = document.getElementById("pdp-add-cart-btn");
  if (pdpCartBtn) {
    let resetTimer = null;
    pdpCartBtn.addEventListener("click", () => {
      const sku = pdpCartBtn.getAttribute("data-sku") || itemData?.sku;
      if (!sku) return;
      const cart = readCart();
      cart[sku] = (Math.floor(Number(cart[sku]) || 0)) + 1;
      writeCart(cart);
      const total = Object.values(cart).reduce((a, b) => a + (Math.max(0, Math.floor(Number(b) || 0))), 0);
      pdpCartBtn.textContent = `Added! (${total} in Cart)`;
      trackEvent("add_to_cart", {
        currency: "USD",
        value: Number(itemData?.priceUsd || 0),
        items: [{
          item_id: sku,
          item_name: itemData?.title || pdpCartBtn.getAttribute("data-product-title") || sku,
          item_category: itemData?.category || "3D Printed Hardware",
          price: Number(itemData?.priceUsd || 0),
          quantity: 1,
        }],
      });
      window.clearTimeout(resetTimer);
      resetTimer = window.setTimeout(() => {
        pdpCartBtn.replaceChildren(
          document.createTextNode("Add to Order Cart ("),
          Object.assign(document.createElement("span"), { id: "pdp-cart-count", textContent: String(total) }),
          document.createTextNode(")"),
        );
      }, 1800);
    });
  }

  initGlobalLinkTracking(() => itemData);
}
