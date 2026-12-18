import { initLocaleControls, initResponsiveNavbar } from "./i18n.js?v=3";
import { initGlobalLinkTracking, trackEvent, trackSearch } from "./analytics.js?v=5";

export async function initMarketsDirectory(rootPrefix = "") {
  initResponsiveNavbar();
  initLocaleControls();

  const listEl = document.getElementById("markets-list");
  const countEl = document.getElementById("markets-count");
  const searchEl = document.getElementById("markets-search");
  const divEl = document.getElementById("markets-division");
  const loadMoreBtn = document.getElementById("markets-load-more");
  const exportCsvBtn = document.getElementById("export-markets-csv");
  if (!listEl) return;

  const PAGE_STEP = 120;
  let records = [];
  const state = { query: "", division: "", shownLimit: PAGE_STEP };

  const getFiltered = () => {
    const q = state.query.trim().toLowerCase();
    return records.filter((r) => {
      if (state.division && r.division !== state.division) return false;
      if (!q) return true;
      const hay = `${r.id} ${r.sku || ""} ${r.title} ${r.detailUrl} ${r.primaryRedirectUrl} ${(r.aliasRedirects || []).join(" ")} ${(r.markets || []).map((m) => `${m.label} ${m.targetUrl} ${m.redirectUrl}`).join(" ")}`.toLowerCase();
      return hay.includes(q);
    });
  };

  const render = () => {
    const filtered = getFiltered();
    const visible = filtered.slice(0, state.shownLimit);

    if (countEl) countEl.textContent = `Showing ${visible.length} of ${filtered.length} matching products (${records.length} total)`;
    listEl.replaceChildren();
    const frag = document.createDocumentFragment();

    for (const r of visible) {
      const card = document.createElement("article");
      card.className = "info-card link-dir-card";
      card.dataset.itemId = r.id || "";

      const head = document.createElement("div");
      head.className = "link-dir-head";

      if (r.image) {
        const thumb = document.createElement("img");
        thumb.src = `${rootPrefix}${r.image}`;
        thumb.alt = r.title;
        thumb.width = 64;
        thumb.height = 64;
        thumb.loading = "lazy";
        thumb.className = "link-dir-thumb";
        head.append(thumb);
      }

      const info = document.createElement("div");
      const h2 = document.createElement("h2");
      const titleLink = document.createElement("a");
      titleLink.href = `${rootPrefix}${r.detailPath}`;
      titleLink.textContent = r.title;
      h2.append(titleLink);

      const meta = document.createElement("p");
      meta.className = "card-meta";
      meta.textContent = `${r.division.toUpperCase()}${r.sku ? ` · ${r.sku}` : ""} · ${r.imageCount} images · ${r.markets.length} market link(s)`;
      info.append(h2, meta);
      head.append(info);
      card.append(head);

      const dl = document.createElement("dl");
      dl.className = "contact-list link-dir-urls";

      const addUrlRow = (label, url) => {
        const dt = document.createElement("dt");
        dt.textContent = label;
        const dd = document.createElement("dd");
        const a = document.createElement("a");
        a.href = url;
        a.textContent = url.replace("https://manoftechllc.com", "");
        if (!url.startsWith("https://manoftechllc.com")) {
          a.target = "_blank";
          a.rel = "noopener noreferrer";
          a.textContent = url;
        }
        const cp = document.createElement("button");
        cp.type = "button";
        cp.className = "btn-mini";
        cp.textContent = "Copy";
        cp.addEventListener("click", async () => {
          try {
            await navigator.clipboard.writeText(url);
            cp.textContent = "Copied";
            setTimeout(() => { cp.textContent = "Copy"; }, 1200);
          } catch {
            window.prompt("Copy URL:", url);
          }
        });
        dd.append(a, cp);
        dl.append(dt, dd);
      };

      addUrlRow("Product Detail Page", r.detailUrl);
      addUrlRow("Primary Redirect URL", r.primaryRedirectUrl);
      for (const alias of r.aliasRedirects || []) {
        addUrlRow("Short SKU / Promo Redirect", alias);
      }
      for (const m of r.markets || []) {
        addUrlRow(`${m.label} Redirect`, m.redirectUrl);
        addUrlRow(`${m.label} Direct Market URL`, m.targetUrl);
      }

      card.append(dl);
      frag.append(card);
    }

    if (loadMoreBtn) {
      const rem = filtered.length - visible.length;
      loadMoreBtn.hidden = rem <= 0;
      if (rem > 0) loadMoreBtn.textContent = `Show More Products (${rem} remaining)`;
    }
    listEl.append(frag);
  };

  const RAW_LINKS_URL = "https://raw.githubusercontent.com/laynef/manoftechllc/main/data/links.json";
  let lastUpdatedAt = "";
  let lastFetchAt = 0;

  const refreshLinks = async (isBackground = false) => {
    lastFetchAt = Date.now();
    const tryJson = async (url, init) => {
      try {
        const res = await fetch(url, init);
        return res.ok ? await res.json() : null;
      } catch {
        return null;
      }
    };
    const opts = isBackground ? { cache: "no-store", priority: "low" } : { cache: "no-cache" };
    const bust = Math.floor(lastFetchAt / 60000);
    const [localJson, rawJson] = await Promise.all([
      tryJson(`${rootPrefix}data/links.json?t=${bust}`, opts),
      tryJson(`${RAW_LINKS_URL}?t=${bust}`, { cache: "no-store", priority: "low" }),
    ]);
    const pick = [rawJson, localJson]
      .filter((x) => x && Array.isArray(x.products))
      .sort((a, b) => new Date(b.updatedAt || 0) - new Date(a.updatedAt || 0))[0];
    const pickMs = Date.parse(pick?.updatedAt || "") || 0;
    const prevMs = Date.parse(lastUpdatedAt || "") || 0;
    if (pick && (!lastUpdatedAt || pickMs > prevMs)) {
      lastUpdatedAt = pick.updatedAt || "";
      records = pick.products;
      render();
    } else if (!records.length && !pick && countEl) {
      countEl.textContent = "Unable to load live market directory.";
    }
  };

  await refreshLinks(false);
  window.setInterval(() => {
    if (document.visibilityState === "visible") void refreshLinks(true);
  }, 60 * 1000);
  const onResume = () => {
    if (document.visibilityState === "visible" && Date.now() - lastFetchAt > 20000) {
      void refreshLinks(true);
    }
  };
  document.addEventListener("visibilitychange", onResume);
  window.addEventListener("focus", onResume);

  if (loadMoreBtn) {
    loadMoreBtn.addEventListener("click", () => {
      state.shownLimit += PAGE_STEP;
      render();
    });
  }

  if (exportCsvBtn) {
    exportCsvBtn.addEventListener("click", () => {
      const rows = getFiltered();
      if (!rows.length) return;
      const csvCell = (val) => `"${String(val ?? "").replace(/"/g, '""')}"`;
      const header = ["id", "sku", "division", "title", "detailUrl", "primaryRedirectUrl", "aliasRedirect", "primaryMarketUrl", "imageCount", "primaryImageUrl"];
      const lines = [header.join(",")];
      for (const r of rows) {
        lines.push([
          r.id,
          r.sku || "",
          r.division || "",
          r.title || "",
          r.detailUrl || "",
          r.primaryRedirectUrl || "",
          (r.aliasRedirects || [])[0] || "",
          r.markets?.[0]?.targetUrl || "",
          r.imageCount ?? 0,
          r.images?.[0] || "",
        ].map(csvCell).join(","));
      }
      const blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv;charset=utf-8;" });
      const blobUrl = URL.createObjectURL(blob);
      const dl = document.createElement("a");
      dl.href = blobUrl;
      dl.download = `manoftechllc-promo-links-${rows.length}.csv`;
      document.body.append(dl);
      dl.click();
      dl.remove();
      setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
      trackEvent("export_markets_csv", { item_count: rows.length, division: state.division || "all" });
    });
  }

  let searchTimer = null;
  if (searchEl) {
    searchEl.addEventListener("input", () => {
      state.query = searchEl.value;
      state.shownLimit = PAGE_STEP;
      render();
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(() => {
        trackSearch(state.query, getFiltered().length, "markets");
      }, 750);
    });
  }
  if (divEl) {
    divEl.addEventListener("change", () => {
      state.division = divEl.value;
      state.shownLimit = PAGE_STEP;
      render();
      trackEvent("filter_markets", { division: state.division || "all" });
    });
  }
  initGlobalLinkTracking((anchor) => {
    const holder = anchor.closest("[data-item-id]");
    const id = holder?.getAttribute("data-item-id") || "";
    return id ? records.find((r) => r.id === id) || { id } : null;
  });
}
