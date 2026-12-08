import {
  formatPrice,
  getCountryName,
  initLocaleControls,
  initResponsiveNavbar,
  localizeProductUrl,
  t,
} from "./i18n.js";

const PAGE_SIZE = 36;
const LIVE_CACHE_KEY = "mot_live_feed_v2";
const LIVE_CACHE_TTL_MS = 5 * 60 * 1000;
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
    category: "",
    prodLang: "",
    query: "",
    prioritizeLocale: true,
    shownLimit: PAGE_SIZE,
    cart: {},
    locale: { lang: "en", country: "US" },
  };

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
    if (sEl) sEl.textContent = String(state.catalog.counts.software);
    if (bEl) bEl.textContent = String(state.catalog.counts.books);
    if (pEl) pEl.textContent = String(state.catalog.counts.prints);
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

  const hydrateLiveSources = async () => {
    try {
      const cachedRaw = localStorage.getItem(LIVE_CACHE_KEY);
      if (cachedRaw) {
        const cached = JSON.parse(cachedRaw);
        if (cached && Date.now() - cached.fetchedAt < LIVE_CACHE_TTL_MS) {
          if (applyLiveFeed(cached.feed)) {
            syncStatCounts();
            populateFilters();
            renderCatalog();
          }
          updateSyncStatusText(cached.fetchedAt, true);
          return;
        }
      }
    } catch { /* ignore storage errors */ }

    const safeJson = async (url) => {
      try {
        const r = await fetch(url, { cache: "no-store" });
        return r.ok ? await r.json() : null;
      } catch {
        return null;
      }
    };

    const [rawCatalogRes, pypiRes, itunesRes, npmRes] = await Promise.all([
      safeJson(RAW_CATALOG_URL),
      safeJson("https://pypi.org/pypi/local-keep-ai-cli/json"),
      safeJson("https://itunes.apple.com/lookup?id=6766969757"),
      safeJson("https://registry.npmjs.org/-/v1/search?text=maintainer:lfaler&size=50"),
    ]);

    if (
      rawCatalogRes?.updatedAt
      && state.catalog?.updatedAt
      && new Date(rawCatalogRes.updatedAt) > new Date(state.catalog.updatedAt)
    ) {
      state.catalog = rawCatalogRes;
      syncStatCounts();
      populateFilters();
      renderCatalog();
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
      renderCatalog();
    }
    updateSyncStatusText(Date.now(), true);
  };

  const loadCatalog = async () => {
    const res = await fetch(`${rootPrefix}data/catalog.json`, { cache: "no-cache" });
    if (!res.ok) throw new Error("Failed to load product catalog");
    state.catalog = await res.json();

    syncStatCounts();
    updateSyncStatusText(state.catalog.updatedAt, false);
    populateFilters();
    renderCatalog();
    void hydrateLiveSources();
  };

  const allItems = () => {
    if (!state.catalog) return [];
    return [
      ...state.catalog.software,
      ...state.catalog.books,
      ...state.catalog.prints,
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
      const langs = new Map([
        ["multi", "Multilingual / Global"],
        ["en", "English"],
        ["en-GB", "English (Commonwealth)"],
        ["es", "Español"],
        ["pt-BR", "Português (Brasil)"],
        ["de", "Deutsch"],
        ["fr", "Français"],
      ]);
      for (const [val, label] of langs) {
        const opt = document.createElement("option");
        opt.value = val;
        opt.textContent = label;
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
    let list = state.division === "all" ? allItems() : [...(state.catalog?.[state.division] || [])];

    list = list.filter((item) => {
      if (state.giftFilter !== "all") {
        const gtags = item.giftTags || [];
        if (state.giftFilter === "bundle" && !(item.isBundle || gtags.includes("bundle"))) return false;
        else if (state.giftFilter === "stripe-instant" && !item.stripeUrl) return false;
        else if (state.giftFilter === "under-20" && !(Number(item.priceUsd) > 0 && Number(item.priceUsd) <= 20)) return false;
        else if (state.giftFilter === "holiday-gift" && !gtags.includes("holiday-gift")) return false;
        else if (state.giftFilter === "instant-digital" && item.division === "prints") return false;
      }
      if (state.category && item.category !== state.category) return false;
      if (state.prodLang && (item.language || "multi") !== state.prodLang) return false;
      if (q) {
        const hay = `${item.title} ${item.subtitle || ""} ${item.description || ""} ${item.category || ""} ${item.sku || ""} ${item.filament || ""} ${item.platform || ""} ${(item.platforms || []).join(" ")} ${(item.tags || []).join(" ")} ${item.languageLabel || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (state.prioritizeLocale) {
      list.sort((a, b) => matchScore(b) - matchScore(a));
    }
    return list;
  };

  const resolveGallery = (item) => {
    const raw = [];
    if (Array.isArray(item.gallery)) raw.push(...item.gallery);
    if (item.image) raw.push(item.image);
    const divFallback = state.catalog?.fallbackGalleries?.[item.division]
      || state.catalog?.fallbackGalleries?.software
      || ["assets/studio/shop_hero_banner.webp", "assets/software/localkeep-hero.webp"];
    const dedup = [...new Set(raw.filter(Boolean))];
    for (const fb of divFallback) {
      if (dedup.length >= 2) break;
      if (fb && !dedup.includes(fb)) dedup.push(fb);
    }
    return dedup.length ? dedup : ["assets/studio/shop_hero_banner.webp"];
  };

  const buildSlideGallery = (item, { large = false, startIndex = 0, onOpenDetail = null, onSlideChange = null } = {}) => {
    const slides = resolveGallery(item);
    let idx = ((startIndex % slides.length) + slides.length) % slides.length;
    const altBase = item.filament ? `${item.title} (${item.filament})` : item.title;
    const fbImg = `${rootPrefix}${state.catalog?.fallbackGalleries?.[item.division]?.[0] || "assets/studio/shop_hero_banner.webp"}`;

    const wrap = document.createElement("div");
    wrap.className = `gallery-box${large ? " is-large" : ""}`;

    const stage = document.createElement("div");
    stage.className = "gallery-stage";

    const trigger = document.createElement(large ? "div" : "button");
    trigger.className = "gallery-stage-trigger";
    if (!large) {
      trigger.type = "button";
      trigger.setAttribute("aria-label", `Inspect all ${slides.length} images for ${item.title}`);
      trigger.addEventListener("click", () => {
        if (onOpenDetail) onOpenDetail(idx);
      });
    }

    const img = document.createElement("img");
    img.className = "gallery-img";
    img.width = large ? 800 : 520;
    img.height = large ? 500 : 390;
    img.loading = large ? "eager" : "lazy";
    img.addEventListener("error", () => {
      if (img.src !== fbImg) img.src = fbImg;
    });
    trigger.append(img);
    stage.append(trigger);

    const counter = document.createElement("span");
    counter.className = "gallery-count";
    stage.append(counter);

    const thumbButtons = [];
    const setSlide = (nextIdx) => {
      idx = ((nextIdx % slides.length) + slides.length) % slides.length;
      const src = `${rootPrefix}${slides[idx]}`;
      img.src = src;
      img.alt = `${altBase} — visual ${idx + 1} of ${slides.length}`;
      counter.textContent = `${idx + 1} / ${slides.length}`;
      thumbButtons.forEach((btn, bIdx) => {
        if (bIdx === idx) {
          btn.setAttribute("aria-current", "true");
          if (large) btn.scrollIntoView({ behavior: "smooth", block: "nearest", inline: "nearest" });
        } else {
          btn.removeAttribute("aria-current");
        }
      });
      if (onSlideChange) onSlideChange(src, idx);
    };

    if (slides.length > 1) {
      const makeNav = (dir, cls, label, pathD) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `gallery-nav ${cls}`;
        btn.setAttribute("aria-label", `${label} (${item.title})`);
        btn.innerHTML = `<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="${pathD}"/></svg>`;
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          setSlide(idx + dir);
        });
        return btn;
      };
      stage.append(
        makeNav(-1, "gallery-nav-prev", "Previous image", "M15 18l-6-6 6-6"),
        makeNav(1, "gallery-nav-next", "Next image", "M9 18l6-6-6-6"),
      );

      let startX = null;
      stage.addEventListener("pointerdown", (e) => { startX = e.clientX; });
      stage.addEventListener("pointerup", (e) => {
        if (startX === null) return;
        const dx = e.clientX - startX;
        startX = null;
        if (Math.abs(dx) > 36) setSlide(idx + (dx < 0 ? 1 : -1));
      });
    }

    wrap.append(stage);

    if (slides.length > 1) {
      const strip = document.createElement("div");
      strip.className = "gallery-thumbs";
      strip.setAttribute("aria-label", `${item.title} thumbnails`);
      slides.forEach((slidePath, sIdx) => {
        const tb = document.createElement("button");
        tb.type = "button";
        tb.className = "gallery-thumb";
        tb.setAttribute("aria-label", `View visual ${sIdx + 1} of ${slides.length}`);
        const tImg = document.createElement("img");
        tImg.src = `${rootPrefix}${slidePath}`;
        tImg.alt = "";
        tImg.width = large ? 80 : 54;
        tImg.height = large ? 60 : 42;
        tImg.loading = "lazy";
        tImg.addEventListener("error", () => {
          if (tImg.src !== fbImg) tImg.src = fbImg;
        });
        tb.append(tImg);
        tb.addEventListener("click", () => setSlide(sIdx));
        thumbButtons.push(tb);
        strip.append(tb);
      });
      wrap.append(strip);
    }

    setSlide(idx);
    return { element: wrap, step: (delta) => setSlide(idx + delta), currentSrc: () => `${rootPrefix}${slides[idx]}`, currentIndex: () => idx };
  };

  const openDetailModal = (item, startIndex = 0) => {
    if (!detailDialog) return;
    const titleEl = document.getElementById("detail-title");
    const bodyEl = document.getElementById("detail-body");
    const actionsEl = document.getElementById("detail-actions");
    if (!titleEl || !bodyEl || !actionsEl) return;

    titleEl.textContent = item.title;
    bodyEl.replaceChildren();
    actionsEl.replaceChildren();

    const downloadAssetLink = document.createElement("a");
    downloadAssetLink.className = "btn btn-secondary";
    downloadAssetLink.target = "_blank";
    downloadAssetLink.rel = "noopener";
    downloadAssetLink.setAttribute("download", "");
    downloadAssetLink.textContent = "Open / Save Current Image";

    const galleryCtrl = buildSlideGallery(item, {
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
    if (item.sku || item.id) {
      addMeta("Product Detail Page URL", `https://manoftechllc.com/?sku=${encodeURIComponent(item.sku || item.id)}`);
    }
    addMeta("Region", `${getCountryName(state.locale.country, state.locale.lang)} (${state.locale.country})`);

    bodyEl.append(metaList);

    if (item.links && item.links.length) {
      for (const lnk of item.links) {
        const a = document.createElement("a");
        a.className = "btn btn-primary";
        a.href = localizeProductUrl({ ...item, url: lnk.url }, state.locale.lang, state.locale.country);
        a.target = "_blank";
        a.rel = "noopener";
        a.textContent = lnk.label;
        actionsEl.append(a);
      }
    } else if (item.url) {
      const a = document.createElement("a");
      a.className = "btn btn-primary";
      a.href = localizeProductUrl(item, state.locale.lang, state.locale.country);
      a.target = "_blank";
      a.rel = "noopener";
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
        updateCartCount();
        detailDialog.close();
        openCartModal();
      });
      actionsEl.append(btn);
    }

    actionsEl.append(downloadAssetLink);
    detailDialog.showModal();
  };

  const renderCatalog = () => {
    if (!grid) return;
    const items = filteredItems();
    const visible = items.slice(0, state.shownLimit);

    if (resultCount) {
      const cName = getCountryName(state.locale.country, state.locale.lang);
      resultCount.textContent = `${items.length} products · ${cName} (${state.locale.country})`;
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

      const galleryCtrl = buildSlideGallery(item, {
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

      if (item.isBundle) {
        const bBadge = document.createElement("span");
        bBadge.className = "badge badge-upcoming";
        bBadge.textContent = "Holiday Bundle · Save ~10%";
        badges.append(bBadge);
      } else if (item.stripeUrl) {
        const sBadge = document.createElement("span");
        sBadge.className = "badge badge-match";
        sBadge.textContent = "Instant Stripe Checkout";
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
      h3.textContent = item.title;

      header.append(badges, h3);

      const bodyWrap = document.createElement("div");
      const desc = document.createElement("p");
      desc.className = "card-desc";
      desc.textContent = item.description;
      bodyWrap.append(desc);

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
        buyLink.rel = "noopener";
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
          updateCartCount();
        });
        footer.append(cartBtnMini);
      } else if (item.division === "prints") {
        const orderBtn = document.createElement("button");
        orderBtn.type = "button";
        orderBtn.className = "btn btn-primary";
        orderBtn.textContent = t(state.locale.lang, "orderPrint");
        orderBtn.addEventListener("click", () => {
          state.cart[item.sku] = (state.cart[item.sku] || 0) + 1;
          updateCartCount();
          openCartModal();
        });
        footer.append(orderBtn);
      } else {
        const primaryUrl = localizeProductUrl(item, state.locale.lang, state.locale.country);
        const link = document.createElement("a");
        link.className = "btn btn-primary";
        link.href = primaryUrl;
        link.target = "_blank";
        link.rel = "noopener";
        link.textContent = item.links?.[0]?.label || t(state.locale.lang, "buyDigital");
        link.setAttribute("aria-label", `${link.textContent}: ${item.title}`);
        footer.append(link);
      }

      const detailBtn = document.createElement("button");
      detailBtn.type = "button";
      detailBtn.className = "btn btn-secondary";
      detailBtn.textContent = "Details";
      detailBtn.setAttribute("aria-label", `Details for ${item.title}`);
      detailBtn.addEventListener("click", () => openDetailModal(item, galleryCtrl.currentIndex()));
      footer.append(detailBtn);

      card.append(header, bodyWrap, footer);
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
    let total = 0;
    for (const [sku, qty] of entries) {
      const item = state.catalog.prints.find((p) => p.sku === sku);
      if (!item) continue;
      total += item.priceUsd * qty;
      const li = document.createElement("li");
      li.textContent = `${qty}× ${item.title} (${sku}) — $${(item.priceUsd * qty).toFixed(2)} USD `;
      const rmBtn = document.createElement("button");
      rmBtn.type = "button";
      rmBtn.className = "btn btn-secondary";
      rmBtn.style.minBlockSize = "32px";
      rmBtn.style.padding = "0.2rem 0.5rem";
      rmBtn.textContent = "Remove";
      rmBtn.addEventListener("click", () => {
        delete state.cart[sku];
        updateCartCount();
        renderCartSummary();
      });
      li.append(rmBtn);
      ul.append(li);
    }
    const tot = document.createElement("p");
    tot.className = "card-price";
    const fmt = formatPrice(total, state.locale.country, state.locale.lang);
    tot.textContent = `Subtotal: ${fmt.primary}${fmt.estimate ? ` (${fmt.estimate})` : ""}`;
    el.append(ul, tot);
  };

  const openCartModal = () => {
    if (!cartDialog) return;
    renderCartSummary();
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
  };
  for (const chip of giftChips) {
    chip.addEventListener("click", () => setGiftFilter(chip.dataset.gift || "all"));
  }
  document.querySelectorAll("[data-jump-gift]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetGift = btn.getAttribute("data-jump-gift") || "bundle";
      setGiftFilter(targetGift);
      document.getElementById("catalog")?.scrollIntoView({ behavior: "smooth" });
    });
  });

  if (searchInput) {
    searchInput.addEventListener("input", () => {
      state.query = searchInput.value;
      state.shownLimit = PAGE_SIZE;
      renderCatalog();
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
      window.location.href = `mailto:laynefaler@gmail.com?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
    });
  }

  document.querySelectorAll("[data-close-dialog]").forEach((btn) => {
    btn.addEventListener("click", () => btn.closest("dialog")?.close());
  });

  await loadCatalog()
    .then(() => {
      const skuParam = new URLSearchParams(window.location.search).get("sku");
      if (skuParam && state.catalog) {
        const target = skuParam.trim().toUpperCase();
        const allItems = [
          ...(state.catalog.prints || []),
          ...(state.catalog.books || []),
          ...(state.catalog.software || []),
        ];
        const match = allItems.find(
          (x) => String(x.sku || "").toUpperCase() === target || String(x.id || "").toUpperCase() === target
        );
        if (match) openDetailModal(match, 0);
      }
    })
    .catch((err) => {
      if (resultCount) resultCount.textContent = `Unable to load catalog: ${err.message}`;
    });
}
