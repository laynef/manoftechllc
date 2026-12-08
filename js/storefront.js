import {
  formatPrice,
  getCountryName,
  initLocaleControls,
  initResponsiveNavbar,
  localizeProductUrl,
  t,
} from "./i18n.js";

const PAGE_SIZE = 36;

export async function initStorefront(rootPrefix = "") {
  initResponsiveNavbar();

  const state = {
    catalog: null,
    division: "all",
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

  const loadCatalog = async () => {
    const res = await fetch(`${rootPrefix}data/catalog.json`);
    if (!res.ok) throw new Error("Failed to load product catalog");
    state.catalog = await res.json();

    const sEl = document.getElementById("stat-software");
    const bEl = document.getElementById("stat-books");
    const pEl = document.getElementById("stat-prints");
    if (sEl) sEl.textContent = String(state.catalog.counts.software);
    if (bEl) bEl.textContent = String(state.catalog.counts.books);
    if (pEl) pEl.textContent = String(state.catalog.counts.prints);

    populateFilters();
    renderCatalog();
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
    if (item.division === "prints" && item.availableNow) score += 10;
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

  const openDetailModal = (item) => {
    if (!detailDialog) return;
    const titleEl = document.getElementById("detail-title");
    const bodyEl = document.getElementById("detail-body");
    const actionsEl = document.getElementById("detail-actions");
    if (!titleEl || !bodyEl || !actionsEl) return;

    titleEl.textContent = item.title;
    bodyEl.replaceChildren();
    actionsEl.replaceChildren();

    if (item.image) {
      const img = document.createElement("img");
      img.src = `${rootPrefix}${item.image}`;
      img.alt = `${item.title} (${item.filament})`;
      img.width = 520;
      img.height = 410;
      img.style.borderRadius = "0.625rem";
      img.style.marginBlockEnd = "0.85rem";
      bodyEl.append(img);
    }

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
      btn.className = "btn btn-primary";
      btn.textContent = t(state.locale.lang, "orderPrint");
      btn.addEventListener("click", () => {
        state.cart[item.sku] = (state.cart[item.sku] || 0) + 1;
        updateCartCount();
        detailDialog.close();
        openCartModal();
      });
      actionsEl.append(btn);
    }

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

      if (item.image) {
        const img = document.createElement("img");
        img.src = `${rootPrefix}${item.image}`;
        img.alt = `${item.title} (${item.filament})`;
        img.width = 520;
        img.height = 410;
        img.loading = "lazy";
        card.append(img);
      }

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

      if (item.division === "prints") {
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
      detailBtn.addEventListener("click", () => openDetailModal(item));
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

  await loadCatalog().catch((err) => {
    if (resultCount) resultCount.textContent = `Unable to load catalog: ${err.message}`;
  });
}
