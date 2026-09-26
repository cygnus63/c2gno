import { localStore, sessionStore } from "./storage.js?v=20260927";
import { revealExhibition } from "./exhibition-entry.js?v=20260924visible";
import { setMasonrySpan, flushMasonry, imageDimensions } from "./masonry.js?v=20260921c";
import { clearReveals } from "./reveal.js?v=20260921c";
import { showNotice, clearNotice } from "./status.js";
import { fetchJson, hasAccessTokenCookieMarker } from "./request.js?v=20260927";
import "./dialogs.js";
import { COUNTRY_DATA } from "./countries.js?v=20260914";

localStore.removeItem("c2gno.admin.token");
const slug = document.body.dataset.slug;

const state = {
  theme: document.documentElement.dataset.theme === "dark" ? "dark" : "light",
  lang: localStore.getItem("c2gno.lang") || "ko",
  adminIdentity: null,
  exhibition: null,
  editMode: localStore.getItem("c2gno.admin.editMode") === "true",
};

const t = {
  ko: {
    statusActive: "진행 중", statusEnded: "종료", statusHidden: "비공개",
    uploadDrop: "사진을 드래그하거나 클릭해서 선택",
    uploadSupport: "JPG, JPEG, PNG 지원 · 여러 장 선택 가능",
    errNoFile: "파일을 선택해주세요.",
    uploadDone: "완료!",
    errUploadFail: "업로드 실패",
    errNetwork: "네트워크 오류",
    confirmDelPhoto: "이 사진을 삭제할까요?",
    confirmDelExh: "이 전시를 삭제할까요?",
    notFound: "전시를 찾을 수 없습니다.",
    adminEditExhibition: "전시 수정",
    adminUploadPhotos: "사진 업로드",
    adminDelete: "삭제",
    adminSave: "저장",
    adminMode: "관리자 모드",
    adminLogin: "관리자 로그인",
    adminSignIn: "로그인",
    fieldEmail: "이메일",
    fieldPassword: "비밀번호",
    fieldTitleKo: "한글 제목",
    fieldTitleEn: "영문 제목",
    fieldSlug: "URL 경로",
    fieldStatus: "상태",
    fieldGallery: "갤러리 표시",
    fieldSortOrder: "정렬 순서",
    fieldDescriptionKo: "한글 설명",
    fieldDescriptionEn: "영문 설명",
    valueShow: "표시",
    valueHide: "숨김",
    uploadWait: "업로드 중...",
    closeMenu: "메뉴 닫기", openMenu: "메뉴 열기",
    close: "닫기", prev: "이전", next: "다음"
  },
  en: {
    statusActive: "Active", statusEnded: "Ended", statusHidden: "Hidden",
    uploadDrop: "Drag or click to select photos",
    uploadSupport: "Supports JPG, JPEG, PNG · Multiple selection allowed",
    errNoFile: "Please select a file.",
    uploadDone: "Done!",
    errUploadFail: "Upload failed",
    errNetwork: "Network error",
    confirmDelPhoto: "Delete this photo?",
    confirmDelExh: "Delete this exhibition?",
    notFound: "Exhibition not found.",
    adminEditExhibition: "Edit Exhibition",
    adminUploadPhotos: "Upload Photos",
    adminDelete: "Delete",
    adminSave: "Save Changes",
    adminMode: "Admin Mode",
    adminLogin: "Admin login",
    adminSignIn: "Sign in",
    fieldEmail: "Email",
    fieldPassword: "Password",
    fieldTitleKo: "Korean Title",
    fieldTitleEn: "English Title",
    fieldSlug: "URL Slug",
    fieldStatus: "Status",
    fieldGallery: "Show in Gallery",
    fieldSortOrder: "Sort Order",
    fieldDescriptionKo: "Korean Description",
    fieldDescriptionEn: "English Description",
    valueShow: "Show",
    valueHide: "Hide",
    uploadWait: "Uploading...",
    closeMenu: "Close menu", openMenu: "Open menu",
    close: "Close", prev: "Previous", next: "Next"
  }
};
const i18n = () => t[state.lang] || t.ko;

const statusLabel = (s) => s === "ACTIVE" ? i18n().statusActive : s === "ENDED" ? i18n().statusEnded : s === "HIDDEN" ? i18n().statusHidden : s;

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

let lastScrollY = 0;

// Prevent pinch-to-zoom on iOS devices (except inside lightbox)
document.addEventListener("gesturestart", (e) => {
  if (!e.target.closest || !e.target.closest("#lightbox")) e.preventDefault();
}, { passive: false });

function qs(selector) {
  return document.querySelector(selector);
}

function escapeHtml(value) {
  return String(value ?? "").replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
}

function applyPreferences() {
  document.documentElement.dataset.theme = state.theme;
  document.documentElement.style.colorScheme = state.theme;
  document.documentElement.style.background = state.theme === "dark" ? "#0a0a0c" : "#faf9f6";
  const themeColor = document.querySelector('meta[name="theme-color"]');
  if (themeColor) themeColor.content = document.documentElement.style.background;
  document.body.dataset.admin = state.adminIdentity ? "true" : "false";
  document.body.dataset.adminEdit = (state.adminIdentity && state.editMode) ? "true" : "false";
  renderAdminDock();
}

function renderAdminDock() {
  qs("#admin-dock")?.remove();
  if (!state.adminIdentity) return;
  const dock = document.createElement("div");
  dock.id = "admin-dock";
  dock.className = `admin-dock ${state.editMode ? "is-active" : "is-preview"}`;
  if (!state.editMode) {
    dock.innerHTML = `
      <div class="admin-dock-copy">
        <strong>Admin</strong>
        <span class="admin-preview-label">${state.lang === 'ko' ? '보기 모드' : 'Preview Mode'}</span>
      </div>
      <div class="admin-dock-separator"></div>
      <button type="button" class="admin-dock-btn admin-mode-toggle js-admin-mode-toggle" title="Enable Edit Mode">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"></path><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"></path></svg>
        <span>${state.lang === 'ko' ? '편집 모드 ON' : 'Edit Mode ON'}</span>
      </button>
    `;
  } else {
    dock.innerHTML = `
      <div class="admin-dock-copy">
        <strong>${i18n().adminMode}</strong>
        <span>${escapeHtml(state.adminIdentity.email)}</span>
      </div>
      <div class="admin-dock-separator"></div>
      <div class="admin-dock-actions">
        <button type="button" class="admin-dock-btn active admin-mode-toggle js-admin-mode-toggle" title="Disable Edit Mode">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"></path><circle cx="12" cy="12" r="3"></circle></svg>
          <span>${state.lang === 'ko' ? '편집 OFF' : 'Edit OFF'}</span>
        </button>
        <a href="/admin/dashboard.html" class="admin-dock-btn" style="text-decoration:none;">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none"><rect x="3" y="3" width="7" height="7" rx="1" stroke="currentColor" stroke-width="2"/><rect x="14" y="3" width="7" height="7" rx="1" stroke="currentColor" stroke-width="2"/><rect x="14" y="14" width="7" height="7" rx="1" stroke="currentColor" stroke-width="2"/><rect x="3" y="14" width="7" height="7" rx="1" stroke="currentColor" stroke-width="2"/></svg>
          ${state.lang === 'ko' ? '대시보드' : 'Dashboard'}
        </a>
        <button type="button" class="admin-dock-btn js-admin-edit-exhibition">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path></svg>
          ${i18n().adminEditExhibition}
        </button>
        <button type="button" class="admin-dock-btn js-admin-upload">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="17 8 12 3 7 8" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="3" x2="12" y2="15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
          ${i18n().adminUploadPhotos}
        </button>
        <div class="admin-dock-separator"></div>
        <button type="button" class="admin-dock-btn danger js-admin-logout">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
          ${state.lang === 'ko' ? '로그아웃' : 'Logout'}
        </button>
      </div>
    `;
  }
  document.body.appendChild(dock);
}

async function requestJson(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  return fetchJson(path, { ...options, headers });
}

async function submitOnce(form, action) {
  if (form.dataset.submitting === "true") return;
  const button = form.querySelector('[type="submit"]');
  form.dataset.submitting = "true";
  form.setAttribute("aria-busy", "true");
  if (button) button.disabled = true;
  try {
    return await action();
  } finally {
    delete form.dataset.submitting;
    form.setAttribute("aria-busy", "false");
    if (button) button.disabled = false;
  }
}

async function verifyAdminSession() {
  if (!hasAccessTokenCookieMarker()) {
    state.adminIdentity = null;
    return;
  }
  try {
    state.adminIdentity = await requestJson("/api/admin/me", { auth: true });
  } catch (error) {
    state.adminIdentity = null;
  }
}

async function bootAnalytics() {
  const inlineGa4Id = document.body.dataset.ga4;
  const ga4Id =
    inlineGa4Id ||
    (await fetch("/api/public/config")
      .then((response) => response.json())
      .then((data) => data.ga4_measurement_id)
      .catch(() => ""));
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

function photoForExhibition(exhibition) {
  if (exhibition.cover_photo_id) {
    const cover = (exhibition.photos || []).find(p => p.id === exhibition.cover_photo_id);
    if (cover && (cover.thumb_url || cover.webp_url)) return cover;
  }
  return (exhibition.photos || []).find((photo) => photo.thumb_url || photo.webp_url) || (exhibition.photos || [])[0] || null;
}

function buildPhotoCard(photo, title) {
  return `
    <div class="photo-item admin-manageable" data-photo="${escapeHtml(photo.webp_url)}" data-meta="${escapeHtml(photo.lens || '')} ${escapeHtml(photo.shutter_speed || '')}">
      ${state.adminIdentity ? `<div class="admin-card-actions photo-actions"><button type="button" class="admin-mini-button danger js-admin-delete-photo" data-photo-id="${photo.id}">${i18n().adminDelete}</button></div>` : ""}
      <img ${imageDimensions(photo)} decoding="async" src="${escapeHtml(photo.thumb_url || photo.webp_url)}" alt="${escapeHtml(title)}" />
    </div>
  `;
}

function exhibitionHtml(exhibition) {
  const title = state.lang === "en" ? exhibition.title_en : exhibition.title_ko;
  const description = state.lang === "en" ? exhibition.description_en : exhibition.description_ko;
  const photosHTML = [...(exhibition.photos || [])].reverse().map((photo) => buildPhotoCard(photo, title)).join("");
  const photos = photosHTML || `<div style="grid-column: 1 / -1; padding: 40px 0; color: var(--muted);">${state.lang === 'ko' ? '아직 업로드된 사진이 없습니다.' : 'No photos available yet.'}</div>`;
  
  let locationStr = "";
  if (exhibition.locations && exhibition.locations.length > 0) {
    const locStrs = exhibition.locations.map(loc => {
      const country = COUNTRY_DATA[loc.country_id];
      const countryName = country ? (state.lang === "ko" ? country.nameKo : country.nameEn) : "";
      const cityName = state.lang === "ko" ? (loc.city_ko || loc.city_en) : (loc.city_en || loc.city_ko);
      if (cityName && countryName) return `${cityName}, ${countryName}`;
      return countryName || cityName || "";
    }).filter(Boolean);
    locationStr = locStrs.join(" · ");
  } else if (exhibition.country_id) {
    const country = COUNTRY_DATA[exhibition.country_id];
    const countryName = country ? (state.lang === "ko" ? country.nameKo : country.nameEn) : "";
    const cityName = state.lang === "ko" ? (exhibition.city_ko || exhibition.city_en) : (exhibition.city_en || exhibition.city_ko);
    if (cityName && countryName) locationStr = `${cityName}, ${countryName}`;
    else locationStr = countryName || cityName || "";
  }

  const cover = photoForExhibition(exhibition);
  const coverUrl = cover ? (cover.webp_url || cover.thumb_url) : "";
  const adminHeroActions = state.adminIdentity
    ? `
      <div class="admin-inline-actions">
        <button type="button" class="toggle js-admin-edit-exhibition">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path></svg>
          <span class="btn-text">${i18n().adminEditExhibition}</span>
        </button>
        <button type="button" class="toggle js-admin-upload">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="17 8 12 3 7 8"></polyline><line x1="12" y1="3" x2="12" y2="15"></line></svg>
          <span class="btn-text">${i18n().adminUploadPhotos}</span>
        </button>
        <button type="button" class="toggle danger js-admin-delete-exhibition">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>
          <span class="btn-text">${i18n().adminDelete}</span>
        </button>
      </div>
    `
    : "";

  return `
    <header class="site-header">
      <a class="site-mark" href="/" aria-label="c2gno home">
        <img class="logo logo-light" src="/logo_black.png" alt="c2gno" />
        <img class="logo logo-dark" src="/logo_white.png" alt="c2gno" />
      </a>
      <button class="hamburger" id="hamburger" aria-label="Open menu" aria-expanded="false">
        <span class="hamburger-bar"></span>
        <span class="hamburger-bar"></span>
        <span class="hamburger-bar"></span>
      </button>
      <nav class="site-nav" id="site-nav">
        <a href="/gallery.html">Gallery</a>
        <a href="/exhibition.html" aria-current="page">Exhibition</a>
        <a href="/map.html">Map</a>
        <a href="/about.html">About</a>
      </nav>
    </header>
    ${coverUrl ? `
    <section class="exhibition-hero">
      <div class="exhibition-hero-bg">
        <img fetchpriority="high" decoding="async" src="${escapeHtml(coverUrl)}" alt="${escapeHtml(title)}" />
        <div class="exhibition-hero-overlay"></div>
      </div>
      <div class="exhibition-hero-content shell">
        <p class="eyebrow">${statusLabel(exhibition.status)}</p>
        <h1 id="exhibition-page-title">${escapeHtml(title)}</h1>
        ${locationStr ? `
        <div class="exhibition-page-location">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path><circle cx="12" cy="10" r="3"></circle></svg>
          ${escapeHtml(locationStr)}
        </div>
        ` : ""}
        <p>${escapeHtml(description || exhibition.slug)}</p>
        ${adminHeroActions}
      </div>
    </section>
    ` : `
    <div class="shell">
      <section class="page-hero">
        <p class="eyebrow">${statusLabel(exhibition.status)}</p>
        <h1 id="exhibition-page-title">${escapeHtml(title)}</h1>
        ${locationStr ? `
        <div class="exhibition-page-location">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path><circle cx="12" cy="10" r="3"></circle></svg>
          ${escapeHtml(locationStr)}
        </div>
        ` : ""}
        <p>${escapeHtml(description || exhibition.slug)}</p>
        ${adminHeroActions}
      </section>
    </div>
    `}
    <main class="shell">
      <section class="section-heading" style="margin-top: 32px;">
        <div>
          <p class="eyebrow">Photos</p>
        </div>
        <a class="section-link" href="/exhibition.html">All Exhibitions</a>
      </section>
      <section>
        <div id="feed-grid">${photos}</div>
      </section>
    </main>
    <footer class="site-footer">
      <div class="shell footer-inner">© 2026 CIGNO. ALL RIGHTS RESERVED.</div>
    </footer>
    <div id="lightbox" class="lightbox hidden" role="dialog" aria-modal="true">
      <button class="close-lightbox" id="close-lightbox" type="button" aria-label="${i18n().close}">
        <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M1 1L17 17M17 1L1 17" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>
        </svg>
      </button>
      <button class="lightbox-nav lightbox-nav-prev" id="lightbox-prev" type="button" aria-label="${i18n().prev}">
        <svg width="20" height="20" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M13 3L6 10L13 17" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </button>
      <button class="lightbox-nav lightbox-nav-next" id="lightbox-next" type="button" aria-label="${i18n().next}">
        <svg width="20" height="20" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M7 3L14 10L7 17" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </button>
      <img id="lightbox-image" alt="" />
      <div id="lightbox-meta"></div>
    </div>
    <div id="admin-modal" class="admin-modal hidden" aria-hidden="true">
      <div class="admin-modal-backdrop" data-admin-close="true"></div>
      <div class="admin-modal-dialog">
        <button type="button" class="admin-modal-close" data-admin-close="true" aria-label="${i18n().close}">
          <svg width="14" height="14" viewBox="0 0 18 18" fill="none"><path d="M1 1L17 17M17 1L1 17" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>
        </button>
        <div id="admin-modal-content"></div>
      </div>
    </div>
  `;
}

// ── Lightbox Pinch-to-Zoom State ──
let lbZoomScale = 1;
let lbZoomX = 0;
let lbZoomY = 0;

function resetLightboxZoom() {
  lbZoomScale = 1;
  lbZoomX = 0;
  lbZoomY = 0;
  const img = qs("#lightbox-image");
  if (img) {
    img.style.transform = '';
    img.classList.remove('lightbox-zoomed');
  }
  const lb = qs("#lightbox");
  if (lb) lb.classList.remove('lightbox-is-zoomed');
}

function applyLightboxZoom() {
  const img = qs("#lightbox-image");
  if (!img) return;
  if (lbZoomScale <= 1) {
    lbZoomScale = 1;
    lbZoomX = 0;
    lbZoomY = 0;
    img.style.transform = '';
    img.classList.remove('lightbox-zoomed');
    qs("#lightbox")?.classList.remove('lightbox-is-zoomed');
  } else {
    const maxPan = (lbZoomScale - 1) * 150;
    lbZoomX = Math.max(-maxPan, Math.min(maxPan, lbZoomX));
    lbZoomY = Math.max(-maxPan, Math.min(maxPan, lbZoomY));
    img.style.transform = `scale(${lbZoomScale}) translate(${lbZoomX / lbZoomScale}px, ${lbZoomY / lbZoomScale}px)`;
    img.classList.add('lightbox-zoomed');
    qs("#lightbox")?.classList.add('lightbox-is-zoomed');
  }
}

function bindPageActions() {
  const lightbox = qs("#lightbox");
  const lightboxImage = qs("#lightbox-image");
  const lightboxMeta = qs("#lightbox-meta");
  let photoButtons = [];
  let currentPhotoIndex = 0;

  function openLightboxAt(index, direction) {
    const btn = photoButtons[index];
    if (!btn) return;
    currentPhotoIndex = index;
    lightboxImage.src = btn.dataset.photo;
    lightboxMeta.textContent = btn.dataset.meta;
    
    lightboxImage.style.animation = '';
    // Reset zoom when navigating
    resetLightboxZoom();
    
    const prevBtn = qs("#lightbox-prev");
    const nextBtn = qs("#lightbox-next");
    if (prevBtn) prevBtn.style.display = (index <= 0) ? "none" : "";
    if (nextBtn) nextBtn.style.display = (index >= photoButtons.length - 1) ? "none" : "";

    lightbox.classList.remove("hidden");

    if (index > 0 && photoButtons[index - 1]) {
      const pImg = new Image();
      pImg.src = photoButtons[index - 1].dataset.photo;
    }
    if (index < photoButtons.length - 1 && photoButtons[index + 1]) {
      const nImg = new Image();
      nImg.src = photoButtons[index + 1].dataset.photo;
    }
  }

  function closeLightbox() {
    resetLightboxZoom();
    lightbox.classList.add("hidden");
  }

  photoButtons = Array.from(document.querySelectorAll("[data-photo]"));
  photoButtons.forEach((button, index) => {
    button.addEventListener("click", () => {
      openLightboxAt(index);
      if (typeof window.gtag === "function") {
        window.gtag("event", "view_exhibition", { exhibition_slug: slug });
      }
    });
  });

  // Hamburger menu toggle
  const hamburger = qs("#hamburger");
  const siteNav = qs("#site-nav");
  if (hamburger && siteNav) {
    hamburger.addEventListener("click", () => {
      const expanded = hamburger.getAttribute("aria-expanded") === "true";
      hamburger.setAttribute("aria-expanded", !expanded);
      siteNav.classList.toggle("active");
    });
  }

  qs("#close-lightbox")?.addEventListener("click", closeLightbox);
  qs("#lightbox")?.addEventListener("click", (event) => {
    if (event.target === lightbox) closeLightbox();
  });
  qs("#lightbox-prev")?.addEventListener("click", () => {
    if (currentPhotoIndex > 0) openLightboxAt(currentPhotoIndex - 1, 'prev');
  });
  qs("#lightbox-next")?.addEventListener("click", () => {
    if (currentPhotoIndex < photoButtons.length - 1) openLightboxAt(currentPhotoIndex + 1, 'next');
  });
  if (window._exhibitionKeydownHandler) {
    document.removeEventListener("keydown", window._exhibitionKeydownHandler);
  }
  window._exhibitionKeydownHandler = (event) => {
    if (event.repeat) return;
    const lightbox = qs("#lightbox");
    if (!lightbox || lightbox.classList.contains("hidden")) return;
    
    if (event.key === "Escape") closeLightbox();
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      if (currentPhotoIndex > 0) openLightboxAt(currentPhotoIndex - 1, 'prev');
    }
    if (event.key === "ArrowRight") {
      event.preventDefault();
      if (currentPhotoIndex < photoButtons.length - 1) openLightboxAt(currentPhotoIndex + 1, 'next');
    }
  };
  document.addEventListener("keydown", window._exhibitionKeydownHandler);

  // Touch Gestures for Lightbox: Swipe + Pinch-to-Zoom + Double-tap
  let touchStartX = 0;
  let touchStartY = 0;
  let pinchStartDist = 0;
  let pinchStartScale = 1;
  let isPinching = false;
  let panStartX = 0;
  let panStartY = 0;
  let panStartZoomX = 0;
  let panStartZoomY = 0;
  let lastTapTime = 0;

  function getTouchDist(touches) {
    const dx = touches[0].clientX - touches[1].clientX;
    const dy = touches[0].clientY - touches[1].clientY;
    return Math.sqrt(dx * dx + dy * dy);
  }

  if (lightbox) {
    lightbox.addEventListener("touchstart", (e) => {
      if (e.touches.length === 2) {
        isPinching = true;
        pinchStartDist = getTouchDist(e.touches);
        pinchStartScale = lbZoomScale;
        e.preventDefault();
      } else if (e.touches.length === 1) {
        touchStartX = e.touches[0].clientX;
        touchStartY = e.touches[0].clientY;
        panStartX = e.touches[0].clientX;
        panStartY = e.touches[0].clientY;
        panStartZoomX = lbZoomX;
        panStartZoomY = lbZoomY;
      }
    }, { passive: false });

    lightbox.addEventListener("touchmove", (e) => {
      if (e.touches.length === 2 && isPinching) {
        const dist = getTouchDist(e.touches);
        lbZoomScale = Math.max(1, Math.min(5, pinchStartScale * (dist / pinchStartDist)));
        applyLightboxZoom();
        e.preventDefault();
      } else if (e.touches.length === 1 && lbZoomScale > 1) {
        const dx = e.touches[0].clientX - panStartX;
        const dy = e.touches[0].clientY - panStartY;
        lbZoomX = panStartZoomX + dx;
        lbZoomY = panStartZoomY + dy;
        applyLightboxZoom();
        e.preventDefault();
      }
    }, { passive: false });

    lightbox.addEventListener("touchend", (e) => {
      if (isPinching) {
        isPinching = false;
        if (lbZoomScale <= 1.05) resetLightboxZoom();
        return;
      }

      const now = Date.now();
      if (now - lastTapTime < 300 && e.changedTouches.length === 1) {
        e.preventDefault();
        if (lbZoomScale > 1) {
          resetLightboxZoom();
        } else {
          lbZoomScale = 2.5;
          const img = qs("#lightbox-image");
          if (img) {
            const rect = img.getBoundingClientRect();
            const tapX = e.changedTouches[0].clientX;
            const tapY = e.changedTouches[0].clientY;
            lbZoomX = (rect.left + rect.width / 2 - tapX) * 1.2;
            lbZoomY = (rect.top + rect.height / 2 - tapY) * 1.2;
          }
          applyLightboxZoom();
        }
        lastTapTime = 0;
        return;
      }
      lastTapTime = now;

      if (lbZoomScale <= 1) {
        const touchEndX = e.changedTouches[0].clientX;
        const touchEndY = e.changedTouches[0].clientY;
        const diffX = touchEndX - touchStartX;
        const diffY = touchEndY - touchStartY;

        if (Math.abs(diffX) > 50 && Math.abs(diffX) > Math.abs(diffY)) {
          if (diffX > 0 && currentPhotoIndex > 0) {
            openLightboxAt(currentPhotoIndex - 1, 'prev');
          } else if (diffX < 0 && currentPhotoIndex < photoButtons.length - 1) {
            openLightboxAt(currentPhotoIndex + 1, 'next');
          }
        }
      }
    }, { passive: false });
  }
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

function setupRevealHeader() {
  const header = qs(".site-header");
  if (!header) return;
  lastScrollY = window.scrollY;
  window.addEventListener(
    "scroll",
    () => {
      const currentY = window.scrollY;
      document.body.classList.toggle("header-scrolled", currentY > 24);
      if (currentY <= 24) {
        document.body.classList.remove("header-hidden");
      } else if (currentY > lastScrollY + 6) {
        document.body.classList.add("header-hidden");
      } else if (currentY < lastScrollY - 6) {
        document.body.classList.remove("header-hidden");
      }
      lastScrollY = currentY;
    },
    { passive: true }
  );
  document.body.classList.toggle("header-scrolled", window.scrollY > 24);
}

function openAdminModal(title, body) {
  qs("#admin-modal-content").innerHTML = `
    <header class="admin-modal-header">
      <p class="eyebrow">${i18n().adminMode}</p>
      <h2>${escapeHtml(title)}</h2>
    </header>
    ${body}
  `;
  qs("#admin-modal").classList.remove("hidden");
}

function closeAdminModal() {
  qs("#admin-modal")?.classList.add("hidden");
}

function exhibitionFormHtml() {
  const ex = state.exhibition;
  return `
    <form id="admin-exhibition-form" class="admin-form">
      <div class="admin-form-row">
        <div class="admin-field">
          <label class="admin-field-label">${i18n().fieldTitleKo}</label>
          <input class="admin-field-input" name="title_ko" value="${escapeHtml(ex.title_ko)}" placeholder="${state.lang === 'ko' ? '한국어 제목' : 'Korean title'}" required />
        </div>
        <div class="admin-field">
          <label class="admin-field-label">${i18n().fieldTitleEn}</label>
          <input class="admin-field-input" name="title_en" value="${escapeHtml(ex.title_en)}" placeholder="English title" required />
        </div>
      </div>
      <div class="admin-form-row triple">
        <div class="admin-field">
          <label class="admin-field-label">${i18n().fieldSlug}</label>
          <input class="admin-field-input" name="slug" value="${escapeHtml(ex.slug)}" placeholder="my-exhibition" pattern="^[a-z0-9]+(?:-[a-z0-9]+)*$" required />
        </div>
        <div class="admin-field">
          <label class="admin-field-label">${i18n().fieldStatus}</label>
          <select class="admin-field-input" name="status">
            ${["ACTIVE", "ENDED", "HIDDEN"].map((s) => `<option value="${s}" ${ex.status === s ? "selected" : ""}>${statusLabel(s)}</option>`).join("")}
          </select>
        </div>
        <div class="admin-field">
          <label class="admin-field-label">${i18n().fieldGallery}</label>
          <select class="admin-field-input" name="show_in_gallery">
            <option value="true" ${ex.show_in_gallery ? "selected" : ""}>${i18n().valueShow}</option>
            <option value="false" ${!ex.show_in_gallery ? "selected" : ""}>${i18n().valueHide}</option>
          </select>
        </div>
      </div>
      <div class="admin-form-row">
        <div class="admin-field">
          <label class="admin-field-label">${i18n().fieldSortOrder}</label>
          <input class="admin-field-input" name="sort_order" type="number" min="0" value="${escapeHtml(String(ex.sort_order))}" placeholder="${state.lang === 'ko' ? '자동' : 'Auto'}" required />
        </div>
      </div>
      <div class="admin-form-row">
        <div class="admin-field">
          <label class="admin-field-label">${i18n().fieldDescriptionKo}</label>
          <textarea class="admin-field-input" name="description_ko" rows="3" placeholder="${state.lang === 'ko' ? '한국어 설명' : 'Korean description'}">${escapeHtml(ex.description_ko || "")}</textarea>
        </div>
        <div class="admin-field">
          <label class="admin-field-label">${i18n().fieldDescriptionEn}</label>
          <textarea class="admin-field-input" name="description_en" rows="3" placeholder="English description">${escapeHtml(ex.description_en || "")}</textarea>
        </div>
      </div>
      <div class="admin-form-actions">
        <button type="submit" class="admin-btn-primary">${i18n().adminSave}</button>
      </div>
    </form>
  `;
}

function uploadFormHtml() {
  const ex = state.exhibition;
  return `
    <form id="admin-upload-form" class="admin-form">
      <div class="admin-form-row">
        <div class="admin-form-group">
          <label>${state.lang === 'ko' ? '현재 전시' : 'Current Exhibition'}</label>
          <input value="${escapeHtml(state.lang === 'en' ? ex.title_en : ex.title_ko)} (${statusLabel(ex.status)})" disabled />
        </div>
      </div>
      <div class="admin-upload-drop" id="admin-upload-drop">
        <svg width="32" height="32" viewBox="0 0 24 24" fill="none"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/><polyline points="17 8 12 3 7 8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="3" x2="12" y2="15" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
        <p>${i18n().uploadDrop}</p>
        <span>${i18n().uploadSupport}</span>
        <input id="admin-upload-input" name="files" type="file" accept=".jpg,.jpeg,.png,image/jpeg,image/png" multiple required style="position:absolute;inset:0;opacity:0;cursor:pointer;" />
      </div>
      <div id="admin-upload-preview" class="admin-upload-preview"></div>
      <div id="admin-upload-progress-wrap" style="display:none;margin-bottom:16px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
          <span style="font-size:12px;font-weight:600;color:var(--muted);">${i18n().uploadWait}</span>
          <span id="admin-upload-progress-label" style="font-size:12px;font-weight:700;color:var(--ink);">0%</span>
        </div>
        <div style="height:4px;background:var(--surface-2);border-radius:100px;overflow:hidden;">
          <div id="admin-upload-progress-bar" style="height:100%;width:0%;background:var(--ink);border-radius:100px;transition:width 0.2s ease;"></div>
        </div>
      </div>
      <div class="admin-form-actions">
        <button type="submit" class="admin-btn-primary">${i18n().adminUploadPhotos}</button>
      </div>
    </form>
  `;
}

function openLoginModal() {
  openAdminModal(
    i18n().adminLogin,
    `
      <form id="admin-login-form" class="admin-form">
        <div class="admin-form-row">
          <div class="admin-field">
            <label class="admin-field-label" for="admin-login-email">${i18n().fieldEmail}</label>
            <input id="admin-login-email" class="admin-field-input" name="email" type="email" placeholder="admin@example.com" autocomplete="email" required />
          </div>
        </div>
        <div class="admin-form-row">
          <div class="admin-field">
            <label class="admin-field-label" for="admin-login-password">${i18n().fieldPassword}</label>
            <input id="admin-login-password" class="admin-field-input" name="password" type="password" placeholder="••••••••" autocomplete="current-password" required />
          </div>
        </div>
        <div class="admin-form-actions">
          <button type="submit" class="admin-btn-primary">${i18n().adminSignIn}</button>
        </div>
      </form>
    `
  );
}

async function refreshCurrentExhibition() {
  await loadExhibition();
}

async function handleLogin(form) {
  const formData = new FormData(form);
  await requestJson("/api/admin/auth/login", {
    method: "POST",
    body: JSON.stringify({
      email: formData.get("email"),
      password: formData.get("password"),
    }),
  });
  await verifyAdminSession();
  if (!state.adminIdentity) throw new Error(i18n().errNetwork);
  closeAdminModal();
  await refreshCurrentExhibition();
}

async function handleEdit(form) {
  const formData = new FormData(form);
  const payload = Object.fromEntries(formData.entries());
  payload.sort_order = Number(payload.sort_order || 0);
  payload.show_in_gallery = payload.show_in_gallery === "true";
  await requestJson(`/api/admin/exhibitions/${state.exhibition.id}`, {
    method: "PATCH",
    auth: true,
    body: JSON.stringify(payload),
  });
  closeAdminModal();
  await refreshCurrentExhibition();
}

async function handleUpload(form) {
  const files = form.querySelector('[name="files"]').files;
  if (!files.length) { window.alert(i18n().errNoFile); return; }
  const data = new FormData();
  [...files].forEach((file) => data.append("files", file));

  const progressWrap = document.getElementById("admin-upload-progress-wrap");
  const progressBar = document.getElementById("admin-upload-progress-bar");
  const progressLabel = document.getElementById("admin-upload-progress-label");
  const submitBtn = form.querySelector('[type="submit"]');
  if (progressWrap) progressWrap.style.display = "block";
  if (submitBtn) submitBtn.disabled = true;

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api/admin/exhibitions/${state.exhibition.id}/photos`);
    xhr.upload.addEventListener("progress", (e) => {
      if (!e.lengthComputable) return;
      const pct = Math.round((e.loaded / e.total) * 100);
      if (progressBar) progressBar.style.width = `${pct}%`;
      if (progressLabel) progressLabel.textContent = `${pct}%`;
    });
    xhr.addEventListener("load", async () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        if (progressBar) progressBar.style.width = "100%";
        if (progressLabel) progressLabel.textContent = i18n().uploadDone;
        setTimeout(async () => {
          closeAdminModal();
          await refreshCurrentExhibition();
          resolve();
        }, 600);
      } else {
        try { reject(new Error(JSON.parse(xhr.responseText).detail || i18n().errUploadFail)); }
        catch { reject(new Error(i18n().errUploadFail)); }
        if (submitBtn) submitBtn.disabled = false;
      }
    });
    xhr.addEventListener("error", () => { reject(new Error(i18n().errNetwork)); if (submitBtn) submitBtn.disabled = false; });
    xhr.send(data);
  });
}

async function deletePhoto(photoId) {
  if (!window.confirm(i18n().confirmDelPhoto)) return;
  await requestJson(`/api/admin/photos/${photoId}`, {
    method: "DELETE",
    auth: true,
  });
  await refreshCurrentExhibition();
}

async function deleteExhibition() {
  if (!window.confirm(i18n().confirmDelExh)) return;
  await requestJson(`/api/admin/exhibitions/${state.exhibition.id}`, {
    method: "DELETE",
    auth: true,
  });
  window.location.href = "/exhibition.html";
}

function bindAdminActions() {
  document.addEventListener("click", async (event) => {
    const closeTarget = event.target.closest("[data-admin-close]");
    if (closeTarget) {
      closeAdminModal();
      return;
    }
    try {
      if (event.target.closest(".js-admin-mode-toggle")) {
        state.editMode = !state.editMode;
        localStore.setItem("c2gno.admin.editMode", state.editMode ? "true" : "false");
        applyPreferences();
        return;
      } else if (event.target.closest(".js-admin-logout")) {
        await requestJson("/api/admin/auth/logout", { method: "POST", auth: true });
        state.adminIdentity = null;
        applyPreferences();
        return;
      } else if (event.target.closest(".js-admin-edit-exhibition")) {
        openAdminModal(i18n().adminEditExhibition, exhibitionFormHtml());
      } else if (event.target.closest(".js-admin-upload")) {
        openAdminModal(i18n().adminUploadPhotos, uploadFormHtml());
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
      } else if (event.target.closest(".js-admin-delete-exhibition")) {
        await deleteExhibition();
      } else if (event.target.closest(".js-admin-delete-photo")) {
        await deletePhoto(Number(event.target.closest(".js-admin-delete-photo").dataset.photoId));
      }
    } catch (error) {
      window.alert(error.message);
    }
  });

  document.addEventListener("submit", async (event) => {
    try {
      if (event.target.matches("#admin-login-form")) {
        event.preventDefault();
        await submitOnce(event.target, () => handleLogin(event.target));
      }
      if (event.target.matches("#admin-exhibition-form")) {
        event.preventDefault();
        await submitOnce(event.target, () => handleEdit(event.target));
      }
      if (event.target.matches("#admin-upload-form")) {
        event.preventDefault();
        try {
          await submitOnce(event.target, () => handleUpload(event.target));
        } catch (uploadError) {
          window.alert(uploadError.message);
        }
      }
    } catch (error) {
      window.alert(error.message);
    }
  });
}

async function fetchHiddenExhibitionForAdmin() {
  if (!state.adminIdentity) return null;
  const exhibitions = await requestJson("/api/admin/exhibitions", { auth: true });
  if (!Array.isArray(exhibitions)) throw new Error(i18n().notFound);
  return exhibitions.find((item) => item.slug === slug) || null;
}

const masonryObserver = new ResizeObserver((entries) => {
  for (const entry of entries) {
    const card = entry.target.closest('.photo-item');
    if (card) setMasonrySpan(card);
  }
});



async function loadExhibition() {
  const root = qs('#visitor-app');
  if (!root) return;
  clearNotice(root);
  let exhibition;
  try {
    exhibition = await requestJson(`/api/public/exhibitions/${encodeURIComponent(slug)}`);
  } catch (error) {
    if (error.status === 404 && state.adminIdentity) {
      try {
        exhibition = await fetchHiddenExhibitionForAdmin();
      } catch (adminError) {
        showNotice(root, adminError.message, loadExhibition);
        return;
      }
    }
    if (!exhibition) {
      showNotice(root, error.status === 404 ? i18n().notFound : error.message, error.status === 404 ? null : loadExhibition);
      if (!root.querySelector('.recovery-link')) {
        const link = document.createElement('a');
        link.className = 'recovery-link';
        link.href = '/exhibition.html';
        link.textContent = state.lang === 'ko' ? '전시 목록으로 돌아가기' : 'Back to exhibitions';
        root.appendChild(link);
      }
      return;
    }
  }
  state.exhibition = exhibition;
  clearReveals(root);
  root.querySelectorAll("#feed-grid img").forEach(img => masonryObserver.unobserve(img));
  root.innerHTML = exhibitionHtml(exhibition);
  applyPreferences();
  bindPageActions();
  setupHamburger();
  setupRevealHeader();
  
  // Fade in masonry photos and observe for grid spans
  qs("#visitor-app").querySelectorAll("#feed-grid .photo-item").forEach((card) => {
    const img = card.querySelector("img");
    if (!img) return;
    if (!img.complete) {
      img.addEventListener("load", () => {
        setMasonrySpan(card);
      }, { once: true });
    }
    setMasonrySpan(card);
    masonryObserver.observe(img);
  });
  flushMasonry();
  await revealExhibition(root);
}

async function init() {
  state.lang = localStore.getItem("c2gno.lang") || "ko";
  applyPreferences();
  bindAdminActions();
  await verifyAdminSession();
  applyPreferences();
  bootAnalytics();
  await loadExhibition();
}

init();

window.addEventListener("pageshow", async (event) => {
  if (!event.persisted) return;
  await verifyAdminSession();
  applyPreferences();
  await loadExhibition();
});

function setupHamburger() {
  const btn = qs("#hamburger");
  const nav = qs("#site-nav");
  if (!btn || !nav) return;

  function openMenu() {
    document.body.classList.add("nav-open");
    btn.setAttribute("aria-expanded", "true");
    btn.setAttribute("aria-label", i18n().closeMenu);
  }
  function closeMenu() {
    document.body.classList.remove("nav-open");
    btn.setAttribute("aria-expanded", "false");
    btn.setAttribute("aria-label", i18n().openMenu);
  }
  function toggleMenu() {
    if (document.body.classList.contains("nav-open")) closeMenu();
    else openMenu();
  }

  btn.addEventListener("click", toggleMenu);

  // Close when a nav link is clicked, unless it's navigating to another page
  nav.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", (e) => {
      const href = link.getAttribute("href");
      // Close menu immediately only if it's an anchor link on the same page
      if (href && href.startsWith("#")) {
        closeMenu();
      }
    });
  });

  // Ensure menu is closed if page is restored from bfcache (e.g. iOS swipe back)
  window.addEventListener("pageshow", (e) => {
    if (e.persisted && document.body.classList.contains("nav-open")) {
      closeMenu();
    }
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.body.classList.contains("nav-open")) closeMenu();
  });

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
