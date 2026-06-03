const ADMIN_TOKEN_KEY = "c2gno.admin.token";

const copy = {
  ko: {
    heroTitle: "Capture Moments, Treasure Memories",
    heroBody: "빛이 스치는 순간과 오래 남을 기억을 사진으로 남깁니다.",
    spotlightTitle: "랜덤하게 흘러가는 장면들",
    galleryTitle: "업로드한 모든 사진",
    galleryCopy: "SQLite 정렬 순서를 기반으로 사진만 보여줍니다.",
    endedTitle: "전체 사진",
    exhibitionPageTitle: "전체 전시",
    exhibitionPageCopy: "",
    exhibitionListTitle: "전시 목록",
    aboutTitle: "SUNGHOON KIM",
    aboutBody1: "기억은 사라지고 장면은 흐려집니다. 그래서 사진으로 순간을 붙잡고, 오래 남을 감각을 기록합니다.",
    aboutBody2: "영원한 기억은 없습니다. 그래서 기록이 필요합니다.",
    loading: "더 불러오는 중...",
    exhibitionFallback: "공개된 전시가 아직 없습니다.",
    lightboxLink: "전시 보기",
    adminDashboard: "대시보드",
    adminCreateExhibition: "새 전시",
    adminCreateExhibitionLong: "새 전시 만들기",
    adminUpload: "사진 업로드",
    adminRefresh: "새로고침",
    adminLogout: "로그아웃",
    adminEdit: "수정",
    adminDelete: "삭제",
    adminSave: "저장",
    statusActive: "진행 중",
    statusEnded: "종료",
    statusHidden: "숨김",
    closeMenu: "메뉴 닫기",
    openMenu: "메뉴 열기",
    uploadWait: "업로드 중...",
    uploadDone: "완료!",
    uploadErrorNoFile: "파일을 선택해주세요.",
    uploadErrorFailed: "업로드 실패",
    uploadErrorNetwork: "네트워크 오류",
    uploadInstructionDrop: "사진을 드래그하거나 클릭해서 선택",
    uploadInstructionSupport: "JPG, PNG, HEIC 지원 · 여러 장 선택 가능",
    uploadWithoutExhibition: "— 전시 없이 업로드 —",
  },
  en: {
    heroTitle: "Capture Moments, Treasure Memories",
    heroBody: "Hold fleeting moments and turn them into memories that stay.",
    spotlightTitle: "Drifting previews from the gallery",
    galleryTitle: "All uploaded photographs",
    galleryCopy: "Only photographs are shown, ordered by values stored in SQLite.",
    endedTitle: "All Photos",
    exhibitionPageTitle: "All Exhibitions",
    exhibitionPageCopy: "",
    exhibitionListTitle: "Exhibitions",
    aboutTitle: "SUNGHOON KIM",
    aboutBody1: "Memories fade and scenes soften. Photography is how I hold onto a moment and preserve what it felt like.",
    aboutBody2: "There are no eternal memories, so we need to record them.",
    loading: "Loading more...",
    exhibitionFallback: "No public exhibitions yet.",
    lightboxLink: "View Exhibition",
    adminDashboard: "Dashboard",
    adminCreateExhibition: "New Exhibition",
    adminCreateExhibitionLong: "Create Exhibition",
    adminUpload: "Upload Photos",
    adminRefresh: "Refresh",
    adminLogout: "Logout",
    adminEdit: "Edit",
    adminDelete: "Delete",
    adminSave: "Save Changes",
    statusActive: "Active",
    statusEnded: "Ended",
    statusHidden: "Hidden",
    closeMenu: "Close menu",
    openMenu: "Open menu",
    uploadWait: "Uploading...",
    uploadDone: "Done!",
    uploadErrorNoFile: "Please select a file.",
    uploadErrorFailed: "Upload failed",
    uploadErrorNetwork: "Network error",
    uploadInstructionDrop: "Drag or click to select photos",
    uploadInstructionSupport: "Supports JPG, PNG, HEIC · Multiple selection allowed",
    uploadWithoutExhibition: "— Upload without exhibition —",
  },
};

const state = {
  theme: localStorage.getItem("c2gno.theme") || "light",
  lang: localStorage.getItem("c2gno.lang") || "ko",
  cursor: null,
  exhausted: false,
  loading: false,
  feedItems: [],
  exhibitions: [],
  adminToken: localStorage.getItem(ADMIN_TOKEN_KEY) || "",
  adminIdentity: null,
  adminExhibitions: [],
  adminExhibitions: [],
};

const page = document.body.dataset.page || "";
let lastScrollY = 0;

// Prevent pinch-to-zoom on iOS devices
document.addEventListener("gesturestart", (e) => e.preventDefault(), { passive: false });

function qs(selector) {
  return document.querySelector(selector);
}

function qsa(selector) {
  return [...document.querySelectorAll(selector)];
}

function setText(selector, value) {
  const node = qs(selector);
  if (node) node.textContent = value;
}

function escapeHtml(value) {
  return String(value ?? "").replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
}

function currentCopy() {
  return copy[state.lang];
}

// Rich gradient palettes for placeholder images
const GRADIENTS = [
  ["#0f0c29", "#302b63", "#24243e"],
  ["#1a1a2e", "#16213e", "#0f3460"],
  ["#2d1b69", "#11998e", "#38ef7d"],
  ["#0f2027", "#203a43", "#2c5364"],
  ["#232526", "#414345", "#6e6e6e"],
  ["#1c1c1c", "#3d3d3d", "#5a5a5a"],
  ["#0d0d0d", "#1a1a1a", "#4a4a4a"],
  ["#141414", "#2e2e2e", "#888888"],
  ["#0a0a0a", "#1e1e1e", "#3c3c3c"],
  ["#111111", "#292929", "#555555"],
  ["#080808", "#181818", "#404040"],
  ["#0c0c0c", "#222222", "#484848"],
  ["#050505", "#151515", "#383838"],
  ["#0e0e0e", "#1f1f1f", "#424242"],
  ["#090909", "#1c1c1c", "#3a3a3a"],
];

let _gradientIndex = 0;
function placeholderImage(label, width = 900, height = 1200) {
  const palette = GRADIENTS[_gradientIndex % GRADIENTS.length];
  _gradientIndex++;
  const [c1, c2, c3] = palette;
  const isPortrait = height > width;
  const textY = isPortrait ? "52%" : "50%";
  const fontSize = Math.max(28, Math.round(Math.min(width, height) * 0.048));
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}">
    <defs>
      <linearGradient id="g${_gradientIndex}" x1="0" x2="1" y1="0" y2="1">
        <stop offset="0%" stop-color="${c1}" />
        <stop offset="50%" stop-color="${c2}" />
        <stop offset="100%" stop-color="${c3}" />
      </linearGradient>
      <filter id="noise"><feTurbulence type="fractalNoise" baseFrequency="0.65" numOctaves="3" stitchTiles="stitch"/><feColorMatrix type="saturate" values="0"/><feBlend in="SourceGraphic" mode="multiply" result="blend"/><feComposite in="blend" in2="SourceGraphic" operator="in"/></filter>
    </defs>
    <rect width="100%" height="100%" fill="url(#g${_gradientIndex})" />
    <rect width="100%" height="100%" fill="rgba(0,0,0,0.18)" filter="url(#noise)" />
    <text x="50%" y="${textY}" fill="rgba(255,255,255,0.82)" font-size="${fontSize}" text-anchor="middle" dominant-baseline="middle" font-family="-apple-system,BlinkMacSystemFont,sans-serif" font-weight="600" letter-spacing="0.04em">${label}</text>
  </svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

const mockPhotoSpecs = [];

function mockFeedItems() {
  return [];
}

function mockExhibitions() {
  return [];
}

function isStaticPreview() {
  // Static preview is only when opening the HTML file directly (file:// protocol)
  return window.location.protocol === "file:";
}

async function requestJson(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (options.auth && state.adminToken) {
    headers.set("Authorization", `Bearer ${state.adminToken}`);
  }
  const response = await fetch(path, {
    ...options,
    headers,
  });
  if (!response.ok) {
    let detail = "Request failed";
    try {
      const payload = await response.json();
      detail = payload.detail || detail;
    } catch {
      detail = response.statusText || detail;
    }
    throw new Error(detail);
  }
  if (response.status === 204) return null;
  return response.json();
}

function track(name, params = {}) {
  if (typeof window.gtag === "function") {
    window.gtag("event", name, params);
  }
}

function applyPreferences() {
  document.documentElement.dataset.theme = state.theme;
  document.documentElement.lang = state.lang;
  
  document.body.dataset.admin = state.adminIdentity ? "true" : "false";
  localStorage.setItem("c2gno.theme", state.theme);
  localStorage.setItem("c2gno.lang", state.lang);
  const t = currentCopy();

  setText("#spotlight-title", t.spotlightTitle);
  setText("#gallery-title", t.galleryTitle);
  setText("#gallery-copy", t.galleryCopy);
  setText("#ended-title", t.endedTitle);
  setText("#exhibition-page-title", t.exhibitionPageTitle);
  setText("#exhibition-page-copy", t.exhibitionPageCopy);
  setText("#exhibition-list-title", t.exhibitionListTitle);
  setText("#feed-sentinel", state.exhausted ? "" : t.loading);

  // Show/hide admin edit buttons
  const isAdmin = !!state.adminIdentity;

  const pageActionsContainer = qs("#exhibition-page-actions");
  if (pageActionsContainer) {
    if (isAdmin) {
      pageActionsContainer.innerHTML = `
        <div class="admin-inline-actions">
          <button type="button" class="toggle js-admin-create-exhibition">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"></path></svg>
            <span class="btn-text">${t.adminCreateExhibitionLong}</span>
          </button>
        </div>
      `;
    } else {
      pageActionsContainer.innerHTML = "";
    }
  }
  // Re-render exhibitions only when already rendered (language/theme switch)
  // Initial render is handled by loadPublicExhibitions() in init()
  if (state.exhibitions.length && qs("#exhibition-grid")?.children.length) {
    renderExhibitions(state.exhibitions);
  }
  renderAdminDock();
}

function setupIntro() {
  const overlay = qs("#intro-overlay");
  if (!overlay) return;
  const bottomControls = qs(".bottom-controls");
  if (sessionStorage.getItem("c2gno.intro.played")) {
    overlay.classList.add("hidden");
    setTimeout(() => overlay.remove(), 800);
    return;
  }
  // Hide bottom controls during intro
  if (bottomControls) bottomControls.style.opacity = "0";
  sessionStorage.setItem("c2gno.intro.played", "true");

  // Typography intro timing
  setTimeout(() => {
    overlay.classList.add("hidden");
    // Show bottom controls after intro fades out
    if (bottomControls) {
      bottomControls.style.transition = "opacity 0.6s ease";
      bottomControls.style.opacity = "1";
    }
    setTimeout(() => overlay.remove(), 900);
  }, 2400); // 2.4s matches the CSS animation duration
}

async function bootAnalytics() {
  const response = await requestJson("/api/public/config").catch(() => null);
  const ga4Id = response?.ga4_measurement_id;
  if (!ga4Id) return;
  const script = document.createElement("script");
  script.async = true;
  script.src = `https://www.googletagmanager.com/gtag/js?id=${ga4Id}`;
  document.head.appendChild(script);
  window.dataLayer = window.dataLayer || [];
  window.gtag = function gtag() {
    window.dataLayer.push(arguments);
  };
  window.gtag("js", new Date());
  window.gtag("config", ga4Id);
}

function titleForExhibition(exhibition) {
  return state.lang === "ko" ? exhibition.title_ko : exhibition.title_en;
}

function bodyForExhibition(exhibition) {
  return state.lang === "ko" ? exhibition.description_ko : exhibition.description_en;
}

function photoForExhibition(exhibition) {
  // 커버 사진(별표 지정)이 있으면 그것을 썸네일로 사용합니다.
  if (exhibition.cover_photo_id) {
    const cover = (exhibition.photos || []).find(p => p.id === exhibition.cover_photo_id);
    if (cover && (cover.thumb_url || cover.webp_url)) return cover;
  }
  // 커버 사진이 없으면 첫 번째 사용 가능한 사진을 보여줍니다.
  return (exhibition.photos || []).find((photo) => photo.thumb_url || photo.webp_url) || (exhibition.photos || [])[0] || null;
}

function buildExhibitionActions(exhibition) {
  if (!state.adminIdentity) return "";
  return `
    <div class="admin-card-actions">
      <button type="button" class="admin-mini-button js-admin-edit-exhibition" data-exhibition-id="${exhibition.id}">${currentCopy().adminEdit}</button>
      <button type="button" class="admin-mini-button danger js-admin-delete-exhibition" data-exhibition-id="${exhibition.id}" data-title="${escapeHtml(titleForExhibition(exhibition))}">${currentCopy().adminDelete}</button>
    </div>
  `;
}

function buildPhotoActions(photoId) {
  if (!state.adminIdentity) return "";
  return `
    <div class="admin-card-actions photo-actions">
      <button type="button" class="admin-mini-button danger js-admin-delete-photo" data-photo-id="${photoId}">${currentCopy().adminDelete}</button>
    </div>
  `;
}

function renderExhibitions(exhibitions) {
  const grid = qs("#exhibition-grid");
  if (!grid) return;
  if (!exhibitions.length) {
    grid.innerHTML = `<p style="color:var(--muted);padding:var(--sp-md) 0;">${currentCopy().exhibitionFallback}</p>`;
    return;
  }
  const statusLabel = (s) => s === "ACTIVE" ? currentCopy().statusActive : s === "ENDED" ? currentCopy().statusEnded : s === "HIDDEN" ? currentCopy().statusHidden : s;
  const items = exhibitions
    .map((exhibition) => {
      const cover = photoForExhibition(exhibition);
      const href = exhibition.status === "HIDDEN" ? "#" : `/exhibitions/${exhibition.slug}`;
      return `
        <article class="exhibition-card admin-manageable">
          ${buildExhibitionActions(exhibition)}
          <a class="exhibition-card-inner${exhibition.status === "HIDDEN" ? " is-hidden-exhibition" : ""}" href="${href}" ${exhibition.status === "HIDDEN" ? 'aria-disabled="true"' : ""}>
            <div class="exhibition-card-thumb">
              ${cover ? `<img src="${cover.thumb_url || cover.webp_url}" alt="${escapeHtml(titleForExhibition(exhibition))}" loading="lazy" />` : ""}
            </div>
            <div class="exhibition-card-body">
              <span class="status-pill ${exhibition.status.toLowerCase()}">
                <span class="status-pill-dot"></span>
                ${statusLabel(exhibition.status)}
              </span>
              <h3 class="exhibition-card-title">${escapeHtml(titleForExhibition(exhibition))}</h3>
              <p class="exhibition-card-desc">${escapeHtml(bodyForExhibition(exhibition) || exhibition.slug)}</p>
            </div>
          </a>
        </article>
      `;
    })
    .join("");
  grid.innerHTML = items;
}

function shuffle(items) {
  const result = [...items];
  for (let index = result.length - 1; index > 0; index -= 1) {
    const swapIndex = Math.floor(Math.random() * (index + 1));
    [result[index], result[swapIndex]] = [result[swapIndex], result[index]];
  }
  return result;
}

function renderCarousel(items) {
  const track = qs("#carousel-track");
  if (!track) return;
  const selection = shuffle(items).slice(0, 12);
  const doubled = [...selection, ...selection];
  track.innerHTML = doubled
    .map(
      (item) => `
      <article class="carousel-card">
        <img src="${item.photo.thumb_url || item.photo.webp_url}" alt="${escapeHtml(item.exhibition_title_ko)}" loading="lazy" />
      </article>
    `
    )
    .join("");

  // Wait for all images to load to calculate accurate track width for Safari/iOS
  const imgs = Array.from(track.querySelectorAll("img"));
  Promise.all(imgs.map(img => {
    return new Promise(resolve => {
      if (img.complete) {
        img.classList.add("loaded");
        resolve();
      } else {
        img.addEventListener("load", () => {
          img.classList.add("loaded");
          resolve();
        }, { once: true });
        img.addEventListener("error", resolve, { once: true });
      }
    });
  })).then(() => {
    const currentAnimation = track.style.animation;
    track.style.animation = 'none';
    void track.offsetWidth; // trigger reflow
    track.style.animation = currentAnimation || null;
  });
}

function openLightbox(item, direction) {
  const lightbox = qs("#lightbox");
  const image = qs("#lightbox-image");
  const meta = qs("#lightbox-meta");
  if (!lightbox || !image || !meta) return;
  image.src = item.photo.webp_url;
  image.alt = item.exhibition_title_ko;
  meta.innerHTML = `<p><a href="/exhibitions/${item.exhibition_slug}">${currentCopy().lightboxLink}</a></p>`;
  
  image.style.animation = '';
  
  const idx = state.feedItems.findIndex(i => i.photo.id === item.photo.id);
  const prevBtn = qs("#lightbox-prev");
  const nextBtn = qs("#lightbox-next");
  if (prevBtn) prevBtn.style.display = (idx <= 0) ? "none" : "";
  if (nextBtn) nextBtn.style.display = (idx === -1 || idx >= state.feedItems.length - 1) ? "none" : "";

  lightbox.classList.remove("hidden");
  track("open_lightbox", { exhibition_slug: item.exhibition_slug });
}

const masonryObserver = new ResizeObserver((entries) => {
  for (const entry of entries) {
    const card = entry.target.closest('.photo-item');
    if (card) setMasonrySpan(card);
  }
});

const revealObserver = new IntersectionObserver((entries, observer) => {
  entries.forEach((entry) => {
    if (entry.isIntersecting) {
      entry.target.classList.add("revealed");
      observer.unobserve(entry.target);
    }
  });
}, { threshold: 0.05, rootMargin: "0px 0px -20px 0px" });

function setMasonrySpan(card) {
  const grid = card.closest("#feed-grid");
  if (!grid) return;
  const rowHeight = 1; // grid-auto-rows: 1px
  const gapStr = window.getComputedStyle(grid).columnGap;
  const gap = gapStr === 'normal' ? 0 : (parseInt(gapStr, 10) || 16);
  
  // CRITICAL: Reset span to auto so the card expands to its natural height before measuring!
  card.style.gridRowEnd = 'auto';
  
  // Measure natural height
  const h = card.getBoundingClientRect().height;
  const mbStr = window.getComputedStyle(card).marginBottom;
  const mb = parseInt(mbStr, 10) || 0;
  
  // Calculate and apply required span
  const span = Math.ceil((h + mb + gap) / rowHeight);
  card.style.gridRowEnd = `span ${span}`;
}

function resizeMasonryItems() {
  const grid = qs("#feed-grid");
  if (!grid) return;
  grid.querySelectorAll(".photo-item").forEach(setMasonrySpan);
}

function renderFeed(items, replace = false) {
  const grid = qs("#feed-grid");
  if (!grid) return;
  if (replace) grid.innerHTML = "";
  const fragment = document.createDocumentFragment();
  items.forEach((item) => {
    const card = document.createElement("div");
    card.className = "photo-item admin-manageable";
    const title = escapeHtml(state.lang === "ko" ? item.exhibition_title_ko : item.exhibition_title_en);
    card.innerHTML = `
      ${buildPhotoActions(item.photo.id)}
      <img src="${item.photo.thumb_url || item.photo.webp_url}" alt="${title}" loading="lazy" />
      <div class="photo-overlay">
        <span class="photo-title">${title}</span>
      </div>
      <div class="photo-glare"></div>
    `;
    const img = card.querySelector("img");
    if (img) {
      img.addEventListener("load", () => {
        img.classList.add("loaded");
        setMasonrySpan(card);
      }, { once: true });
      masonryObserver.observe(img);
    }
    card.addEventListener("click", () => openLightbox(item));
    // Glare effect: track mouse position
    const glare = card.querySelector('.photo-glare');
    if (glare) {
      card.addEventListener('mousemove', (e) => {
        const rect = card.getBoundingClientRect();
        const x = ((e.clientX - rect.left) / rect.width) * 100;
        const y = ((e.clientY - rect.top) / rect.height) * 100;
        glare.style.background = `radial-gradient(circle at ${x}% ${y}%, rgba(255,255,255,0.25) 0%, rgba(255,255,255,0.1) 70%, transparent 100%)`;
        glare.style.opacity = '1';
      });
      card.addEventListener('mouseleave', () => {
        glare.style.opacity = '0';
      });
    }
    revealObserver.observe(card);
    fragment.appendChild(card);
  });
  grid.appendChild(fragment);
}

// Window resize fallback just in case
window.addEventListener("resize", () => {
  if (qs("#feed-grid")) resizeMasonryItems();
});

async function loadPublicExhibitions() {
  if (state.adminIdentity && page === "exhibition-index") {
    state.exhibitions = await requestJson("/api/admin/exhibitions", { auth: true }).catch(() => []);
  } else {
    state.exhibitions = await requestJson("/api/public/exhibitions").catch(() => []);
  }
  state.adminExhibitions = state.adminIdentity ? state.exhibitions : state.adminExhibitions;
  renderExhibitions(state.exhibitions);
}

async function loadFeed(reset = false) {
  if (!qs("#feed-grid")) return;
  if (reset) {
    state.cursor = null;
    state.exhausted = false;
    state.loading = false;
    state.feedItems = [];
    renderFeed([], true);
  }
  if (state.loading || state.exhausted) return;
  state.loading = true;
  const cursor = state.cursor ? `?cursor=${state.cursor}` : "";
  const payload = await requestJson(`/api/public/feed${cursor}`).catch(() => ({
    items: [],
    next_cursor: null,
  }));
  // Deduplicate by photo id to prevent double-render on observer re-trigger
  const existingIds = new Set(state.feedItems.map((i) => i.photo.id));
  const newItems = payload.items.filter((i) => !existingIds.has(i.photo.id));
  state.feedItems = [...state.feedItems, ...newItems];
  if (newItems.length) renderFeed(newItems);
  // Carousel is handled separately on home page; only update here for non-home pages
  if (page !== "home") renderCarousel(state.feedItems);
  state.cursor = payload.next_cursor;
  state.exhausted = !payload.next_cursor;
  state.loading = false;
  const sentinel = qs("#feed-sentinel");
  if (sentinel) sentinel.style.display = state.exhausted ? "none" : "block";
}

function setupFeedObserver() {
  const sentinel = qs("#feed-sentinel");
  if (!sentinel) return;
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) loadFeed();
    });
  });
  observer.observe(sentinel);
}

function setupRevealHeader() {
  const header = qs(".site-header");
  if (!header) return;
  lastScrollY = window.scrollY;
  const bottomControls = qs(".bottom-controls");
  window.addEventListener(
    "scroll",
    () => {
      const currentY = window.scrollY;
      document.body.classList.toggle("header-scrolled", currentY > 24);
      if (currentY <= 24) {
        document.body.classList.remove("header-hidden");
        if (bottomControls) bottomControls.classList.remove("controls-hidden");
      } else if (currentY > lastScrollY + 4) {
        if (page !== "home") {
          document.body.classList.add("header-hidden");
        }
        if (bottomControls) bottomControls.classList.add("controls-hidden");
      } else if (currentY < lastScrollY - 10) {
        document.body.classList.remove("header-hidden");
        if (bottomControls) bottomControls.classList.remove("controls-hidden");
      }
      lastScrollY = currentY;
    },
    { passive: true }
  );
  document.body.classList.toggle("header-scrolled", window.scrollY > 24);
}

function ensureAdminShell() {
  if (qs("#admin-modal")) return;
  const shell = document.createElement("div");
  shell.innerHTML = `
    <div id="admin-modal" class="admin-modal hidden" aria-hidden="true">
      <div class="admin-modal-backdrop" data-admin-close="true"></div>
      <div class="admin-modal-dialog">
        <button type="button" class="admin-modal-close" data-admin-close="true" aria-label="${currentCopy().closeMenu}">
          <svg width="14" height="14" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M1 1L17 17M17 1L1 17" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>
        </button>
        <div id="admin-modal-content"></div>
      </div>
    </div>
  `;
  document.body.appendChild(shell.firstElementChild);
}

function openAdminModal(title, body) {
  ensureAdminShell();
  const modal = qs("#admin-modal");
  const content = qs("#admin-modal-content");
  content.innerHTML = `
    <header class="admin-modal-header">
      <p class="eyebrow">Admin Mode</p>
      <h2>${escapeHtml(title)}</h2>
    </header>
    ${body}
  `;
  modal.classList.remove("hidden");
  modal.setAttribute("aria-hidden", "false");
}

function closeAdminModal() {
  const modal = qs("#admin-modal");
  if (!modal) return;
  modal.classList.add("hidden");
  modal.setAttribute("aria-hidden", "true");
}

function renderAdminDock() {
  qs("#admin-dock")?.remove();
  if (!state.adminIdentity) return;
  const dock = document.createElement("div");
  dock.id = "admin-dock";
  dock.className = "admin-dock";
  dock.innerHTML = `
    <div class="admin-dock-copy">
      <strong>Admin Mode</strong>
      <span>${escapeHtml(state.adminIdentity.email)}</span>
    </div>
    <div class="admin-dock-separator"></div>
    <div class="admin-dock-actions">
      <a href="/admin/dashboard.html" class="admin-dock-btn" style="text-decoration:none;">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none"><rect x="3" y="3" width="7" height="7" rx="1" stroke="currentColor" stroke-width="2"/><rect x="14" y="3" width="7" height="7" rx="1" stroke="currentColor" stroke-width="2"/><rect x="14" y="14" width="7" height="7" rx="1" stroke="currentColor" stroke-width="2"/><rect x="3" y="14" width="7" height="7" rx="1" stroke="currentColor" stroke-width="2"/></svg>
        ${currentCopy().adminDashboard}
      </a>
      <button type="button" class="admin-dock-btn js-admin-create-exhibition">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none"><path d="M12 5v14M5 12h14" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/></svg>
        ${currentCopy().adminCreateExhibition}
      </button>
      <button type="button" class="admin-dock-btn js-admin-open-upload">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="17 8 12 3 7 8" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="3" x2="12" y2="15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
        ${currentCopy().adminUpload}
      </button>
      <button type="button" class="admin-dock-btn js-admin-refresh">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none"><path d="M1 4v6h6M23 20v-6h-6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M20.49 9A9 9 0 0 0 5.64 5.64L1 10m22 4-4.64 4.36A9 9 0 0 1 3.51 15" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
        ${currentCopy().adminRefresh}
      </button>
      <div class="admin-dock-separator"></div>
      <button type="button" class="admin-dock-btn danger js-admin-logout">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
        ${currentCopy().adminLogout}
      </button>
    </div>
  `;
  document.body.appendChild(dock);
}

function exhibitionFormHtml(exhibition) {
  const current = exhibition || {
    title_ko: "",
    title_en: "",
    description_ko: "",
    description_en: "",
    slug: "",
    status: "HIDDEN",
    sort_order: "",
  };
  return `
    <form id="admin-exhibition-form" class="admin-form" data-exhibition-id="${exhibition?.id || ""}">
      <div class="admin-form-row">
        <div class="admin-field">
          <label class="admin-field-label">Title (KO)</label>
          <input class="admin-field-input" name="title_ko" value="${escapeHtml(current.title_ko)}" placeholder="${state.lang === 'ko' ? '한국어 제목' : 'Korean title'}" required />
        </div>
        <div class="admin-field">
          <label class="admin-field-label">Title (EN)</label>
          <input class="admin-field-input" name="title_en" value="${escapeHtml(current.title_en)}" placeholder="English title" required />
        </div>
      </div>
      <div class="admin-form-row triple">
        <div class="admin-field">
          <label class="admin-field-label">Slug</label>
          <input class="admin-field-input" name="slug" value="${escapeHtml(current.slug)}" placeholder="my-exhibition" pattern="^[a-z0-9]+(?:-[a-z0-9]+)*$" required />
        </div>
        <div class="admin-field">
          <label class="admin-field-label">Status</label>
          <select class="admin-field-input" name="status">
            ${["ACTIVE", "ENDED", "HIDDEN"].map((s) => `<option value="${s}" ${current.status === s ? "selected" : ""}>${s}</option>`).join("")}
          </select>
        </div>
        <div class="admin-field">
          <label class="admin-field-label">Show in Gallery</label>
          <select class="admin-field-input" name="show_in_gallery">
            <option value="true" ${current.show_in_gallery !== false ? "selected" : ""}>Yes</option>
            <option value="false" ${current.show_in_gallery === false ? "selected" : ""}>No</option>
          </select>
        </div>
      </div>
      <div class="admin-form-row">
        <div class="admin-field">
          <label class="admin-field-label">Sort Order</label>
          <input class="admin-field-input" name="sort_order" type="number" min="0" value="${escapeHtml(String(current.sort_order))}" placeholder="${state.lang === 'ko' ? '자동' : 'Auto'}" required />
        </div>
      </div>
      <div class="admin-form-row">
        <div class="admin-field">
          <label class="admin-field-label">Description (KO)</label>
          <textarea class="admin-field-input" name="description_ko" rows="3" placeholder="${state.lang === 'ko' ? '한국어 설명' : 'Korean description'}">${escapeHtml(current.description_ko)}</textarea>
        </div>
        <div class="admin-field">
          <label class="admin-field-label">Description (EN)</label>
          <textarea class="admin-field-input" name="description_en" rows="3" placeholder="English description">${escapeHtml(current.description_en)}</textarea>
        </div>
      </div>
      <div class="admin-form-actions">
        <button type="submit" class="admin-btn-primary">${exhibition ? currentCopy().adminSave : currentCopy().adminCreateExhibitionLong}</button>
      </div>
    </form>
  `;
}

function uploadFormHtml(preselectedExhibitionId) {
  const exhibitions = state.adminExhibitions.length ? state.adminExhibitions : state.exhibitions;
  const exhibitionOptions = exhibitions.map((ex) =>
    `<option value="${ex.id}" ${String(ex.id) === String(preselectedExhibitionId) ? 'selected' : ''}>${escapeHtml(titleForExhibition(ex))} (${ex.status})</option>`
  ).join("");
  return `
    <form id="admin-upload-form" class="admin-form">
      <div class="admin-form-row">
        <div class="admin-form-group">
          <label>Exhibition <span style="color:var(--muted);font-weight:400">(${state.lang === 'ko' ? '선택 사항' : 'Optional'})</span></label>
          <select name="exhibition_id">
            <option value="">${currentCopy().uploadWithoutExhibition}</option>
            ${exhibitionOptions}
          </select>
        </div>
      </div>
      <div class="admin-upload-drop" id="admin-upload-drop">
        <svg width="32" height="32" viewBox="0 0 24 24" fill="none"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/><polyline points="17 8 12 3 7 8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="3" x2="12" y2="15" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
        <p>${currentCopy().uploadInstructionDrop}</p>
        <span>${currentCopy().uploadInstructionSupport}</span>
        <input id="admin-upload-input" name="files" type="file" accept="image/*" multiple required style="position:absolute;inset:0;opacity:0;cursor:pointer;" />
      </div>
      <div id="admin-upload-preview" class="admin-upload-preview"></div>
      <div id="admin-upload-progress-wrap" style="display:none;margin-bottom:16px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
          <span style="font-size:12px;font-weight:600;color:var(--muted);">Uploading...</span>
          <span id="admin-upload-progress-label" style="font-size:12px;font-weight:700;color:var(--ink);">0%</span>
        </div>
        <div style="height:4px;background:var(--surface-2);border-radius:100px;overflow:hidden;">
          <div id="admin-upload-progress-bar" style="height:100%;width:0%;background:var(--ink);border-radius:100px;transition:width 0.2s ease;"></div>
        </div>
      </div>
      <div class="admin-form-actions">
        <button type="submit" class="admin-btn-primary">${currentCopy().adminUpload}</button>
      </div>
    </form>
  `;
}

async function loadSiteContent() {
  // Not used anymore. Admin editing removed.
}

function contentFormHtml(section) {
  return "";
}

async function submitContentForm(form) {
}

async function verifyAdminSession() {
  if (!state.adminToken) {
    state.adminIdentity = null;
    return;
  }
  try {
    state.adminIdentity = await requestJson("/api/admin/me", { auth: true });
  } catch {
    state.adminIdentity = null;
    state.adminToken = "";
    localStorage.removeItem(ADMIN_TOKEN_KEY);
  }
}

async function handleAdminLoginSubmit(form) {
  const formData = new FormData(form);
  const payload = {
    email: formData.get("email"),
    password: formData.get("password"),
  };
  const result = await requestJson("/api/admin/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  state.adminToken = result.access_token;
  localStorage.setItem(ADMIN_TOKEN_KEY, state.adminToken);
  await verifyAdminSession();
  closeAdminModal();
  await refreshAdminViews();
}

function openLoginModal() {
  openAdminModal(
    "Admin Login",
    `
      <form id="admin-login-form" class="admin-form">
        <div class="admin-form-row">
          <div class="admin-field">
            <label class="admin-field-label">Email</label>
            <input class="admin-field-input" name="email" type="email" placeholder="admin@example.com" autocomplete="email" required />
          </div>
        </div>
        <div class="admin-form-row">
          <div class="admin-field">
            <label class="admin-field-label">Password</label>
            <input class="admin-field-input" name="password" type="password" placeholder="••••••••" autocomplete="current-password" required />
          </div>
        </div>
        <div class="admin-form-actions">
          <button type="submit" class="admin-btn-primary">Sign In</button>
        </div>
      </form>
    `
  );
}

function openExhibitionModal(exhibition) {
  openAdminModal(exhibition ? "Edit Exhibition" : "Create Exhibition", exhibitionFormHtml(exhibition));
}

async function openUploadModal(preselectedExhibitionId) {
  if (!state.adminExhibitions.length) {
    state.adminExhibitions = await requestJson("/api/admin/exhibitions", { auth: true }).catch(() => []);
  }
  openAdminModal("Upload Photos", uploadFormHtml(preselectedExhibitionId));
  // File preview on selection
  const input = document.getElementById("admin-upload-input");
  const preview = document.getElementById("admin-upload-preview");
  if (input && preview) {
    input.addEventListener("change", () => {
      preview.innerHTML = "";
      [...input.files].forEach((file) => {
        const url = URL.createObjectURL(file);
        const img = document.createElement("img");
        img.src = url;
        img.alt = file.name;
        preview.appendChild(img);
      });
    });
  }
}

async function submitExhibitionForm(form) {
  const formData = new FormData(form);
  const payload = Object.fromEntries(formData.entries());
  if (payload.sort_order) {
    payload.sort_order = Number(payload.sort_order);
  } else {
    delete payload.sort_order;
  }
  payload.show_in_gallery = payload.show_in_gallery === "true";
  const exhibitionId = form.dataset.exhibitionId;
  const path = exhibitionId ? `/api/admin/exhibitions/${exhibitionId}` : "/api/admin/exhibitions";
  const method = exhibitionId ? "PATCH" : "POST";
  await requestJson(path, {
    method,
    auth: true,
    body: JSON.stringify(payload),
  });
  closeAdminModal();
  await refreshAdminViews();
}

function submitUploadForm(form) {
  return new Promise((resolve, reject) => {
    const exhibitionId = form.querySelector('[name="exhibition_id"]')?.value || "";
    const files = form.querySelector('[name="files"]').files;
    if (!files.length) { reject(new Error(currentCopy().uploadErrorNoFile)); return; }

    const formData = new FormData();
    [...files].forEach((file) => formData.append("files", file));
    const endpoint = exhibitionId
      ? `/api/admin/exhibitions/${exhibitionId}/photos`
      : `/api/admin/photos`;

    // Show progress bar
    const progressWrap = document.getElementById("admin-upload-progress-wrap");
    const progressBar = document.getElementById("admin-upload-progress-bar");
    const progressLabel = document.getElementById("admin-upload-progress-label");
    const submitBtn = form.querySelector('[type="submit"]');
    if (progressWrap) progressWrap.style.display = "block";
    if (submitBtn) submitBtn.disabled = true;

    const xhr = new XMLHttpRequest();
    xhr.open("POST", endpoint);
    xhr.setRequestHeader("Authorization", `Bearer ${state.adminToken}`);

    xhr.upload.addEventListener("progress", (e) => {
      if (!e.lengthComputable) return;
      const pct = Math.round((e.loaded / e.total) * 100);
      if (progressBar) progressBar.style.width = `${pct}%`;
      if (progressLabel) progressLabel.textContent = `${pct}%`;
    });

    xhr.addEventListener("load", () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        if (progressBar) progressBar.style.width = "100%";
        if (progressLabel) progressLabel.textContent = currentCopy().uploadDone;
        setTimeout(async () => {
          closeAdminModal();
          await refreshAdminViews();
          resolve();
        }, 600);
      } else {
        try {
          const err = JSON.parse(xhr.responseText);
          reject(new Error(err.detail || currentCopy().uploadErrorFailed));
        } catch { reject(new Error(currentCopy().uploadErrorFailed)); }
        if (submitBtn) submitBtn.disabled = false;
      }
    });

    xhr.addEventListener("error", () => {
      reject(new Error(currentCopy().uploadErrorNetwork));
      if (submitBtn) submitBtn.disabled = false;
    });

    xhr.send(formData);
  });
}

async function refreshAdminViews() {
  applyPreferences();
  if (page === "exhibition-index") {
    await loadPublicExhibitions();
  }
  if (page === "gallery") {
    await loadFeed(true);
  }
}

async function deleteExhibition(exhibitionId, title) {
  const msg = state.lang === "ko" 
    ? `'${title}' 전시를 삭제할까요? 사진도 함께 삭제됩니다.`
    : `Delete '${title}'? All photos inside will be deleted.`;
  if (!window.confirm(msg)) return;
  await requestJson(`/api/admin/exhibitions/${exhibitionId}`, {
    method: "DELETE",
    auth: true,
  });
  await refreshAdminViews();
}

async function deletePhoto(photoId) {
  if (!window.confirm(state.lang === "ko" ? "이 사진을 삭제할까요?" : "Delete this photo?")) return;
  await requestJson(`/api/admin/photos/${photoId}`, {
    method: "DELETE",
    auth: true,
  });
  state.feedItems = state.feedItems.filter((item) => item.photo.id !== photoId);
  renderFeed(state.feedItems, true);
  renderCarousel(state.feedItems);
}

function exhibitionById(exhibitionId) {
  return [...state.adminExhibitions, ...state.exhibitions].find((item) => item.id === Number(exhibitionId));
}


function setupHamburger() {
  const btn = qs("#hamburger");
  const nav = qs("#site-nav");
  if (!btn || !nav) return;

  function openMenu() {
    document.body.classList.add("nav-open");
    btn.setAttribute("aria-expanded", "true");
    btn.setAttribute("aria-label", currentCopy().closeMenu);
  }
  function closeMenu() {
    document.body.classList.remove("nav-open");
    btn.setAttribute("aria-expanded", "false");
    btn.setAttribute("aria-label", currentCopy().openMenu);
  }
  function toggleMenu() {
    if (document.body.classList.contains("nav-open")) closeMenu();
    else openMenu();
  }

  btn.addEventListener("click", toggleMenu);

  // Close when a nav link is clicked
  nav.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", closeMenu);
  });

  // Close on Escape key
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.body.classList.contains("nav-open")) closeMenu();
  });

  // Close when clicking outside nav/hamburger on overlay
  document.addEventListener("click", (e) => {
    if (
      document.body.classList.contains("nav-open") &&
      !e.target.closest("#site-nav") &&
      !e.target.closest("#hamburger")
    ) {
      closeMenu();
    }
  });
}

function setupGlobalActions() {
  qs("#theme-toggle")?.addEventListener("click", () => {
    state.theme = state.theme === "light" ? "dark" : "light";
    applyPreferences();
  });
  qs("#lang-toggle")?.addEventListener("click", () => {
    state.lang = state.lang === "ko" ? "en" : "ko";
    applyPreferences();
  });
  // Lightbox close
  function closeLightbox() {
    qs("#lightbox")?.classList.add("hidden");
  }

  qs("#close-lightbox")?.addEventListener("click", closeLightbox);
  qs("#lightbox")?.addEventListener("click", (event) => {
    if (event.target === qs("#lightbox")) closeLightbox();
  });

  // Lightbox prev/next
  qs("#lightbox-prev")?.addEventListener("click", () => {
    if (!state.feedItems.length) return;
    const img = qs("#lightbox-image");
    const currentSrc = img?.src || "";
    // img.src is absolute URL; webp_url may be relative — compare by suffix
    const idx = state.feedItems.findIndex((i) => currentSrc.endsWith(i.photo.webp_url));
    if (idx > 0) openLightbox(state.feedItems[idx - 1], 'prev');
  });
  qs("#lightbox-next")?.addEventListener("click", () => {
    if (!state.feedItems.length) return;
    const img = qs("#lightbox-image");
    const currentSrc = img?.src || "";
    const idx = state.feedItems.findIndex((i) => currentSrc.endsWith(i.photo.webp_url));
    if (idx >= 0 && idx < state.feedItems.length - 1) openLightbox(state.feedItems[idx + 1], 'next');
  });

  // Keyboard: Esc to close, arrow keys to navigate
  document.addEventListener("keydown", (event) => {
    const lightbox = qs("#lightbox");
    if (!lightbox || lightbox.classList.contains("hidden")) return;
    if (event.key === "Escape") closeLightbox();
    if (event.key === "ArrowLeft") qs("#lightbox-prev")?.click();
    if (event.key === "ArrowRight") qs("#lightbox-next")?.click();
  });

  // Touch Swipe Gestures for Lightbox
  let touchStartX = 0;
  let touchStartY = 0;
  const lightboxEl = qs("#lightbox");
  if (lightboxEl) {
    lightboxEl.addEventListener("touchstart", (e) => {
      touchStartX = e.touches[0].clientX;
      touchStartY = e.touches[0].clientY;
    }, { passive: true });

    lightboxEl.addEventListener("touchend", (e) => {
      const touchEndX = e.changedTouches[0].clientX;
      const touchEndY = e.changedTouches[0].clientY;
      const diffX = touchEndX - touchStartX;
      const diffY = touchEndY - touchStartY;

      // Ensure the swipe is horizontal and meets a minimum swipe threshold (50px)
      if (Math.abs(diffX) > 50 && Math.abs(diffX) > Math.abs(diffY)) {
        if (diffX > 0) {
          // Swipe Right -> Show Prev Image
          qs("#lightbox-prev")?.click();
        } else {
          // Swipe Left -> Show Next Image
          qs("#lightbox-next")?.click();
        }
      }
    }, { passive: true });
  }

  document.addEventListener("click", async (event) => {
    const closeTrigger = event.target.closest("[data-admin-close]");
    if (closeTrigger) {
      closeAdminModal();
      return;
    }
    const editContentBtn = event.target.closest(".js-edit-content");
    if (editContentBtn) {
      const section = editContentBtn.dataset.section;
      openAdminModal(section === "home" ? "Edit Home Text" : "Edit About Text", contentFormHtml(section));
      return;
    }

    const button = event.target.closest(
      ".js-admin-create-exhibition, .js-admin-edit-exhibition, .js-admin-delete-exhibition, .js-admin-open-upload, .js-admin-refresh, .js-admin-logout, .js-admin-delete-photo"
    );
    if (!button) return;
    try {
      if (button.classList.contains("js-admin-create-exhibition")) {
        openExhibitionModal(null);
      } else if (button.classList.contains("js-admin-edit-exhibition")) {
        openExhibitionModal(exhibitionById(button.dataset.exhibitionId));
      } else if (button.classList.contains("js-admin-delete-exhibition")) {
        await deleteExhibition(button.dataset.exhibitionId, button.dataset.title || (state.lang === 'ko' ? "전시" : "Exhibition"));
      } else if (button.classList.contains("js-admin-open-upload")) {
        await openUploadModal();
      } else if (button.classList.contains("js-admin-refresh")) {
        await refreshAdminViews();
      } else if (button.classList.contains("js-admin-logout")) {
        state.adminToken = "";
        state.adminIdentity = null;
        state.adminExhibitions = [];
        localStorage.removeItem(ADMIN_TOKEN_KEY);
        await refreshAdminViews();
      } else if (button.classList.contains("js-admin-delete-photo")) {
        await deletePhoto(Number(button.dataset.photoId));
      }
    } catch (error) {
      window.alert(error.message);
    }
  });

  document.addEventListener("submit", async (event) => {
    if (event.target.matches("#admin-login-form")) {
      event.preventDefault();
      try {
        await handleAdminLoginSubmit(event.target);
      } catch (error) {
        window.alert(error.message);
      }
    }
    if (event.target.matches("#admin-exhibition-form")) {
      event.preventDefault();
      try {
        await submitExhibitionForm(event.target);
      } catch (error) {
        window.alert(error.message);
      }
    }
    if (event.target.matches("#admin-upload-form")) {
      event.preventDefault();
      try {
        await submitUploadForm(event.target);
      } catch (error) {
        window.alert(error.message);
      }
    }
    if (event.target.matches("#admin-content-form")) {
      event.preventDefault();
      try {
        await submitContentForm(event.target);
      } catch (error) {
        window.alert(error.message);
      }
    }
  });

  let footerClickCount = 0;
  let footerClickTimer = null;
  const footerInner = qs(".footer-inner");
  if (footerInner) {
    footerInner.addEventListener("click", () => {
      if (state.adminIdentity) return;
      footerClickCount++;
      clearTimeout(footerClickTimer);
      if (footerClickCount >= 5) {
        footerClickCount = 0;
        openLoginModal();
      } else {
        footerClickTimer = setTimeout(() => {
          footerClickCount = 0;
        }, 500);
      }
    });
  }
}

async function init() {
  applyPreferences();
  setupIntro();
  setupHamburger();
  setupGlobalActions();
  setupRevealHeader();
  ensureAdminShell();
  await verifyAdminSession();
  applyPreferences();
  bootAnalytics();
  await loadSiteContent();
  await loadPublicExhibitions();
  if (page !== "home") {
    await loadFeed();
    setupFeedObserver();
  }

  // Home page: load real gallery photos for carousel — always use real API data
  if (page === "home" && qs("#carousel-track")) {
    try {
      const data = await requestJson("/api/public/feed?limit=40");
      if (data && data.items && data.items.length > 0) {
        renderCarousel(data.items);
      }
      // If no photos yet, carousel stays empty (no mock fallback)
    } catch (e) {
      // Network error: leave carousel empty rather than show fake photos
      console.warn("Carousel: could not load feed", e);
    }
  }

  if (isStaticPreview()) {
    state.adminToken = "";
    state.adminIdentity = null;
  }

  // Page transition: intercept internal nav links for fade-out effect
  document.addEventListener("click", (e) => {
    const anchor = e.target.closest("a[href]");
    if (!anchor) return;
    const href = anchor.getAttribute("href");
    // Skip: external, mailto, hash-only, new-tab, admin actions, navbar links
    if (
      !href ||
      href.startsWith("mailto:") ||
      href.startsWith("#") ||
      href.startsWith("http") ||
      anchor.target === "_blank" ||
      anchor.hasAttribute("data-admin-close") ||
      anchor.closest("#site-nav") ||
      anchor.closest(".site-header")
    ) return;
    e.preventDefault();
    document.body.classList.add("page-leaving");
    setTimeout(() => { window.location.href = href; }, 260);
  });
}

init();
