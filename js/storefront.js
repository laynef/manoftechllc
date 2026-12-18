import {
  formatPrice,
  getCountryName,
  initLocaleControls,
  initResponsiveNavbar,
  localizeProductUrl,
  t,
} from "./i18n.js?v=3";
import { createSlideGallery, createVisualGrid, resolveGallery } from "./gallery.js?v=3";
import {
  initGlobalLinkTracking,
  trackAddToCart,
  trackBeginCheckout,
  trackEvent,
  trackRemoveFromCart,
  trackViewCart,
  trackSearch,
  trackViewItem,
} from "./analytics.js?v=5";

const PAGE_SIZE = 36;
const PRODUCT_LANG_NAMES = {
  multi: "Multilingual / Global",
  en: "English (US / Global)",
  "en-GB": "English (UK / Commonwealth)",
  es: "Español (Spanish)",
  "pt-BR": "Português (Brasil)",
  "pt-PT": "Português (Portugal)",
  de: "Deutsch (German)",
  fr: "Français (French)",
  it: "Italiano (Italian)",
  ar: "العربية (Arabic)",
  ja: "日本語 (Japanese)",
  ko: "한국어 (Korean)",
  "zh-Hans": "简体中文 (Chinese Simplified)",
  "zh-Hant": "繁體中文 (Chinese Traditional)",
  hi: "हिन्दी (Hindi)",
  bn: "বাংলা (Bengali)",
  ta: "தமிழ் (Tamil)",
  th: "ไทย (Thai)",
  ur: "اردو (Urdu)",
  vi: "Tiếng Việt (Vietnamese)",
  ru: "Русский (Russian)",
  pl: "Polski (Polish)",
  cs: "Čeština (Czech)",
  nl: "Nederlands (Dutch)",
  sv: "Svenska (Swedish)",
  tl: "Tagalog",
  sw: "Kiswahili",
  af: "Afrikaans",
  ak: "Akan (Asante Twi)",
  am: "Amharic",
  el: "Ελληνικά (Greek)",
  fa: "فارسی (Persian)",
  ha: "Hausa",
  haw: "ʻŌlelo Hawaiʻi (Hawaiian)",
  he: "עברית (Hebrew)",
  hu: "Magyar (Hungarian)",
  id: "Bahasa Indonesia",
  ig: "Igbo",
  ms: "Bahasa Melayu",
  nb: "Norsk Bokmål",
  ro: "Română (Romanian)",
  sr: "Српски (Serbian)",
  tr: "Türkçe (Turkish)",
  uk: "Українська (Ukrainian)",
  yo: "Yorùbá",
  zu: "isiZulu",
};
const CART_STORAGE_KEY = "mot_cart_v1";
const LIVE_CACHE_KEY = "mot_live_feed_v3";
try {
  localStorage.removeItem("mot_live_feed_v1");
  localStorage.removeItem("mot_live_feed_v2");
} catch { /* ignore */ }
const LIVE_CACHE_TTL_MS = 60 * 1000;
const LIVE_POLL_INTERVAL_MS = 60 * 1000;
const LAUNCH_CUTOFF_ISO = "2026-12-08T00:00:00Z";
const RAW_CATALOG_URL = "https://raw.githubusercontent.com/laynef/manoftechllc/main/data/catalog.json";

function normalizeGhSlug(url) {
  if (!url || !url.includes("github.com/")) return "";
  try {
    const parts = new URL(url).pathname.replace(/^\/+|\/+$/g, "").split("/");
    return parts.length >= 2 ? `${parts[0].toLowerCase()}/${parts[1].toLowerCase()}` : "";
  } catch {
    return "";
  }
}

export async function initStorefront(rootPrefix = "") {
  initResponsiveNavbar();

  const state = {
    catalog: null,
    division: "all",
    giftFilter: "all",
    materialFilter: "all",
    category: "",
    prodLang: "",
    query: "",
    prioritizeLocale: true,
    shownLimit: PAGE_SIZE,
    cart: {},
    selectedVariants: new Map(),
    locale: { lang: "en", country: "US" },
  };

  const loadCart = () => {
    try {
      const raw = JSON.parse(localStorage.getItem(CART_STORAGE_KEY) || "{}");
      if (!raw || typeof raw !== "object" || Array.isArray(raw)) return {};
      const clean = {};
      for (const [sku, qty] of Object.entries(raw)) {
        const n = Math.floor(Number(qty));
        if (sku && Number.isFinite(n) && n > 0) clean[sku] = n;
      }
      return clean;
    } catch {
      return {};
    }
  };

  state.cart = loadCart();

  const grid = document.getElementById("catalog-grid");
  const resultCount = document.getElementById("result-count");
  const catSelect = document.getElementById("category-filter");
  const prodLangSelect = document.getElementById("product-language-filter");
  const searchInput = document.getElementById("catalog-search");
  const priorityToggle = document.getElementById("prioritize-locale");
  const loadMoreBtn = document.getElementById("load-more-btn");
  const cartBtn = document.getElementById("open-cart-btn");
  const cartCount = document.getElementById("cart-count");
  const cartDialog = document.getElementById("cart-dialog");
  const detailDialog = document.getElementById("detail-dialog");
  const tabs = Array.from(document.querySelectorAll('[role="tab"]'));

  const syncLocaleState = (loc) => {
    state.locale = loc;
    const countryInput = document.getElementById("order-country");
    if (countryInput && !countryInput.dataset.userEdited) {
      countryInput.value = getCountryName(loc.country, loc.lang);
    }
    if (state.catalog) renderCatalog();
  };

  state.locale = initLocaleControls(syncLocaleState);

  const getSeasonalPromo = () => {
    const now = Date.now();
    const jan2027 = Date.parse("2027-01-01T08:00:00Z");
    const postDec17 = Date.parse("2026-12-18T08:00:00Z");
    if (now >= jan2027) {
      return {
        code: "SAVE15",
        buttonLabel: "Copy Code: SAVE15 (15% Off)",
        titleHtml: "Man Of Tech Storefront Sale · Use Code <code>SAVE15</code> (or <code>NEWYEAR15</code>) for 15% OFF",
        copyHtml: "Save 15% sitewide on physical 3D-printed hardware, Gift Bundles &amp; Digital STL Packs (Apple Pay, Klarna, Afterpay, Affirm, Cash App &amp; Cards) with Free Standard US Shipping and instant 24/7 digital delivery.",
        bundlePrefix: "Value Bundle",
      };
    }
    if (now >= postDec17) {
      return {
        code: "XMAS20",
        buttonLabel: "Copy Code: XMAS20 (20% Off)",
        titleHtml: "Instant Holiday Downloads · Use Code <code>XMAS20</code> for 20% OFF Through Dec 31",
        copyHtml: "Download Digital STL Packs (up to 68 models), Books &amp; AI tools instantly 24/7 through Christmas &amp; New Year&rsquo;s! Physical 3D prints ship next production batch with Free US Shipping or $9.95 Priority Rush. Year-round 15% off with <code>SAVE15</code>.",
        bundlePrefix: "Gift Bundle",
      };
    }
    return {
      code: "XMAS20",
      buttonLabel: "Copy Code: XMAS20 (20% Off)",
      titleHtml: "Christmas 2026 Sale · Use Code <code>XMAS20</code> for 20% OFF + Free US Shipping",
      copyHtml: "Order physical 3D-printed gifts &amp; Holiday Bundles by Dec 17 with Free Standard US Shipping or optional $9.95 Priority Christmas Rush (Apple Pay, Klarna, Afterpay, Affirm, Cash App &amp; Cards), or download STL Packs, Books &amp; AI tools 24/7 right through Christmas Day. Year-round 15% off with <code>SAVE15</code> or <code>NEWYEAR15</code>.",
      bundlePrefix: "Holiday Bundle",
    };
  };

  const syncSeasonalBanner = () => {
    const promo = getSeasonalPromo();
    const titleEl = document.getElementById("seasonal-bar-title");
    const copyEl = document.getElementById("seasonal-bar-copy");
    const copyBtn = document.getElementById("copy-xmas-code-btn");
    if (titleEl) titleEl.innerHTML = promo.titleHtml;
    if (copyEl) copyEl.innerHTML = promo.copyHtml;
    if (copyBtn) {
      copyBtn.setAttribute("data-promo", promo.code);
      if (!copyBtn.textContent.startsWith("Copied ")) {
        copyBtn.textContent = promo.buttonLabel;
      }
    }
  };

  const syncStatCounts = () => {
    if (!state.catalog) return;
    state.catalog.counts = {
      software: state.catalog.software.length,
      books: state.catalog.books.length,
      prints: state.catalog.prints.length,
      total: state.catalog.software.length + state.catalog.books.length + state.catalog.prints.length,
    };
    const sEl = document.getElementById("stat-software");
    const bEl = document.getElementById("stat-books");
    const pEl = document.getElementById("stat-prints");
    const stripeEl = document.getElementById("stripe-chip-count");
    const bundleEl = document.getElementById("bundle-chip-count");
    if (sEl) sEl.textContent = String(state.catalog.counts.software);
    if (bEl) bEl.textContent = String(state.catalog.counts.books);
    if (pEl) pEl.textContent = String(state.catalog.counts.prints);
    if (stripeEl) {
      const nStripe = state.catalog.prints.filter((x) => x.stripeUrl).length;
      if (nStripe > 0) stripeEl.textContent = String(nStripe);
    }
    if (bundleEl) {
      const nBundles = state.catalog.prints.filter((x) => x.isBundle).length;
      if (nBundles > 0) bundleEl.textContent = String(nBundles);
    }
    syncSeasonalBanner();
  };

  const updateSyncStatusText = (isoTime, isLive) => {
    const el = document.getElementById("live-sync-status");
    if (!el) return;
    if (!isoTime) return;
    try {
      const formatted = new Intl.DateTimeFormat(state.locale.lang, {
        dateStyle: "medium",
        timeStyle: "short",
      }).format(new Date(isoTime));
      el.textContent = `${isLive ? "Live APIs & CDN synced" : "Catalog synced"}: ${formatted}`;
    } catch {
      el.textContent = `Catalog synced: ${isoTime}`;
    }
  };

  const applyLiveFeed = (feed) => {
    if (!state.catalog || !feed) return false;
    let changed = false;
    const software = state.catalog.software;

    const lk = software.find((x) => x.id === "soft-localkeep-ai");
    if (lk && Array.isArray(lk.links)) {
      if (feed.releaseTag) {
        const ghLink = lk.links.find((l) => l.type === "github");
        const nextLabel = `Desktop Binaries (${feed.releaseTag})`;
        if (ghLink && ghLink.label !== nextLabel) {
          ghLink.label = nextLabel;
          if (feed.releaseUrl) ghLink.url = feed.releaseUrl;
          changed = true;
        }
      }
      if (feed.pypiVersion) {
        const pyLink = lk.links.find((l) => l.type === "pypi");
        const nextLabel = `CLI on PyPI (v${feed.pypiVersion})`;
        if (pyLink && pyLink.label !== nextLabel) {
          pyLink.label = nextLabel;
          changed = true;
        }
      }
      if (feed.appStoreUrl && !lk.links.some((l) => l.type === "appstore")) {
        lk.links.splice(1, 0, { label: "Apple App Store", url: feed.appStoreUrl, type: "appstore" });
        if (Array.isArray(lk.platforms) && !lk.platforms.includes("Apple App Store")) {
          lk.platforms.push("Apple App Store");
        }
        changed = true;
      }
    }

    if (Array.isArray(feed.npmPackages)) {
      const existingNpm = new Map();
      for (const item of software) {
        const urls = [item.url || "", ...((item.links || []).map((l) => l.url || ""))];
        for (const u of urls) {
          if (u.includes("npmjs.com/package/")) {
            existingNpm.set(decodeURIComponent(u.split("/package/")[1].replace(/\/$/, "")), item);
          }
        }
      }
      for (const pkg of feed.npmPackages) {
        if (!pkg.name || !pkg.version) continue;
        const found = existingNpm.get(pkg.name);
        const nextLabel = `Free · npm v${pkg.version}`;
        if (found) {
          if (found.priceLabel !== nextLabel) {
            found.priceLabel = nextLabel;
            changed = true;
          }
        } else if (pkg.name.startsWith("@lfaler/") || (pkg.date && pkg.date >= LAUNCH_CUTOFF_ISO)) {
          const links = [{ label: `npm (v${pkg.version})`, url: pkg.npmUrl, type: "npm" }];
          if (pkg.repoUrl) links.push({ label: "Source Repo", url: pkg.repoUrl, type: "github" });
          software.push({
            id: `npm-${pkg.name.replace(/^@/, "").replace(/\//g, "-")}`,
            division: "software",
            category: "Developer & Open-Source Tools",
            title: pkg.name,
            subtitle: pkg.description || `Published npm package v${pkg.version}`,
            description: pkg.description || `${pkg.name} published by Man Of Tech LLC on npm.`,
            priceUsd: 0,
            priceLabel: nextLabel,
            platforms: ["Node.js / npm"],
            language: "multi",
            status: "live",
            url: pkg.npmUrl,
            links,
          });
          changed = true;
        }
      }
    }

    if (Array.isArray(feed.githubRepos)) {
      const knownSlugs = new Set(["laynef/manoftechllc"]);
      for (const item of software) {
        for (const u of [item.url || "", ...((item.links || []).map((l) => l.url || ""))]) {
          const slug = normalizeGhSlug(u);
          if (slug) knownSlugs.add(slug);
        }
      }
      for (const r of feed.githubRepos) {
        if (!r.fullName || knownSlugs.has(r.fullName.toLowerCase())) continue;
        const links = [{ label: "GitHub Repo", url: r.htmlUrl, type: "github" }];
        if (r.homepage && r.homepage.startsWith("https://") && r.homepage !== r.htmlUrl) {
          links.unshift({ label: "Product Site", url: r.homepage, type: "web" });
        }
        software.push({
          id: `gh-${r.name.toLowerCase()}`,
          division: "software",
          category: r.name.toLowerCase().includes("localkeep") ? "AI & Developer Integrations" : "Developer & Open-Source Tools",
          title: r.name,
          subtitle: (r.description || "Open-source software by Man Of Tech LLC").slice(0, 90),
          description: r.description || `Public GitHub repository ${r.fullName} by Man Of Tech LLC.`,
          priceUsd: 0,
          priceLabel: "Free · GitHub",
          platforms: [r.language || "GitHub"],
          language: "multi",
          status: "live",
          url: links[0].url,
          links,
        });
        knownSlugs.add(r.fullName.toLowerCase());
        changed = true;
      }
    }

    return changed;
  };

  let pendingCatalog = null;
  let lastLiveFetchAt = 0;

  const isDialogOpen = () => Boolean(detailDialog?.open || cartDialog?.open);

  const commitCatalogUpdate = (nextCatalog) => {
    state.catalog = nextCatalog;
    syncStatCounts();
    populateFilters();
    renderCatalog();
  };

  if (typeof HTMLDialogElement !== "undefined" && !("closedBy" in HTMLDialogElement.prototype)) {
    const isOutside = (e, dlg) => {
      const r = dlg.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    for (const dlg of [detailDialog, cartDialog].filter(Boolean)) {
      let pressedOutside = false;
      dlg.addEventListener("pointerdown", (e) => { pressedOutside = isOutside(e, dlg); });
      dlg.addEventListener("pointerup", (e) => { if (pressedOutside && isOutside(e, dlg)) dlg.close(); });
    }
  }

  for (const dlg of [detailDialog, cartDialog].filter(Boolean)) {
    dlg.addEventListener("close", () => {
      if (pendingCatalog && !isDialogOpen()) {
        const queued = pendingCatalog;
        pendingCatalog = null;
        commitCatalogUpdate(queued);
      }
    });
  }

  const hydrateLiveSources = async (force = false) => {
    try {
      const cachedRaw = !force ? localStorage.getItem(LIVE_CACHE_KEY) : null;
      if (cachedRaw) {
        const cached = JSON.parse(cachedRaw);
        if (cached && Date.now() - cached.fetchedAt < LIVE_CACHE_TTL_MS) {
          if (applyLiveFeed(cached.feed)) {
            syncStatCounts();
            populateFilters();
            if (!isDialogOpen()) renderCatalog();
          }
          updateSyncStatusText(cached.fetchedAt, true);
          return;
        }
      }
    } catch { /* ignore storage errors */ }

    const safeJson = async (url) => {
      try {
        const r = await fetch(url, { cache: "no-store", priority: "low" });
        return r.ok ? await r.json() : null;
      } catch {
        return null;
      }
    };

    lastLiveFetchAt = Date.now();
    const bust = Math.floor(lastLiveFetchAt / 60000);
    const [rawCatalogRes, localFreshRes, pypiRes, itunesRes, npmRes] = await Promise.all([
      safeJson(`${RAW_CATALOG_URL}?t=${bust}`),
      safeJson(`${rootPrefix}data/catalog.json?t=${bust}`),
      safeJson("https://pypi.org/pypi/local-keep-ai-cli/json"),
      safeJson("https://itunes.apple.com/lookup?id=6766969757"),
      safeJson("https://registry.npmjs.org/-/v1/search?text=maintainer:lfaler&size=50"),
    ]);

    const freshestRemote = [rawCatalogRes, localFreshRes]
      .filter((c) => c?.updatedAt && c?.counts)
      .sort((a, b) => new Date(b.updatedAt) - new Date(a.updatedAt))[0];

    if (
      freshestRemote
      && state.catalog?.updatedAt
      && (
        new Date(freshestRemote.updatedAt) > new Date(state.catalog.updatedAt)
        || freshestRemote.counts?.total !== state.catalog.counts?.total
      )
    ) {
      if (isDialogOpen()) {
        pendingCatalog = freshestRemote;
      } else {
        commitCatalogUpdate(freshestRemote);
      }
    }

    const feed = {
      releaseTag: "",
      releaseUrl: "",
      pypiVersion: pypiRes?.info?.version || "",
      appStoreUrl: itunesRes?.results?.[0]?.trackViewUrl || "",
      npmPackages: Array.isArray(npmRes?.objects)
        ? npmRes.objects.map((o) => ({
            name: o.package?.name,
            version: o.package?.version,
            description: o.package?.description || "",
            date: o.package?.date || "",
            npmUrl: o.package?.links?.npm || `https://www.npmjs.com/package/${o.package?.name}`,
            repoUrl: o.package?.links?.repository || "",
          }))
        : [],
      githubRepos: [],
    };

    try {
      localStorage.setItem(LIVE_CACHE_KEY, JSON.stringify({ fetchedAt: Date.now(), feed }));
    } catch { /* ignore quota errors */ }

    if (applyLiveFeed(feed)) {
      syncStatCounts();
      populateFilters();
      if (!isDialogOpen()) renderCatalog();
    }
    updateSyncStatusText(Date.now(), true);
  };

  const loadCatalog = async () => {
    const bust = Math.floor(Date.now() / 60000);
    const res = await fetch(`${rootPrefix}data/catalog.json?t=${bust}`, { cache: "no-store" });
    if (!res.ok) throw new Error("Failed to load product catalog");
    state.catalog = await res.json();

    syncStatCounts();
    updateSyncStatusText(state.catalog.updatedAt, false);
    populateFilters();
    renderCatalog();
    void hydrateLiveSources(false);

    window.setInterval(() => {
      if (document.visibilityState === "visible") {
        void hydrateLiveSources(true);
      }
    }, LIVE_POLL_INTERVAL_MS);

    const refreshOnResume = () => {
      if (document.visibilityState === "visible" && Date.now() - lastLiveFetchAt > 20000) {
        void hydrateLiveSources(true);
      }
    };
    document.addEventListener("visibilitychange", refreshOnResume);
    window.addEventListener("focus", refreshOnResume);
  };

  const MAT_ORDER = { white_pla: 0, black_pla: 1, pa612_cf: 2 };
  const MAT_SHORT = { white_pla: "White PLA", black_pla: "Black PLA", pa612_cf: "Black PA 612 CF" };

  const inferFilamentKey = (item) => {
    if (!item) return "black_pla";
    if (item.filamentKey) return String(item.filamentKey);
    const sku = String(item.sku || "").toUpperCase();
    const fil = String(item.filament || "").toLowerCase();
    if (sku.startsWith("WHT-") || fil.includes("white")) return "white_pla";
    if (sku.startsWith("CF-") || fil.includes("pa 612") || fil.includes("carbon")) return "pa612_cf";
    if (sku.startsWith("CLR-") || fil.includes("clear")) return "clear_pla";
    return "black_pla";
  };

  let _cachedCatalogRef = null;
  let _familyMapCache = new Map();
  const getFamilyIndex = () => {
    if (_cachedCatalogRef === state.catalog) return _familyMapCache;
    _cachedCatalogRef = state.catalog;
    _familyMapCache = new Map();
    const prints = state.catalog?.prints || [];
    for (const p of prints) {
      if (p.isDigital || !p.designFamily) continue;
      if (inferFilamentKey(p) === "clear_pla") continue;
      const fam = String(p.designFamily);
      if (!_familyMapCache.has(fam)) _familyMapCache.set(fam, []);
      _familyMapCache.get(fam).push(p);
    }
    for (const arr of _familyMapCache.values()) {
      arr.sort((a, b) => (MAT_ORDER[inferFilamentKey(a)] ?? 9) - (MAT_ORDER[inferFilamentKey(b)] ?? 9));
    }
    return _familyMapCache;
  };

  const getFamilyVariants = (item) => {
    if (!item || !item.designFamily || item.isDigital) return [];
    return getFamilyIndex().get(String(item.designFamily)) || [];
  };

  const allItems = () => {
    if (!state.catalog) return [];
    return [
      ...state.catalog.software,
      ...state.catalog.books,
      ...(state.catalog.prints || []).filter((p) => inferFilamentKey(p) !== "clear_pla"),
    ];
  };

  const populateFilters = () => {
    const items = state.division === "all" ? allItems() : (state.catalog?.[state.division] || []);
    if (catSelect) {
      const current = state.category;
      catSelect.replaceChildren();
      const allOpt = document.createElement("option");
      allOpt.value = "";
      allOpt.textContent = t(state.locale.lang, "allCategories");
      catSelect.append(allOpt);
      [...new Set(items.map((x) => x.category))].sort().forEach((c) => {
        const opt = document.createElement("option");
        opt.value = c;
        opt.textContent = c;
        if (c === current) opt.selected = true;
        catSelect.append(opt);
      });
    }
    if (prodLangSelect) {
      const current = state.prodLang;
      prodLangSelect.replaceChildren();
      const allOpt = document.createElement("option");
      allOpt.value = "";
      allOpt.textContent = t(state.locale.lang, "languageFilterAll");
      prodLangSelect.append(allOpt);
      const presentLangs = [...new Set(items.map((x) => x.language || "multi"))];
      const priorityOrder = ["multi", "en", "en-GB", "es", "pt-BR", "pt-PT", "fr", "de", "it", "ar", "zh-Hans", "zh-Hant", "ja", "ko"];
      presentLangs.sort((a, b) => {
        const ia = priorityOrder.indexOf(a);
        const ib = priorityOrder.indexOf(b);
        if (ia !== -1 || ib !== -1) return (ia === -1 ? 999 : ia) - (ib === -1 ? 999 : ib);
        return (PRODUCT_LANG_NAMES[a] || a).localeCompare(PRODUCT_LANG_NAMES[b] || b);
      });
      for (const val of presentLangs) {
        const opt = document.createElement("option");
        opt.value = val;
        opt.textContent = PRODUCT_LANG_NAMES[val] || val;
        if (val === current) opt.selected = true;
        prodLangSelect.append(opt);
      }
    }
  };

  const matchScore = (item) => {
    const userLang = state.locale.lang;
    const baseUserLang = userLang.split("-")[0];
    const itemLang = item.language || "multi";
    const baseItemLang = itemLang.split("-")[0];

    let score = 0;
    if (itemLang === userLang) score += 100;
    else if (baseItemLang === baseUserLang) score += 80;
    else if (itemLang === "multi") score += 60;
    else if (userLang !== "en" && baseItemLang === "en") score += 20;

    if (item.division === "software" && item.id === "soft-localkeep-ai") score += 30;
    if (item.isBundle) score += 26;
    if (item.stripeUrl) score += 20;
    if (item.division === "prints" && item.availableNow) score += 10;
    if (Array.isArray(item.giftTags) && item.giftTags.includes("holiday-gift")) score += 6;
    return score;
  };

  const matchesUserLanguage = (item) => {
    const userLang = state.locale.lang;
    const baseUser = userLang.split("-")[0];
    const itemLang = item.language || "multi";
    if (itemLang === "multi") return true;
    return itemLang === userLang || itemLang.split("-")[0] === baseUser;
  };

  const filteredItems = () => {
    const q = state.query.trim().toLowerCase();
    const rawPool = state.division === "all" ? allItems() : [...(state.catalog?.[state.division] || [])];
    const pool = rawPool.filter((item) => !(item.division === "prints" && inferFilamentKey(item) === "clear_pla"));

    let list = pool.filter((item) => {
      if (state.materialFilter !== "all") {
        if (item.division !== "prints" || item.isDigital || item.sku === "SHIP-PRIORITY-XMAS") return false;
        if (inferFilamentKey(item) !== state.materialFilter) return false;
      }
      if (state.giftFilter !== "all") {
        const gtags = item.giftTags || [];
        if (state.giftFilter === "bundle" && !(item.isBundle || gtags.includes("bundle"))) return false;
        else if (state.giftFilter === "stripe-instant" && !item.stripeUrl) return false;
        else if (state.giftFilter === "under-20" && !(Number(item.priceUsd) > 0 && Number(item.priceUsd) <= 20)) return false;
        else if (state.giftFilter === "holiday-gift" && !gtags.includes("holiday-gift")) return false;
        else if (state.giftFilter === "instant-digital" && item.division === "prints" && !item.isDigital) return false;
      }
      if (state.category && item.category !== state.category) return false;
      if (state.prodLang && (item.language || "multi") !== state.prodLang) return false;
      if (q) {
        const hay = `${item.title} ${item.subtitle || ""} ${item.description || ""} ${item.category || ""} ${item.sku || ""} ${item.designFamily || ""} ${item.filament || ""} ${item.platform || ""} ${(item.platforms || []).join(" ")} ${(item.tags || []).join(" ")} ${item.languageLabel || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (state.prioritizeLocale) {
      list.sort((a, b) => matchScore(b) - matchScore(a));
    }

    // Group tri-material print families into a single clean card with interactive finish swatches
    if (state.materialFilter === "all") {
      const seenFam = new Set();
      const famIdx = getFamilyIndex();
      const grouped = [];
      for (const item of list) {
        if (item.division !== "prints" || item.isDigital || !item.designFamily) {
          grouped.push(item);
          continue;
        }
        const fam = String(item.designFamily);
        if (seenFam.has(fam)) continue;
        seenFam.add(fam);
        const variants = famIdx.get(fam) || [item];
        const savedId = state.selectedVariants.get(fam);
        let picked = (savedId && variants.find((v) => v.id === savedId)) || null;
        if (!picked && q) {
          picked = variants.find((v) => {
            const hay = `${v.sku || ""} ${v.filament || ""} ${v.title || ""}`.toLowerCase();
            return hay.includes(q);
          }) || item;
        }
        if (!picked) {
          picked = variants.find((v) => inferFilamentKey(v) === "white_pla") || variants[0] || item;
        }
        grouped.push(picked);
      }
      return grouped;
    }
    return list;
  };

  const openDetailModal = (item, startIndex = 0) => {
    if (!detailDialog) return;
    detailDialog.dataset.itemId = item.id || "";
    trackViewItem(item);
    const titleEl = document.getElementById("detail-title");
    const bodyEl = document.getElementById("detail-body");
    const actionsEl = document.getElementById("detail-actions");
    if (!titleEl || !bodyEl || !actionsEl) return;

    titleEl.textContent = item.title;
    bodyEl.replaceChildren();
    actionsEl.replaceChildren();

    const famVariants = getFamilyVariants(item);
    if (famVariants.length > 1) {
      const varBar = document.createElement("div");
      varBar.className = "variant-pills";
      varBar.setAttribute("aria-label", "Select Material & Color Finish");
      for (const v of famVariants) {
        const fk = inferFilamentKey(v);
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = v.id === item.id ? "btn btn-primary variant-pill" : "btn btn-secondary variant-pill";
        btn.setAttribute("aria-pressed", String(v.id === item.id));
        const dot = document.createElement("span");
        dot.className = `swatch-dot swatch-${fk}`;
        dot.setAttribute("aria-hidden", "true");
        const fmtV = formatPrice(v.priceUsd, state.locale.country, state.locale.lang);
        const txt = document.createElement("span");
        txt.textContent = `${MAT_SHORT[fk] || v.filament} · ${fmtV.primary}${fk === "white_pla" ? " (Loaded)" : ""}`;
        btn.append(dot, txt);
        btn.addEventListener("click", () => {
          if (item.designFamily) state.selectedVariants.set(String(item.designFamily), v.id);
          openDetailModal(v, 0);
        });
        varBar.append(btn);
      }
      bodyEl.append(varBar);
    }

    const downloadAssetLink = document.createElement("a");
    downloadAssetLink.className = "btn btn-secondary";
    downloadAssetLink.target = "_blank";
    downloadAssetLink.rel = "noopener noreferrer";
    downloadAssetLink.setAttribute("download", "");
    downloadAssetLink.textContent = "Open / Save Current Image";

    const galleryCtrl = createSlideGallery(item, {
      rootPrefix,
      fallbacks: state.catalog?.fallbackGalleries,
      large: true,
      startIndex,
      onSlideChange: (src) => {
        downloadAssetLink.href = src;
      },
    });
    galleryCtrl.element.style.marginBlockEnd = "1rem";
    bodyEl.append(galleryCtrl.element);
    downloadAssetLink.href = galleryCtrl.currentSrc();

    if (detailDialog._keyHandler) {
      detailDialog.removeEventListener("keydown", detailDialog._keyHandler);
    }
    detailDialog._keyHandler = (e) => {
      if (e.key === "ArrowLeft") galleryCtrl.step(-1);
      else if (e.key === "ArrowRight") galleryCtrl.step(1);
    };
    detailDialog.addEventListener("keydown", detailDialog._keyHandler);

    const pDesc = document.createElement("p");
    pDesc.textContent = item.description;
    bodyEl.append(pDesc);

    const metaList = document.createElement("dl");
    metaList.className = "contact-list";
    const addMeta = (k, v) => {
      if (!v) return;
      const dt = document.createElement("dt");
      dt.textContent = k;
      const dd = document.createElement("dd");
      dd.textContent = v;
      metaList.append(dt, dd);
    };

    const price = formatPrice(item.priceUsd, state.locale.country, state.locale.lang);
    addMeta("Price", price.estimate ? `${price.primary} (${price.estimate})` : price.primary);
    addMeta("Category", item.category);
    if (item.platform) addMeta("Platform", item.platform);
    if (item.platforms) addMeta("Platforms", item.platforms.join(", "));
    if (item.pricingTiers) addMeta("Subscription Tiers", item.pricingTiers.join(" · "));
    if (item.format) addMeta("Format", item.format);
    if (item.languageLabel) addMeta("Edition Language", item.languageLabel);
    if (item.sku) addMeta("SKU", item.sku);
    if (item.filament) addMeta("Material", item.filament);
    if (item.dims) addMeta("Dimensions", item.dims);
    if (item.bundleNote) addMeta("Bundle Option", item.bundleNote);
    addMeta("Detail Page", `https://manoftechllc.com/p/${item.id}/`);
    addMeta("Redirect URL", `https://manoftechllc.com/go/${item.id}/`);
    if (item.skuRedirectPath) addMeta("Short SKU Redirect", `https://manoftechllc.com/${item.skuRedirectPath}`);
    if (item.sku || item.id) {
      addMeta("Product Detail Page URL", `https://manoftechllc.com/?sku=${encodeURIComponent(item.sku || item.id)}`);
    }
    addMeta("Region", `${getCountryName(state.locale.country, state.locale.lang)} (${state.locale.country})`);

    bodyEl.append(metaList);
    bodyEl.append(
      createVisualGrid(item, galleryCtrl.slides, {
        rootPrefix,
        onSelectSlide: (idx) => galleryCtrl.setSlide(idx),
      }),
    );

    const pageLink = document.createElement("a");
    pageLink.className = "btn btn-secondary";
    pageLink.href = `${rootPrefix}p/${item.id}/`;
    pageLink.textContent = "Open Full Product Page";
    actionsEl.append(pageLink);

    if (item.links && item.links.length) {
      item.links.forEach((lnk, lIdx) => {
        const a = document.createElement("a");
        const isAddon = lIdx > 0 && (item.stripeUrl || /rush priority shipping/i.test(lnk.label || ""));
        a.className = isAddon ? "btn btn-secondary" : "btn btn-primary";
        a.href = localizeProductUrl({ ...item, url: lnk.url, asin: lnk.asin || item.asin }, state.locale.lang, state.locale.country);
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.textContent = lnk.label;
        actionsEl.append(a);
      });
    } else if (item.url) {
      const a = document.createElement("a");
      a.className = "btn btn-primary";
      a.href = localizeProductUrl(item, state.locale.lang, state.locale.country);
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = t(state.locale.lang, "buyDigital");
      actionsEl.append(a);
    }

    if (item.division === "prints") {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = item.stripeUrl ? "btn btn-secondary" : "btn btn-primary";
      btn.textContent = item.stripeUrl ? "Add to Inquiry Cart" : t(state.locale.lang, "orderPrint");
      btn.addEventListener("click", () => {
        state.cart[item.sku] = (state.cart[item.sku] || 0) + 1;
        saveCart();
        detailDialog.close();
        openCartModal();
      });
      actionsEl.append(btn);
    }

    actionsEl.append(downloadAssetLink);
    detailDialog.showModal();
  };

  const populateCard = (card, item) => {
    card.replaceChildren();
    card.dataset.itemId = item.id || "";

    const galleryCtrl = createSlideGallery(item, {
      rootPrefix,
      fallbacks: state.catalog?.fallbackGalleries,
      large: false,
      onOpenDetail: (slideIdx) => openDetailModal(item, slideIdx),
    });
    card.append(galleryCtrl.element);

    const header = document.createElement("div");
    header.className = "card-header";

    const badges = document.createElement("div");
    badges.className = "card-badges";

    const statusBadge = document.createElement("span");
    if (item.status === "phase2_upcoming") {
      statusBadge.className = "badge badge-upcoming";
      statusBadge.textContent = t(state.locale.lang, "upcomingBadge");
    } else if (item.status === "in_stock") {
      statusBadge.className = "badge badge-live";
      statusBadge.textContent = t(state.locale.lang, "inStockBadge");
    } else {
      statusBadge.className = "badge badge-live";
      statusBadge.textContent = t(state.locale.lang, "liveBadge");
    }
    badges.append(statusBadge);

    const catBadge = document.createElement("span");
    catBadge.className = "badge";
    catBadge.textContent = item.category;
    badges.append(catBadge);

    const seasonalPromo = getSeasonalPromo();
    if (item.isBundle) {
      const bBadge = document.createElement("span");
      bBadge.className = "badge badge-upcoming";
      bBadge.textContent = `${seasonalPromo.bundlePrefix} · Stack ${seasonalPromo.code}`;
      badges.append(bBadge);
    } else if (item.isDigital) {
      const dBadge = document.createElement("span");
      dBadge.className = "badge badge-match";
      dBadge.textContent = `Instant Digital STL · Use ${seasonalPromo.code}`;
      badges.append(dBadge);
    } else if (item.stripeUrl) {
      const sBadge = document.createElement("span");
      sBadge.className = "badge badge-match";
      sBadge.textContent = `Stripe Checkout · Use ${seasonalPromo.code}`;
      badges.append(sBadge);
    }

    if (matchesUserLanguage(item)) {
      const matchBadge = document.createElement("span");
      matchBadge.className = "badge badge-match";
      matchBadge.textContent = item.language === "multi"
        ? `${t(state.locale.lang, "shipsTo")} ${state.locale.country}`
        : t(state.locale.lang, "matchesLocale");
      badges.append(matchBadge);
    }

    const h3 = document.createElement("h3");
    const h3Link = document.createElement("a");
    h3Link.className = "card-title-link";
    h3Link.href = `${rootPrefix}p/${item.id}/`;
    h3Link.textContent = item.title;
    h3.append(h3Link);

    header.append(badges, h3);

    const bodyWrap = document.createElement("div");
    const desc = document.createElement("p");
    desc.className = "card-desc";
    desc.textContent = item.description;
    bodyWrap.append(desc);

    const famVariants = getFamilyVariants(item);
    if (famVariants.length > 1) {
      const swWrap = document.createElement("div");
      swWrap.className = "card-swatches";
      swWrap.setAttribute("role", "group");
      swWrap.setAttribute("aria-label", `Color and material options for ${item.title}`);
      for (const v of famVariants) {
        const fk = inferFilamentKey(v);
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "swatch-btn";
        btn.setAttribute("aria-pressed", String(v.id === item.id));
        const dot = document.createElement("span");
        dot.className = `swatch-dot swatch-${fk}`;
        dot.setAttribute("aria-hidden", "true");
        const lbl = document.createElement("span");
        lbl.textContent = `${MAT_SHORT[fk] || fk} $${Number(v.priceUsd || 0).toFixed(0)}`;
        btn.append(dot, lbl);
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          if (item.designFamily) state.selectedVariants.set(String(item.designFamily), v.id);
          populateCard(card, v);
        });
        swWrap.append(btn);
      }
      bodyWrap.append(swWrap);
    }

    const metaParts = [];
    if (item.platform) metaParts.push(item.platform);
    if (item.platforms) metaParts.push(item.platforms[0]);
    if (item.languageLabel) metaParts.push(item.languageLabel);
    if (item.filament) metaParts.push(`${item.filament}${item.dims ? ` · ${item.dims}` : ""}`);
    if (metaParts.length) {
      const meta = document.createElement("p");
      meta.className = "card-meta";
      meta.textContent = metaParts.join(" · ");
      bodyWrap.append(meta);
    }

    const mLinks = Array.isArray(item.links) && item.links.length
      ? item.links
      : (item.url ? [{ label: item.storeLabel || item.platform || "Store", url: item.url, asin: item.asin }] : []);
    if (mLinks.length || item.id) {
      const mWrap = document.createElement("div");
      mWrap.className = "card-markets";
      const mLbl = document.createElement("span");
      mLbl.className = "card-markets-label";
      mLbl.textContent = "Shop & Links:";
      mWrap.append(mLbl);
      for (const lnk of mLinks) {
        const ma = document.createElement("a");
        ma.className = "market-pill";
        ma.href = localizeProductUrl({ ...item, url: lnk.url, asin: lnk.asin || item.asin }, state.locale.lang, state.locale.country);
        ma.target = "_blank";
        ma.rel = "noopener noreferrer";
        ma.textContent = String(lnk.label || "Buy")
          .replace("Buy Now · Stripe Checkout (Use XMAS20)", "Stripe Instant")
          .replace("Add 2-3 Day Rush Priority Shipping ($9.95)", "2-3D Rush ($9.95)");
        mWrap.append(ma);
      }
      if (item.id) {
        const detailPill = document.createElement("a");
        detailPill.className = "market-pill market-pill-detail";
        detailPill.href = `p/${encodeURIComponent(item.id)}/`;
        detailPill.textContent = "Detail /p/";
        mWrap.append(detailPill);

        const goPill = document.createElement("a");
        goPill.className = "market-pill market-pill-go";
        goPill.href = `go/${encodeURIComponent(item.id)}/`;
        goPill.target = "_blank";
        goPill.rel = "noopener noreferrer";
        goPill.textContent = "Share /go/";
        mWrap.append(goPill);
      }
      bodyWrap.append(mWrap);
    }

    const priceP = document.createElement("p");
    priceP.className = "card-price";
    if (item.priceLabel) {
      priceP.textContent = item.priceLabel;
    } else {
      const fmt = formatPrice(item.priceUsd, state.locale.country, state.locale.lang);
      priceP.textContent = fmt.primary;
      if (fmt.estimate) {
        const sm = document.createElement("small");
        sm.textContent = fmt.estimate;
        priceP.append(sm);
      }
    }
    bodyWrap.append(priceP);

    const footer = document.createElement("footer");

    if (item.stripeUrl) {
      const buyLink = document.createElement("a");
      buyLink.className = "btn btn-primary";
      buyLink.href = item.stripeUrl;
      buyLink.target = "_blank";
      buyLink.rel = "noopener noreferrer";
      buyLink.textContent = "Buy Now · Stripe";
      buyLink.setAttribute("aria-label", `Buy Now · Stripe — ${item.title}`);
      footer.append(buyLink);

      const cartBtnMini = document.createElement("button");
      cartBtnMini.type = "button";
      cartBtnMini.className = "btn btn-secondary";
      cartBtnMini.textContent = "+ Cart";
      cartBtnMini.setAttribute("aria-label", `+ Cart — ${item.title}`);
      cartBtnMini.addEventListener("click", () => {
        state.cart[item.sku] = (state.cart[item.sku] || 0) + 1;
        saveCart();
        trackAddToCart(item, 1);
      });
      footer.append(cartBtnMini);
    } else if (item.division === "prints") {
      const orderBtn = document.createElement("button");
      orderBtn.type = "button";
      orderBtn.className = "btn btn-primary";
      orderBtn.textContent = t(state.locale.lang, "orderPrint");
      orderBtn.addEventListener("click", () => {
        state.cart[item.sku] = (state.cart[item.sku] || 0) + 1;
        saveCart();
        trackAddToCart(item, 1);
        openCartModal();
      });
      footer.append(orderBtn);
    } else {
      const primaryUrl = localizeProductUrl(item, state.locale.lang, state.locale.country);
      const link = document.createElement("a");
      link.className = "btn btn-primary";
      link.href = primaryUrl;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = item.links?.[0]?.label || t(state.locale.lang, "buyDigital");
      link.setAttribute("aria-label", `${link.textContent}: ${item.title}`);
      footer.append(link);
    }

    const pageBtn = document.createElement("a");
    pageBtn.className = "btn btn-secondary";
    pageBtn.href = `${rootPrefix}p/${item.id}/`;
    pageBtn.textContent = "Product Page";
    pageBtn.setAttribute("aria-label", `Product Page — ${item.title}`);
    footer.append(pageBtn);

    const detailBtn = document.createElement("button");
    detailBtn.type = "button";
    detailBtn.className = "btn btn-secondary";
    const slideTotal = resolveGallery(item, state.catalog?.fallbackGalleries).length;
    detailBtn.textContent = `Gallery (${slideTotal})`;
    detailBtn.setAttribute("aria-label", `Gallery (${slideTotal}) — ${item.title}`);
    detailBtn.addEventListener("click", () => openDetailModal(item, galleryCtrl.currentIndex()));
    footer.append(detailBtn);

    card.append(header, bodyWrap, footer);
  };

  const renderCatalog = () => {
    if (!grid) return;
    const items = filteredItems();
    const visible = items.slice(0, state.shownLimit);

    if (resultCount) {
      const cName = getCountryName(state.locale.country, state.locale.lang);
      const famTotal = state.materialFilter === "all" && (state.division === "all" || state.division === "prints")
        ? `${items.length} products (${state.catalog?.counts?.total || items.length} total SKUs)`
        : `${items.length} products`;
      resultCount.textContent = `${famTotal} · ${cName} (${state.locale.country})`;
    }

    grid.replaceChildren();

    if (!visible.length) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      const p = document.createElement("p");
      p.textContent = t(state.locale.lang, "noResults");
      empty.append(p);
      grid.append(empty);
      if (loadMoreBtn) loadMoreBtn.hidden = true;
      return;
    }

    const frag = document.createDocumentFragment();
    for (const item of visible) {
      const card = document.createElement("article");
      card.className = "card";
      populateCard(card, item);
      frag.append(card);
    }

    grid.append(frag);

    if (loadMoreBtn) {
      const remaining = items.length - visible.length;
      loadMoreBtn.hidden = remaining <= 0;
      if (remaining > 0) {
        loadMoreBtn.textContent = `${t(state.locale.lang, "loadMore")} (${remaining})`;
      }
    }
  };

  const updateCartCount = () => {
    const qty = Object.values(state.cart).reduce((a, b) => a + b, 0);
    if (cartCount) cartCount.textContent = String(qty);
  };

  const saveCart = () => {
    const clean = {};
    for (const [sku, qty] of Object.entries(state.cart)) {
      const n = Math.floor(Number(qty));
      if (sku && Number.isFinite(n) && n > 0) clean[sku] = n;
    }
    state.cart = clean;
    try {
      localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(clean));
    } catch { /* ignore */ }
    updateCartCount();
  };

  updateCartCount();

  window.addEventListener("storage", (e) => {
    if (e.key === CART_STORAGE_KEY) {
      state.cart = loadCart();
      updateCartCount();
      if (cartDialog?.open) renderCartSummary();
    }
  });

  const renderCartSummary = () => {
    const el = document.getElementById("cart-summary");
    if (!el || !state.catalog) return;
    el.replaceChildren();
    const entries = Object.entries(state.cart).filter(([, q]) => q > 0);
    if (!entries.length) {
      const p = document.createElement("p");
      p.textContent = "Your 3D print inquiry cart is empty. Select any 3D printed SKU to add it.";
      el.append(p);
      return;
    }
    const ul = document.createElement("ul");
    ul.className = "cart-list";
    let total = 0;
    const summaryLines = [];
    for (const [sku, qty] of entries) {
      const item = state.catalog.prints.find((p) => p.sku === sku);
      if (!item) continue;
      const lineTotal = item.priceUsd * qty;
      total += lineTotal;
      summaryLines.push(`${qty}x ${item.title} [${sku}] ($${lineTotal.toFixed(2)} USD)`);

      const li = document.createElement("li");
      li.className = "cart-row";

      const info = document.createElement("div");
      info.className = "cart-row-info";
      const titleLink = document.createElement("a");
      titleLink.href = `${rootPrefix}p/${encodeURIComponent(item.id)}/`;
      titleLink.textContent = item.title;
      const metaSpan = document.createElement("span");
      metaSpan.className = "card-meta";
      metaSpan.textContent = ` · ${sku} · $${lineTotal.toFixed(2)} USD`;
      info.append(titleLink, metaSpan);

      const controls = document.createElement("div");
      controls.className = "cart-row-actions";

      const decBtn = document.createElement("button");
      decBtn.type = "button";
      decBtn.className = "btn btn-secondary cart-mini-btn";
      decBtn.setAttribute("aria-label", `Decrease quantity for ${item.title}`);
      decBtn.textContent = "−";
      decBtn.addEventListener("click", () => {
        if (qty > 1) state.cart[sku] = qty - 1;
        else delete state.cart[sku];
        trackRemoveFromCart(item, 1);
        saveCart();
        renderCartSummary();
      });

      const qtySpan = document.createElement("span");
      qtySpan.className = "cart-qty";
      qtySpan.textContent = `Qty: ${qty}`;

      const incBtn = document.createElement("button");
      incBtn.type = "button";
      incBtn.className = "btn btn-secondary cart-mini-btn";
      incBtn.setAttribute("aria-label", `Increase quantity for ${item.title}`);
      incBtn.textContent = "+";
      incBtn.addEventListener("click", () => {
        state.cart[sku] = qty + 1;
        saveCart();
        renderCartSummary();
      });

      controls.append(decBtn, qtySpan, incBtn);

      if (item.stripeUrl) {
        const buyA = document.createElement("a");
        buyA.className = "btn btn-primary cart-mini-btn";
        buyA.href = item.stripeUrl;
        buyA.target = "_blank";
        buyA.rel = "noopener noreferrer";
        buyA.textContent = "Checkout Stripe";
        controls.append(buyA);
      }

      const rmBtn = document.createElement("button");
      rmBtn.type = "button";
      rmBtn.className = "btn btn-secondary cart-mini-btn";
      rmBtn.textContent = "Remove";
      rmBtn.addEventListener("click", () => {
        delete state.cart[sku];
        trackRemoveFromCart(item, qty);
        saveCart();
        renderCartSummary();
      });
      controls.append(rmBtn);

      li.append(info, controls);
      ul.append(li);
    }

    const promo = getSeasonalPromo();
    const promoRate = promo.code === "XMAS20" ? 0.8 : 0.85;
    const promoOff = promo.code === "XMAS20" ? "20% Off" : "15% Off";
    const totalsBox = document.createElement("div");
    totalsBox.className = "cart-totals";

    const tot = document.createElement("p");
    tot.className = "card-price";
    const fmt = formatPrice(total, state.locale.country, state.locale.lang);
    const promoFmt = formatPrice(total * promoRate, state.locale.country, state.locale.lang);
    tot.textContent = `Subtotal: ${fmt.primary}${fmt.estimate ? ` (${fmt.estimate})` : ""} · With ${promo.code} (${promoOff}): ${promoFmt.primary}`;

    const shipNote = document.createElement("p");
    shipNote.className = "card-meta";
    shipNote.textContent = "Free Standard US Shipping included on every printed hardware SKU. ";
    const rushA = document.createElement("a");
    rushA.href = `${rootPrefix}p/print-ship-priority-xmas/`;
    rushA.textContent = "Need 2–3 Day Rush Priority Shipping ($9.95)?";
    shipNote.append(rushA);

    const sumActions = document.createElement("div");
    sumActions.className = "cart-summary-actions";

    const copyWrap = document.createElement("span");
    copyWrap.className = "copy";
    const copySumBtn = document.createElement("button");
    copySumBtn.type = "button";
    copySumBtn.className = "btn btn-secondary copy-button";
    copySumBtn.textContent = "Copy Order Summary";
    const copyTip = document.createElement("span");
    copyTip.className = "tip";
    copyTip.setAttribute("role", "status");
    copyWrap.append(copySumBtn, copyTip);

    let tipTimer = null;
    copySumBtn.addEventListener("click", async () => {
      window.clearTimeout(tipTimer);
      copySumBtn.removeAttribute("data-copied");
      copySumBtn.removeAttribute("data-failed");
      const text = [
        `Man Of Tech LLC Order Cart (${entries.length} SKUs)`,
        ...summaryLines,
        `Subtotal: $${total.toFixed(2)} USD | With ${promo.code}: $${(total * promoRate).toFixed(2)} USD`,
      ].join("\n");
      let ok = false;
      try {
        await navigator.clipboard.writeText(text);
        ok = true;
      } catch {
        ok = false;
      }
      copySumBtn.setAttribute(ok ? "data-copied" : "data-failed", "");
      copyTip.textContent = ok ? "Copied summary" : "Copy failed";
      tipTimer = window.setTimeout(() => {
        copySumBtn.removeAttribute("data-copied");
        copySumBtn.removeAttribute("data-failed");
        copyTip.textContent = "";
      }, 2200);
    });

    const clearBtn = document.createElement("button");
    clearBtn.type = "button";
    clearBtn.className = "btn btn-secondary";
    clearBtn.textContent = "Clear Cart";
    clearBtn.addEventListener("click", () => {
      for (const [sku, q] of Object.entries(state.cart)) {
        const rmItem = bySku.get(sku);
        const rmQty = Math.floor(Number(q) || 0);
        if (rmItem && rmQty > 0) trackRemoveFromCart(rmItem, rmQty);
      }
      state.cart = {};
      saveCart();
      renderCartSummary();
    });

    sumActions.append(copyWrap, clearBtn);
    totalsBox.append(tot, shipNote, sumActions);
    el.append(ul, totalsBox);
  };

  const openCartModal = () => {
    if (!cartDialog) return;
    renderCartSummary();
    const cartEntries = Object.entries(state.cart)
      .map(([sku, q]) => ({ item: bySku.get(sku), qty: Math.floor(Number(q) || 0) }))
      .filter((entry) => entry.item && entry.qty > 0);
    if (cartEntries.length) {
      const cartTotal = cartEntries.reduce((sum, entry) => sum + Number(entry.item.priceUsd || 0) * entry.qty, 0);
      trackViewCart(cartEntries, cartTotal);
    }
    const countryInput = document.getElementById("order-country");
    if (countryInput && !countryInput.value) {
      countryInput.value = getCountryName(state.locale.country, state.locale.lang);
    }
    cartDialog.showModal();
  };

  // Tab switching with keyboard navigation
  const selectTab = (tab) => {
    for (const tb of tabs) {
      const active = tb === tab;
      tb.setAttribute("aria-selected", String(active));
      tb.tabIndex = active ? 0 : -1;
    }
    state.division = tab.dataset.division || "all";
    state.category = "";
    state.shownLimit = PAGE_SIZE;
    populateFilters();
    renderCatalog();
    trackEvent("filter_catalog", { filter_type: "division", filter_value: state.division });
  };

  tabs.forEach((tab, idx) => {
    tab.addEventListener("click", () => selectTab(tab));
    tab.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") {
        e.preventDefault();
        const next = tabs[(idx + 1) % tabs.length];
        next.focus();
        selectTab(next);
      } else if (e.key === "ArrowLeft") {
        e.preventDefault();
        const prev = tabs[(idx - 1 + tabs.length) % tabs.length];
        prev.focus();
        selectTab(prev);
      }
    });
  });

  const activateDivisionFromHash = () => {
    const hash = window.location.hash.replace("#", "");
    if (["software", "books", "prints", "all"].includes(hash)) {
      const targetTab = tabs.find((tb) => tb.dataset.division === hash);
      if (targetTab) selectTab(targetTab);
    }
  };
  activateDivisionFromHash();
  window.addEventListener("hashchange", activateDivisionFromHash);

  document.querySelectorAll("[data-nav-division]").forEach((lnk) => {
    lnk.addEventListener("click", () => {
      const div = lnk.getAttribute("data-nav-division");
      const targetTab = tabs.find((tb) => tb.dataset.division === div);
      if (targetTab) selectTab(targetTab);
      const menu = document.getElementById("site-menu");
      if (menu && menu.matches(":popover-open") && typeof menu.hidePopover === "function") {
        try { menu.hidePopover(); } catch { /* ignore */ }
      }
    });
  });

  const giftChips = Array.from(document.querySelectorAll("#gift-filter-bar .gift-chip"));
  const setGiftFilter = (nextGift) => {
    state.giftFilter = nextGift;
    state.shownLimit = PAGE_SIZE;
    for (const c of giftChips) {
      c.setAttribute("aria-pressed", String(c.dataset.gift === nextGift));
    }
    renderCatalog();
    trackEvent("filter_catalog", { filter_type: "gift", filter_value: nextGift });
  };
  for (const chip of giftChips) {
    chip.addEventListener("click", () => setGiftFilter(chip.dataset.gift || "all"));
  }
  const matChips = Array.from(document.querySelectorAll("#material-filter-bar .mat-chip"));
  const setMaterialFilter = (nextMat) => {
    state.materialFilter = nextMat || "all";
    state.shownLimit = PAGE_SIZE;
    for (const c of matChips) {
      c.setAttribute("aria-pressed", String(c.dataset.material === state.materialFilter));
    }
    if (state.materialFilter !== "all" && state.division !== "prints" && state.division !== "all") {
      const printsTab = tabs.find((tb) => tb.dataset.division === "prints");
      if (printsTab) {
        selectTab(printsTab);
        return;
      }
    }
    renderCatalog();
    trackEvent("filter_catalog", { filter_type: "material", filter_value: state.materialFilter });
  };
  for (const mc of matChips) {
    mc.addEventListener("click", () => setMaterialFilter(mc.dataset.material || "all"));
  }
  document.querySelectorAll("[data-jump-gift]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetGift = btn.getAttribute("data-jump-gift") || "bundle";
      setGiftFilter(targetGift);
      document.getElementById("catalog")?.scrollIntoView({ behavior: "smooth" });
    });
  });

  syncSeasonalBanner();
  const copyXmasBtn = document.getElementById("copy-xmas-code-btn");
  if (copyXmasBtn) {
    copyXmasBtn.addEventListener("click", async () => {
      const code = copyXmasBtn.getAttribute("data-promo") || getSeasonalPromo().code;
      const defaultLabel = getSeasonalPromo().buttonLabel;
      trackEvent("select_promotion", { promotion_name: "Seasonal Storefront Offer", creative_name: code });
      try {
        await navigator.clipboard?.writeText(code);
        copyXmasBtn.textContent = `Copied ${code} — Paste at Checkout!`;
      } catch {
        copyXmasBtn.textContent = `Use Code: ${code} at Checkout`;
      }
      setTimeout(() => { copyXmasBtn.textContent = defaultLabel; }, 2600);
    });
  }

  let searchTimer = null;
  if (searchInput) {
    searchInput.addEventListener("input", () => {
      state.query = searchInput.value;
      state.shownLimit = PAGE_SIZE;
      renderCatalog();
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(() => {
        trackSearch(state.query, filteredItems().length, state.division || "all");
      }, 750);
    });
  }
  if (catSelect) {
    catSelect.addEventListener("change", () => {
      state.category = catSelect.value;
      state.shownLimit = PAGE_SIZE;
      renderCatalog();
    });
  }
  if (prodLangSelect) {
    prodLangSelect.addEventListener("change", () => {
      state.prodLang = prodLangSelect.value;
      state.shownLimit = PAGE_SIZE;
      renderCatalog();
    });
  }
  if (priorityToggle) {
    priorityToggle.addEventListener("change", () => {
      state.prioritizeLocale = priorityToggle.checked;
      renderCatalog();
    });
  }
  if (loadMoreBtn) {
    loadMoreBtn.addEventListener("click", () => {
      state.shownLimit += PAGE_SIZE;
      renderCatalog();
    });
  }
  if (cartBtn) {
    cartBtn.addEventListener("click", openCartModal);
  }

  const orderForm = document.getElementById("order-inquiry-form");
  if (orderForm) {
    orderForm.addEventListener("submit", (e) => {
      e.preventDefault();
      const entries = Object.entries(state.cart).filter(([, q]) => q > 0);
      if (!entries.length) return;
      const fd = new FormData(orderForm);
      const lines = entries.map(([sku, qty]) => {
        const p = state.catalog.prints.find((x) => x.sku === sku);
        return `- ${qty}x ${p ? p.title : sku} [${sku}] ($${p ? p.priceUsd.toFixed(2) : "?"})`;
      });
      const subject = `Man Of Tech LLC 3D Print Order Request (${entries.length} SKU${entries.length > 1 ? "s" : ""})`;
      const body = [
        `Customer Name: ${fd.get("name")}`,
        `Customer Email: ${fd.get("email")}`,
        `Shipping Country: ${fd.get("country")}`,
        `Shipping Address: ${fd.get("address")}`,
        `Preferred Language: ${state.locale.lang}`,
        "",
        "Requested Items:",
        ...lines,
        "",
        `Notes: ${fd.get("notes") || "None"}`,
      ].join("\n");
      trackEvent("generate_lead", {
        form_id: "order-inquiry-form",
        sku_count: entries.length,
        skus: entries.map(([sku, qty]) => `${sku}:${qty}`).join(",").slice(0, 100),
      });
      trackBeginCheckout(null, "3D Print Quote Email", "mailto:laynefaler@gmail.com");
      window.location.href = `mailto:laynefaler@gmail.com?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
    });
  }

  document.querySelectorAll("[data-close-dialog]").forEach((btn) => {
    btn.addEventListener("click", () => btn.closest("dialog")?.close());
  });

  const urlParams = new URLSearchParams(window.location.search);
  const initDiv = urlParams.get("div") || urlParams.get("division");
  if (initDiv && ["all", "software", "books", "prints"].includes(initDiv)) {
    const targetTab = tabs.find((tb) => tb.dataset.division === initDiv);
    if (targetTab) {
      for (const tb of tabs) {
        const active = tb === targetTab;
        tb.setAttribute("aria-selected", String(active));
        tb.tabIndex = active ? 0 : -1;
      }
      state.division = initDiv;
    }
  }
  const initQuery = urlParams.get("q");
  if (initQuery) {
    state.query = initQuery;
    if (searchInput) searchInput.value = initQuery;
  }
  const initLang = urlParams.get("lang");
  if (initLang) {
    state.prodLang = initLang;
  }
  const initMat = urlParams.get("mat") || urlParams.get("material");
  if (initMat && ["all", "white_pla", "black_pla", "pa612_cf"].includes(initMat)) {
    state.materialFilter = initMat;
    for (const c of matChips) {
      c.setAttribute("aria-pressed", String(c.dataset.material === initMat));
    }
  }
  const initGift = urlParams.get("gift");
  if (initGift && giftChips.some((c) => c.dataset.gift === initGift)) {
    state.giftFilter = initGift;
    for (const c of giftChips) {
      c.setAttribute("aria-pressed", String(c.dataset.gift === initGift));
    }
  }

  initGlobalLinkTracking((anchor) => {
    const holder = anchor.closest("[data-item-id]");
    const id = holder?.getAttribute("data-item-id") || "";
    return id ? allItems().find((x) => x.id === id) || { id } : null;
  });

  await loadCatalog()
    .then(() => {
      const params = new URLSearchParams(window.location.search);
      const skuParam = params.get("sku");
      if (skuParam && state.catalog) {
        const target = skuParam.trim().toUpperCase();
        const match = allItems().find(
          (x) => String(x.sku || "").toUpperCase() === target || String(x.id || "").toUpperCase() === target
        );
        if (match) openDetailModal(match, 0);
      } else if (params.get("cart") === "1") {
        openCartModal();
      }
    })
    .catch((err) => {
      if (resultCount) resultCount.textContent = `Unable to load catalog: ${err.message}`;
    });
}
