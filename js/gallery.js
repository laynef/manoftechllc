/**
 * Shared slide gallery and full asset grid components for cards, modals, and product detail pages.
 */

export function resolveGallery(item, fallbacks = null) {
  const raw = [];
  if (Array.isArray(item.gallery)) raw.push(...item.gallery);
  if (item.image) raw.push(item.image);
  const dedup = [...new Set(raw.filter(Boolean))];
  if (dedup.length) return dedup;
  const divFallback = fallbacks?.[item.division] || [];
  return divFallback.filter(Boolean);
}

export function createSlideGallery(
  item,
  {
    rootPrefix = "",
    fallbacks = null,
    large = false,
    startIndex = 0,
    onOpenDetail = null,
    onSlideChange = null,
  } = {},
) {
  const slides = resolveGallery(item, fallbacks);
  let idx = ((startIndex % slides.length) + slides.length) % slides.length;
  const altBase = item.filament ? `${item.title} (${item.filament})` : item.title;
  const fbImg = slides[0] ? `${rootPrefix}${slides[0]}` : "";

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
  img.decoding = "async";
  if (large) {
    img.fetchPriority = "high";
  }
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
  return {
    element: wrap,
    slides,
    setSlide,
    step: (delta) => setSlide(idx + delta),
    currentSrc: () => `${rootPrefix}${slides[idx]}`,
    currentIndex: () => idx,
  };
}

export function getAssetRoleLabel(relPath, idx) {
  const low = String(relPath || "").toLowerCase();
  if (idx === 0 || low.includes("-hero.")) return "Studio Main";
  const roles = [
    ["-lifestyle.", "Realistic Scene"],
    ["-measurements.", "Measurements & Blueprint"],
    ["-features.", "Commercial Features"],
    ["-promo.", "Holiday Promo (XMAS20)"],
    ["-formats.", "Formats & Specs"],
    ["-value.", "Bundle Value"],
    ["-spec.", "Tech Specs"],
    ["-specs.", "Bundle Specs"],
    ["-ecosystem.", "Ecosystem"],
    ["-quickstart.", "Quick Start"],
    ["-20.", "Sheet Music"],
    ["-10.", "Inside Spread"],
  ];
  for (const [token, label] of roles) {
    if (low.includes(token)) return label;
  }
  const pieceMatch = low.match(/-piece-(\d+)\./);
  if (pieceMatch) return `Piece #${pieceMatch[1]}`;
  return `Gallery Asset ${idx + 1}`;
}

export function createVisualGrid(item, slides, { rootPrefix = "", onSelectSlide = null, headingTag = "h3" } = {}) {
  const section = document.createElement("section");
  section.className = "visual-grid-section";

  const heading = document.createElement(headingTag === "h2" ? "h2" : "h3");
  heading.textContent = `All Product Visual Assets (${slides.length})`;
  section.append(heading);

  const grid = document.createElement("div");
  grid.className = "visual-asset-grid";

  slides.forEach((relPath, idx) => {
    const fig = document.createElement("figure");
    fig.className = "visual-asset-tile";

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "visual-asset-preview";
    btn.setAttribute("aria-label", `Select visual ${idx + 1} of ${slides.length} for ${item.title}`);

    const img = document.createElement("img");
    img.src = `${rootPrefix}${relPath}`;
    img.alt = `${item.title} asset ${idx + 1}`;
    img.width = 320;
    img.height = 240;
    img.loading = "lazy";
    btn.append(img);
    if (onSelectSlide) btn.addEventListener("click", () => onSelectSlide(idx));

    const cap = document.createElement("figcaption");
    const lbl = document.createElement("span");
    lbl.textContent = `${idx + 1}. ${getAssetRoleLabel(relPath, idx)}`;
    const dl = document.createElement("a");
    dl.href = `${rootPrefix}${relPath}`;
    dl.target = "_blank";
    dl.rel = "noopener noreferrer";
    dl.setAttribute("download", "");
    dl.textContent = "Save";
    cap.append(lbl, dl);

    fig.append(btn, cap);
    grid.append(fig);
  });

  section.append(grid);
  return section;
}
