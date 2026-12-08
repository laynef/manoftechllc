import {
  formatPrice,
  initLocaleControls,
  initResponsiveNavbar,
  localizeProductUrl,
} from "./i18n.js";
import { createSlideGallery, createVisualGrid } from "./gallery.js";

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

  const galleryMount = document.getElementById("product-gallery-mount");
  const allAssetsMount = document.getElementById("product-all-assets-mount");
  if (itemData && galleryMount) {
    const dlLink = document.getElementById("download-current-asset");
    const ctrl = createSlideGallery(itemData, {
      rootPrefix,
      large: true,
      onSlideChange: (src) => {
        if (dlLink) dlLink.href = src;
      },
    });
    galleryMount.replaceChildren(ctrl.element);
    if (dlLink) dlLink.href = ctrl.currentSrc();

    document.addEventListener("keydown", (e) => {
      if (e.target && ["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName)) return;
      if (e.key === "ArrowLeft") ctrl.step(-1);
      else if (e.key === "ArrowRight") ctrl.step(1);
    });

    if (allAssetsMount) {
      const gridEl = createVisualGrid(itemData, ctrl.slides, {
        rootPrefix,
        headingTag: "h2",
        onSelectSlide: (idx) => {
          ctrl.setSlide(idx);
          galleryMount.scrollIntoView({ behavior: "smooth", block: "nearest" });
        },
      });
      allAssetsMount.replaceChildren(gridEl);
    }
  }

  document.querySelectorAll("[data-copy-url]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const target = btn.getAttribute("data-copy-url") || "";
      if (!target) return;
      const orig = btn.textContent;
      try {
        await navigator.clipboard.writeText(target);
        btn.textContent = "Copied!";
        setTimeout(() => { btn.textContent = orig; }, 1600);
      } catch {
        window.prompt("Copy URL:", target);
      }
    });
  });

  if (itemData) updateLocalizedView(stateLocale);
}
