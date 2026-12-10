import { initLocaleControls, initResponsiveNavbar } from "./i18n.js?v=3";
import { initGlobalLinkTracking, trackEvent, trackSearch } from "./analytics.js?v=4";

export async function initMarketsDirectory(rootPrefix = "") {
  initResponsiveNavbar();
  initLocaleControls();

  const listEl = document.getElementById("markets-list");
  const countEl = document.getElementById("markets-count");
  const searchEl = document.getElementById("markets-search");
  const divEl = document.getElementById("markets-division");
  if (!listEl) return;

  let records = [];
  const state = { query: "", division: "" };

  const render = () => {
    const q = state.query.trim().toLowerCase();
    const filtered = records.filter((r) => {
      if (state.division && r.division !== state.division) return false;
      if (!q) return true;
      const hay = `${r.id} ${r.sku || ""} ${r.title} ${r.detailUrl} ${r.primaryRedirectUrl} ${(r.aliasRedirects || []).join(" ")} ${(r.markets || []).map((m) => `${m.label} ${m.targetUrl} ${m.redirectUrl}`).join(" ")}`.toLowerCase();
      return hay.includes(q);
    });

    if (countEl) countEl.textContent = `${filtered.length} of ${records.length} products shown`;
    listEl.replaceChildren();
    const frag = document.createDocumentFragment();

    for (const r of filtered.slice(0, 120)) {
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
          a.rel = "noopener";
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

    if (filtered.length > 120) {
      const note = document.createElement("p");
      note.className = "card-meta";
      note.textContent = `Showing first 120 results — filter by search or division, or download data/links.json for all ${filtered.length} products.`;
      frag.append(note);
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

  let searchTimer = null;
  if (searchEl) {
    searchEl.addEventListener("input", () => {
      state.query = searchEl.value;
      render();
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(() => {
        trackSearch(state.query, records.length, "markets");
      }, 750);
    });
  }
  if (divEl) {
    divEl.addEventListener("change", () => {
      state.division = divEl.value;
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
