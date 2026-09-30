import { localStore, sessionStore } from "./storage.js?v=20260927";
import { setMasonrySpan, flushMasonry, imageDimensions } from "./masonry.js?v=20260921c";
import { observeReveal, clearReveals } from "./reveal.js?v=20260921c";
import { showNotice, clearNotice } from "./status.js";
import { fetchJson, hasAccessTokenCookieMarker } from "./request.js?v=20260927";
import "./dialogs.js";
import { COUNTRY_DATA } from "./countries.js?v=20260914";

// Cache successful country requests; failures can be retried.
const cityRequests = new Map();
async function getCitiesData(iso2) {
  if (!cityRequests.has(iso2)) {
    const request = fetchJson(`/api/public/cities?country=${encodeURIComponent(iso2)}`)
      .catch(error => { cityRequests.delete(iso2); throw error; });
    cityRequests.set(iso2, request);
  }
  return cityRequests.get(iso2);
}

localStore.removeItem("c2gno.admin.token");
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
    adminMode: "관리자 모드",
    adminLogin: "관리자 로그인",
    adminSignIn: "로그인",
    adminEditTitle: "전시 수정",
    adminCreateTitle: "새 전시 만들기",
    adminUploadTitle: "사진 업로드",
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
    fieldExhibition: "전시",
    fieldOptional: "선택 사항",
    fieldLocations: "전시 위치 목록",
    valueShow: "표시",
    valueHide: "숨김",
    statusActive: "진행 중",
    statusEnded: "종료",
    statusHidden: "비공개",
    closeMenu: "메뉴 닫기",
    openMenu: "메뉴 열기",
    uploadWait: "업로드 중...",
    uploadDone: "완료!",
    uploadErrorNoFile: "파일을 선택해주세요.",
    uploadErrorFailed: "업로드 실패",
    uploadErrorNetwork: "네트워크 오류",
    uploadInstructionDrop: "사진을 드래그하거나 클릭해서 선택",
    uploadInstructionSupport: "JPG, JPEG, PNG 지원 · 여러 장 선택 가능",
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
    aboutBody2: "There are no eternal memories,<br>so we need to record them.",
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
    adminMode: "Admin Mode",
    adminLogin: "Admin login",
    adminSignIn: "Sign in",
    adminEditTitle: "Edit Exhibition",
    adminCreateTitle: "Create Exhibition",
    adminUploadTitle: "Upload Photos",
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
    fieldExhibition: "Exhibition",
    fieldOptional: "Optional",
    fieldLocations: "Exhibition Locations",
    valueShow: "Show",
    valueHide: "Hide",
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
    uploadInstructionSupport: "Supports JPG, JPEG, PNG · Multiple selection allowed",
    uploadWithoutExhibition: "— Upload without exhibition —",
  },
};

const state = {
  theme: document.documentElement.dataset.theme === "dark" ? "dark" : "light",
  lang: localStore.getItem("c2gno.lang") || "ko",
  cursor: null,
  exhausted: false,
  loading: false,
  feedPromise: null,
  feedItems: [],
  exhibitions: [],
  adminIdentity: null,
  adminExhibitions: [],
  editMode: localStore.getItem("c2gno.admin.editMode") === "true",
};

const page = document.body.dataset.page || "";
let lastScrollY = 0;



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

function localizedStatusLabel(status) {
  if (status === "ACTIVE") return currentCopy().statusActive;
  if (status === "ENDED") return currentCopy().statusEnded;
  if (status === "HIDDEN") return currentCopy().statusHidden;
  return status;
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

function track(name, params = {}) {
  if (typeof window.gtag === "function") {
    window.gtag("event", name, params);
  }
}

function applyPreferences() {
  document.documentElement.dataset.theme = state.theme;
  document.documentElement.style.colorScheme = state.theme;
  document.documentElement.style.background = state.theme === "dark" ? "#0a0a0c" : "#faf9f6";
  const themeColor = document.querySelector('meta[name="theme-color"]');
  if (themeColor) themeColor.content = document.documentElement.style.background;
  document.documentElement.lang = state.lang;
  
  document.body.dataset.admin = state.adminIdentity ? "true" : "false";
  document.body.dataset.adminEdit = (state.adminIdentity && state.editMode) ? "true" : "false";
  localStore.setItem("c2gno.theme", state.theme);
  localStore.setItem("c2gno.lang", state.lang);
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
  if (state.exhibitions.length && (qs("#exhibition-grid")?.children.length || qs("#exhibition-grid-archive")?.children.length)) {
    renderExhibitions(state.exhibitions);
  }
  renderAdminDock();
}

function setupIntro() {
  const overlay = qs("#intro-overlay");
  if (!overlay) return;
  const bottomControls = qs(".bottom-controls");
  if (sessionStore.getItem("c2gno.intro.played")) {
    overlay.classList.add("hidden");
    setTimeout(() => overlay.remove(), 800);
    return;
  }
  // Hide bottom controls during intro
  if (bottomControls) bottomControls.style.opacity = "0";
  sessionStore.setItem("c2gno.intro.played", "true");

  // Typography intro timing
  setTimeout(() => {
    overlay.classList.add("hidden");
    // Show bottom controls after intro fades out
    if (bottomControls) {
      bottomControls.style.transition = "opacity 0.6s ease";
      bottomControls.style.opacity = "1";
      bottomControls.style.pointerEvents = "auto";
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

function locationForExhibition(exhibition) {
  if (exhibition.locations && exhibition.locations.length > 0) {
    const total = exhibition.locations.length;
    if (total === 1) {
      const loc = exhibition.locations[0];
      const country = COUNTRY_DATA[loc.country_id];
      const countryName = country ? (state.lang === "ko" ? country.nameKo : country.nameEn) : "";
      const cityName = state.lang === "ko" ? (loc.city_ko || loc.city_en) : (loc.city_en || loc.city_ko);
      if (cityName && countryName) return `${cityName}, ${countryName}`;
      return countryName || cityName || "";
    } else {
      const cityNames = exhibition.locations.map(loc => {
        return state.lang === "ko" ? (loc.city_ko || loc.city_en || loc.country_id) : (loc.city_en || loc.city_ko || loc.country_id);
      }).filter(Boolean);

      if (state.lang === "ko") {
        if (cityNames.length <= 2) {
          return cityNames.join(", ");
        } else {
          return `${cityNames.slice(0, 2).join(", ")} 등 ${cityNames.length}개 도시`;
        }
      } else {
        if (cityNames.length <= 2) {
          return cityNames.join(", ");
        } else {
          return `${cityNames.slice(0, 2).join(", ")} and ${cityNames.length - 2} other ${cityNames.length - 2 > 1 ? "cities" : "city"}`;
        }
      }
    }
  }

  if (!exhibition.country_id) return "";
  const country = COUNTRY_DATA[exhibition.country_id];
  const countryName = country ? (state.lang === "ko" ? country.nameKo : country.nameEn) : "";
  const cityName = state.lang === "ko" ? (exhibition.city_ko || exhibition.city_en) : (exhibition.city_en || exhibition.city_ko);
  if (cityName && countryName) return `${cityName}, ${countryName}`;
  return countryName || cityName || "";
}

function photoForExhibition(exhibition) {
  if (exhibition.cover_photo) return exhibition.cover_photo;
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
  const activeGrid = qs("#exhibition-grid");
  const archiveGrid = qs("#exhibition-grid-archive");
  const activeHeading = qs("#active-section-heading");
  const archiveHeading = qs("#archive-section-heading");
  if (!activeGrid || !archiveGrid) return;

  clearReveals(activeGrid);
  clearReveals(archiveGrid);
  const isEditMode = !!(state.adminIdentity && state.editMode);
  const activeExhibitions = exhibitions.filter(e => {
    if (e.status === "HIDDEN" && !isEditMode) return false;
    return e.status === "ACTIVE" || e.status === "HIDDEN";
  });
  const archiveExhibitions = exhibitions.filter(e => {
    if (e.status === "HIDDEN" && !isEditMode) return false;
    return e.status === "ENDED";
  });

  const buildCards = (list) => list.map((exhibition) => {
    const cover = photoForExhibition(exhibition);
    const href = exhibition.status === "HIDDEN" ? "#" : `/exhibitions/${exhibition.slug}`;
    return `
      <article class="exhibition-card admin-manageable">
        ${buildExhibitionActions(exhibition)}
        <a class="exhibition-card-inner${exhibition.status === "HIDDEN" ? " is-hidden-exhibition" : ""}" href="${escapeHtml(href)}" ${exhibition.status === "HIDDEN" ? 'aria-disabled="true"' : ""}>
          <div class="exhibition-card-thumb">
            ${cover ? `<img src="${escapeHtml(cover.thumb_url || cover.webp_url)}" alt="${escapeHtml(titleForExhibition(exhibition))}" />` : ""}
          </div>
          <div class="exhibition-card-body">
            <span class="status-pill ${exhibition.status.toLowerCase()}">
              <span class="status-pill-dot"></span>
              ${localizedStatusLabel(exhibition.status)}
            </span>
            <h3 class="exhibition-card-title">${escapeHtml(titleForExhibition(exhibition))}</h3>
            ${locationForExhibition(exhibition) ? `
              <div class="exhibition-card-location">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path><circle cx="12" cy="10" r="3"></circle></svg>
                ${escapeHtml(locationForExhibition(exhibition))}
              </div>
            ` : ""}
            <p class="exhibition-card-desc">${escapeHtml(bodyForExhibition(exhibition) || exhibition.slug)}</p>
          </div>
        </a>
      </article>
    `;
  }).join("");

  // Render Active section
  if (activeExhibitions.length) {
    if (activeHeading) activeHeading.style.display = "";
    activeGrid.style.display = "";
    activeGrid.innerHTML = buildCards(activeExhibitions);
  } else {
    if (activeHeading) activeHeading.style.display = "none";
    activeGrid.style.display = "none";
    activeGrid.innerHTML = "";
  }

  // Render Archive section
  if (archiveExhibitions.length) {
    if (archiveHeading) archiveHeading.style.display = "";
    archiveGrid.style.display = "";
    archiveGrid.innerHTML = buildCards(archiveExhibitions);
  } else {
    if (archiveHeading) archiveHeading.style.display = "none";
    archiveGrid.style.display = "none";
    archiveGrid.innerHTML = "";
  }

  [activeGrid, archiveGrid].forEach(grid => {
    grid.querySelectorAll(".exhibition-card").forEach(observeReveal);
  });

  // If nothing at all, show fallback in active grid
  if (!exhibitions.length) {
    if (activeHeading) activeHeading.style.display = "";
    activeGrid.style.display = "";
    activeGrid.innerHTML = `<p style="color:var(--muted);padding:var(--sp-md) 0;">${currentCopy().exhibitionFallback}</p>`;
  }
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
      (item) => {
        const titleKo = item.exhibition_title_ko || item.exhibition_title_en || '';
        const titleEn = item.exhibition_title_en || item.exhibition_title_ko || '';
        const altText = state.lang === 'ko' ? (titleKo || titleEn) : (titleEn || titleKo);
        return `
      <article class="carousel-card">
        <img ${imageDimensions(item.photo)} decoding="async" src="${escapeHtml(item.photo.thumb_url || item.photo.webp_url)}" alt="${escapeHtml(altText)}" />
        <div class="photo-overlay">
          <span class="photo-title">
            <span lang="ko">${escapeHtml(titleKo)}</span>
            <span lang="en">${escapeHtml(titleEn)}</span>
          </span>
        </div>
      </article>
    `;
      }
    )
    .join("");

  // Attach click events
  const cards = track.querySelectorAll('.carousel-card');
  cards.forEach((card, idx) => {
    card.addEventListener('click', () => {
      openLightbox(doubled[idx], null, { hideArrows: true });
    });
  });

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

function updateLightboxNav() {
  const lightbox = qs("#lightbox");
  if (!lightbox || lightbox.classList.contains("hidden") || !state.feedItems.length) return;
  const img = qs("#lightbox-image");
  const currentSrc = img?.src || "";
  const idx = state.feedItems.findIndex((i) => currentSrc.endsWith(i.photo.webp_url));
  const prevBtn = qs("#lightbox-prev");
  const nextBtn = qs("#lightbox-next");
  if (prevBtn) prevBtn.style.display = (idx <= 0) ? "none" : "";
  if (nextBtn) {
    const isLast = idx === -1 || (idx >= state.feedItems.length - 1 && state.exhausted);
    nextBtn.style.display = isLast ? "none" : "";
  }
  if (idx !== -1 && idx < state.feedItems.length - 1) {
    const nImg = new Image();
    nImg.src = state.feedItems[idx + 1].photo.webp_url;
  }
}

function openLightbox(item, direction, options = {}) {
  const lightbox = qs("#lightbox");
  const image = qs("#lightbox-image");
  const meta = qs("#lightbox-meta");
  if (!lightbox || !image || !meta) return;
  image.src = item.photo.webp_url;
  image.alt = item.exhibition_title_ko;
  meta.innerHTML = `<p><a href="/exhibitions/${escapeHtml(item.exhibition_slug)}">${escapeHtml(currentCopy().lightboxLink)}</a></p>`;
  
  image.style.animation = '';
  // Reset zoom when navigating
  resetLightboxZoom();
  
  if (options.hideArrows) {
    lightbox.classList.add("lightbox-no-nav");
  } else {
    lightbox.classList.remove("lightbox-no-nav");
  }

  const idx = state.feedItems.findIndex(i => i.photo.id === item.photo.id);
  const prevBtn = qs("#lightbox-prev");
  const nextBtn = qs("#lightbox-next");
  if (prevBtn) prevBtn.style.display = (idx <= 0) ? "none" : "";
  if (nextBtn) {
    const isLast = idx === -1 || (idx >= state.feedItems.length - 1 && state.exhausted);
    nextBtn.style.display = isLast ? "none" : "";
  }

  lightbox.classList.remove("hidden");
  track("open_lightbox", { exhibition_slug: item.exhibition_slug });

  if (idx > 0) {
    const pImg = new Image();
    pImg.src = state.feedItems[idx - 1].photo.webp_url;
  }
  if (idx !== -1 && idx < state.feedItems.length - 1) {
    const nImg = new Image();
    nImg.src = state.feedItems[idx + 1].photo.webp_url;
  }

  if (idx !== -1 && idx >= state.feedItems.length - 5 && !state.exhausted) {
    loadFeed();
  }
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
    // Clamp pan so image stays within reasonable bounds
    const maxPan = (lbZoomScale - 1) * 150;
    lbZoomX = Math.max(-maxPan, Math.min(maxPan, lbZoomX));
    lbZoomY = Math.max(-maxPan, Math.min(maxPan, lbZoomY));
    img.style.transform = `scale(${lbZoomScale}) translate(${lbZoomX / lbZoomScale}px, ${lbZoomY / lbZoomScale}px)`;
    img.classList.add('lightbox-zoomed');
    qs("#lightbox")?.classList.add('lightbox-is-zoomed');
  }
}

const masonryObserver = new ResizeObserver((entries) => {
  for (const entry of entries) {
    const card = entry.target.closest('.photo-item');
    if (card) setMasonrySpan(card);
  }
});


function resizeMasonryItems() {
  const grid = qs("#feed-grid");
  if (!grid) return;
  const cards = Array.from(grid.querySelectorAll(".photo-item"));
  if (!cards.length) return;
  cards.forEach(card => setMasonrySpan(card));
}


function renderFeed(items, replace = false) {
  const grid = qs("#feed-grid");
  if (!grid) return;
  if (replace) {
    clearReveals(grid);
    grid.querySelectorAll("img").forEach(img => masonryObserver.unobserve(img));
    grid.innerHTML = "";
  }
  const fragment = document.createDocumentFragment();
  items.forEach((item) => {
    const card = document.createElement("div");
    card.className = "photo-item admin-manageable";
    const titleKo = item.exhibition_title_ko || item.exhibition_title_en || '';
    const titleEn = item.exhibition_title_en || item.exhibition_title_ko || '';
    const altTitle = state.lang === "ko" ? (titleKo || titleEn) : (titleEn || titleKo);
    card.innerHTML = `
      ${buildPhotoActions(item.photo.id)}
      <img ${imageDimensions(item.photo)} decoding="async" src="${escapeHtml(item.photo.thumb_url || item.photo.webp_url)}" alt="${escapeHtml(altTitle)}" onerror="this.closest('.photo-item').style.display='none'" />
      <div class="photo-overlay">
        <span class="photo-title">
          <span lang="ko">${escapeHtml(titleKo)}</span>
          <span lang="en">${escapeHtml(titleEn)}</span>
        </span>
      </div>
      <div class="photo-glare"></div>
    `;
    const img = card.querySelector("img");
    if (img) {
      if (img.complete) {
        setMasonrySpan(card);
      } else {
        img.addEventListener("load", () => {
          setMasonrySpan(card);
        }, { once: true });
      }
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
    observeReveal(card);
    fragment.appendChild(card);
  });
  grid.appendChild(fragment);
  resizeMasonryItems();
  flushMasonry();
}

// Window resize fallback: only recalculate if the width changed (avoids mobile address-bar scroll jumps)
let lastWindowWidth = window.innerWidth;
window.addEventListener("resize", () => {
  if (window.innerWidth === lastWindowWidth) return;
  lastWindowWidth = window.innerWidth;
  if (qs("#feed-grid")) resizeMasonryItems();
});

async function loadPublicExhibitions() {
  const container = qs('#exhibition-grid');
  try {
    const path = state.adminIdentity && page === 'exhibition-index' ? '/api/admin/exhibitions' : '/api/public/exhibitions';
    const exhibitions = await requestJson(path, { auth: !!state.adminIdentity });
    if (!Array.isArray(exhibitions)) throw new Error(state.lang === 'ko' ? '전시 목록을 읽을 수 없습니다.' : 'Unable to read exhibitions.');
    state.exhibitions = exhibitions;
    state.adminExhibitions = state.adminIdentity ? exhibitions : state.adminExhibitions;
    renderExhibitions(exhibitions);
  } catch (error) {
    showNotice(container, error.message, loadPublicExhibitions);
  }
}

let feedGeneration = 0;
async function loadFeed(reset = false) {
  const grid = qs('#feed-grid');
  if (!grid) return;
  if (reset) {
    feedGeneration++;
    state.cursor = null;
    state.exhausted = false;
    state.loading = false;
    state.feedPromise = null;
    state.feedItems = [];
    renderFeed([], true);
  }
  if (state.exhausted) return;
  if (state.loading) return state.feedPromise;
  const generation = feedGeneration;
  state.loading = true;
  clearNotice(grid);
  grid.setAttribute('aria-busy', 'true');
  state.feedPromise = (async () => {
    const sentinel = qs('#feed-sentinel');
    try {
      const cursor = state.cursor !== null ? `?cursor=${encodeURIComponent(state.cursor)}` : '';
      const payload = await requestJson(`/api/public/feed${cursor}`);
      if (generation !== feedGeneration) return;
      if (!Array.isArray(payload?.items) || !('next_cursor' in payload)) throw new Error(state.lang === 'ko' ? '사진 목록을 읽을 수 없습니다.' : 'Unable to read photos.');
      const existing = new Set(state.feedItems.map(item => item.photo.id));
      const added = payload.items.filter(item => !existing.has(item.photo.id));
      state.feedItems.push(...added);
      if (added.length) renderFeed(added);
      state.cursor = payload.next_cursor;
      state.exhausted = payload.next_cursor === null;
      if (sentinel) sentinel.style.display = state.exhausted ? 'none' : 'block';
      if (!state.feedItems.length) showNotice(grid, state.lang === 'ko' ? '아직 업로드된 사진이 없습니다.' : 'No photos yet.');
      updateLightboxNav();
    } catch (error) {
      if (generation !== feedGeneration) return;
      // A failed page is retryable; retain already loaded photos and cursor.
      if (sentinel) sentinel.style.display = 'none';
      showNotice(grid, error.message, () => loadFeed());
    } finally {
      if (generation === feedGeneration) {
        state.loading = false;
        state.feedPromise = null;
        grid.setAttribute('aria-busy', 'false');
      }
    }
  })();
  return state.feedPromise;
}

async function loadHomePreview() {
  const track = qs('#carousel-track');
  if (!track) return;
  clearNotice(track.parentElement);
  try {
    const data = await requestJson('/api/public/feed?limit=40');
    if (!Array.isArray(data?.items)) throw new Error(state.lang === 'ko' ? '사진 목록을 읽을 수 없습니다.' : 'Unable to read photos.');
    if (data.items.length) renderCarousel(data.items);
    else showNotice(track.parentElement, state.lang === 'ko' ? '아직 업로드된 사진이 없습니다.' : 'No photos yet.');
  } catch (error) {
    showNotice(track.parentElement, error.message, loadHomePreview);
  }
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
      <p class="eyebrow">${currentCopy().adminMode}</p>
      <h2>${escapeHtml(title)}</h2>
    </header>
    ${body}
  `;
  modal.classList.remove("hidden");
  modal.setAttribute("aria-hidden", "false");

  modal.querySelector(".admin-modal-close").addEventListener("click", closeAdminModal);
  modal.addEventListener("click", (e) => {
    if (e.target === modal) closeAdminModal();
  });
  
  // Initialize location dropdowns if this is an exhibition form
  const exhibitionForm = modal.querySelector('form');
  if (exhibitionForm && exhibitionForm.querySelector('[name="country_id"]')) {
    const currentCountryId = exhibitionForm.querySelector('[name="country_id"]').value;
    const currentCityEn = exhibitionForm.querySelector('[name="city_en"]').getAttribute('data-initial');
    setupLocationDropdownsVisitor(exhibitionForm, currentCountryId, currentCityEn);
  }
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
        <strong>${currentCopy().adminMode}</strong>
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
  }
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
          <label class="admin-field-label">${currentCopy().fieldTitleKo}</label>
          <input class="admin-field-input" name="title_ko" value="${escapeHtml(current.title_ko)}" placeholder="${state.lang === 'ko' ? '한국어 제목' : 'Korean title'}" required />
        </div>
        <div class="admin-field">
          <label class="admin-field-label">${currentCopy().fieldTitleEn}</label>
          <input class="admin-field-input" name="title_en" value="${escapeHtml(current.title_en)}" placeholder="English title" required />
        </div>
      </div>
      <div class="admin-form-row triple">
        <div class="admin-field">
          <label class="admin-field-label">${currentCopy().fieldSlug}</label>
          <input class="admin-field-input" name="slug" value="${escapeHtml(current.slug)}" placeholder="my-exhibition" pattern="^[a-z0-9]+(?:-[a-z0-9]+)*$" required />
        </div>
        <div class="admin-field">
          <label class="admin-field-label">${currentCopy().fieldStatus}</label>
          <select class="admin-field-input" name="status">
            ${["ACTIVE", "ENDED", "HIDDEN"].map((s) => `<option value="${s}" ${current.status === s ? "selected" : ""}>${localizedStatusLabel(s)}</option>`).join("")}
          </select>
        </div>
        <div class="admin-field">
          <label class="admin-field-label">${currentCopy().fieldGallery}</label>
          <select class="admin-field-input" name="show_in_gallery">
            <option value="true" ${current.show_in_gallery !== false ? "selected" : ""}>${currentCopy().valueShow}</option>
            <option value="false" ${current.show_in_gallery === false ? "selected" : ""}>${currentCopy().valueHide}</option>
          </select>
        </div>
      </div>
      <div class="admin-form-row">
        <div class="admin-field">
          <label class="admin-field-label">${currentCopy().fieldSortOrder}</label>
          <input class="admin-field-input" name="sort_order" type="number" min="0" value="${escapeHtml(String(current.sort_order))}" placeholder="${state.lang === 'ko' ? '자동' : 'Auto'}" required />
        </div>
      </div>
      <div id="visitor-locations-section" class="admin-field" style="grid-column: 1 / -1; margin-bottom: 8px;">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
          <label class="admin-field-label" style="margin: 0; display: inline-flex; align-items: center; gap: 6px;">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path><circle cx="12" cy="10" r="3"></circle></svg>
            <span>${currentCopy().fieldLocations}</span>
          </label>
          <button type="button" id="btn-add-visitor-location" class="admin-mini-button" style="display: inline-flex; align-items: center; gap: 5px; font-size: 0.78rem; padding: 6px 12px; border-radius: 6px;">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"></path></svg>
            <span>${state.lang === 'ko' ? '장소 추가' : 'Add Location'}</span>
          </button>
        </div>
        <div id="visitor-locations-container" style="display: flex; flex-direction: column; gap: 10px;"></div>
        <div style="font-size: 0.78rem; color: var(--muted); margin-top: 6px;">
          * ${state.lang === 'ko' ? '여러 도시를 지정할 수 있으며 지도에 각 위치 마커가 생성됩니다.' : 'You can specify multiple cities; pins will be rendered on the map.'}
        </div>
      </div>
      <div class="admin-form-row">
        <div class="admin-field">
          <label class="admin-field-label">${currentCopy().fieldDescriptionKo}</label>
          <textarea class="admin-field-input" name="description_ko" rows="3" placeholder="${state.lang === 'ko' ? '한국어 설명' : 'Korean description'}">${escapeHtml(current.description_ko)}</textarea>
        </div>
        <div class="admin-field">
          <label class="admin-field-label">${currentCopy().fieldDescriptionEn}</label>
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
    `<option value="${ex.id}" ${String(ex.id) === String(preselectedExhibitionId) ? 'selected' : ''}>${escapeHtml(titleForExhibition(ex))} (${localizedStatusLabel(ex.status)})</option>`
  ).join("");
  return `
    <form id="admin-upload-form" class="admin-form">
      <div class="admin-form-row">
        <div class="admin-form-group">
          <label>${currentCopy().fieldExhibition} <span style="color:var(--muted);font-weight:400">(${currentCopy().fieldOptional})</span></label>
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
        <input id="admin-upload-input" name="files" type="file" accept=".jpg,.jpeg,.png,image/jpeg,image/png" multiple required style="position:absolute;inset:0;opacity:0;cursor:pointer;" />
      </div>
      <div id="admin-upload-preview" class="admin-upload-preview"></div>
      <div id="admin-upload-progress-wrap" style="display:none;margin-bottom:16px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
          <span style="font-size:12px;font-weight:600;color:var(--muted);">${currentCopy().uploadWait}</span>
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

async function handleAdminLoginSubmit(form) {
  const formData = new FormData(form);
  const payload = {
    email: formData.get("email"),
    password: formData.get("password"),
  };
  await requestJson("/api/admin/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  await verifyAdminSession();
  closeAdminModal();
  await refreshAdminViews();
}

function openLoginModal() {
  openAdminModal(
    currentCopy().adminLogin,
    `
      <form id="admin-login-form" class="admin-form">
        <div class="admin-form-row">
          <div class="admin-field">
            <label class="admin-field-label" for="admin-login-email">${currentCopy().fieldEmail}</label>
            <input id="admin-login-email" class="admin-field-input" name="email" type="email" placeholder="admin@example.com" autocomplete="email" required />
          </div>
        </div>
        <div class="admin-form-row">
          <div class="admin-field">
            <label class="admin-field-label" for="admin-login-password">${currentCopy().fieldPassword}</label>
            <input id="admin-login-password" class="admin-field-input" name="password" type="password" placeholder="••••••••" autocomplete="current-password" required />
          </div>
        </div>
        <div class="admin-form-actions">
          <button type="submit" class="admin-btn-primary">${currentCopy().adminSignIn}</button>
        </div>
      </form>
    `
  );
}

function openExhibitionModal(exhibition) {
  openAdminModal(exhibition ? currentCopy().adminEditTitle : currentCopy().adminCreateTitle, exhibitionFormHtml(exhibition));
  const container = document.getElementById("visitor-locations-container");
  const btnAdd = document.getElementById("btn-add-visitor-location");

  if (container) {
    const initialLocs = (exhibition && exhibition.locations && exhibition.locations.length > 0)
      ? exhibition.locations
      : (exhibition ? [{ country_id: exhibition.country_id, city_ko: exhibition.city_ko, city_en: exhibition.city_en, latitude: exhibition.latitude, longitude: exhibition.longitude }] : [{}]);

    initialLocs.forEach(loc => {
      container.appendChild(createVisitorLocationRowElement(loc));
    });

    if (btnAdd) {
      btnAdd.addEventListener("click", () => {
        container.appendChild(createVisitorLocationRowElement({}));
      });
    }
  }
}

async function openUploadModal(preselectedExhibitionId) {
  if (!state.adminExhibitions.length) {
    state.adminExhibitions = await requestJson("/api/admin/exhibitions", { auth: true }).catch(() => []);
  }
  openAdminModal(currentCopy().adminUploadTitle, uploadFormHtml(preselectedExhibitionId));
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

  const locContainer = document.getElementById("visitor-locations-container");
  if (locContainer) {
    payload.locations = collectLocationsFromVisitorContainer(locContainer);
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
    resetLightboxZoom();
    qs("#lightbox")?.classList.add("hidden");
  }

  qs("#close-lightbox")?.addEventListener("click", closeLightbox);
  qs("#lightbox")?.addEventListener("click", (event) => {
    if (event.target === qs("#lightbox")) closeLightbox();
  });

  // Lightbox prev/next
  qs("#lightbox-prev")?.addEventListener("click", () => {
    if (qs("#lightbox")?.classList.contains("lightbox-no-nav")) return;
    if (!state.feedItems.length) return;
    const img = qs("#lightbox-image");
    const currentSrc = img?.src || "";
    // img.src is absolute URL; webp_url may be relative — compare by suffix
    const idx = state.feedItems.findIndex((i) => currentSrc.endsWith(i.photo.webp_url));
    if (idx > 0) openLightbox(state.feedItems[idx - 1], 'prev');
  });
  qs("#lightbox-next")?.addEventListener("click", async () => {
    if (qs("#lightbox")?.classList.contains("lightbox-no-nav")) return;
    if (!state.feedItems.length) return;
    const img = qs("#lightbox-image");
    const currentSrc = img?.src || "";
    let idx = state.feedItems.findIndex((i) => currentSrc.endsWith(i.photo.webp_url));
    if (idx >= state.feedItems.length - 1 && !state.exhausted) {
      await loadFeed();
      idx = state.feedItems.findIndex((i) => currentSrc.endsWith(i.photo.webp_url));
    }
    if (idx >= 0 && idx < state.feedItems.length - 1) {
      openLightbox(state.feedItems[idx + 1], 'next');
    } else {
      updateLightboxNav();
    }
  });

  // Keyboard: Esc to close, arrow keys to navigate
  document.addEventListener("keydown", (event) => {
    if (event.repeat) return;
    const lightbox = qs("#lightbox");
    if (!lightbox || lightbox.classList.contains("hidden")) return;
    
    if (event.key === "Escape") closeLightbox();
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      qs("#lightbox-prev")?.click();
    }
    if (event.key === "ArrowRight") {
      event.preventDefault();
      qs("#lightbox-next")?.click();
    }
  });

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
  const lightboxEl = qs("#lightbox");

  function getTouchDist(touches) {
    const dx = touches[0].clientX - touches[1].clientX;
    const dy = touches[0].clientY - touches[1].clientY;
    return Math.sqrt(dx * dx + dy * dy);
  }

  if (lightboxEl) {
    lightboxEl.addEventListener("touchstart", (e) => {
      if (e.touches.length === 2) {
        // Pinch start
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

    lightboxEl.addEventListener("touchmove", (e) => {
      if (e.touches.length === 2 && isPinching) {
        // Pinch zoom
        const dist = getTouchDist(e.touches);
        lbZoomScale = Math.max(1, Math.min(5, pinchStartScale * (dist / pinchStartDist)));
        applyLightboxZoom();
        e.preventDefault();
      } else if (e.touches.length === 1 && lbZoomScale > 1) {
        // Pan while zoomed
        const dx = e.touches[0].clientX - panStartX;
        const dy = e.touches[0].clientY - panStartY;
        lbZoomX = panStartZoomX + dx;
        lbZoomY = panStartZoomY + dy;
        applyLightboxZoom();
        e.preventDefault();
      }
    }, { passive: false });

    lightboxEl.addEventListener("touchend", (e) => {
      if (isPinching) {
        isPinching = false;
        if (lbZoomScale <= 1.05) resetLightboxZoom();
        return;
      }

      // Double-tap to zoom
      const now = Date.now();
      if (now - lastTapTime < 300 && e.changedTouches.length === 1) {
        e.preventDefault();
        if (lbZoomScale > 1) {
          resetLightboxZoom();
        } else {
          lbZoomScale = 2.5;
          // Center zoom on tap point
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

      // Swipe navigation (only when NOT zoomed and NOT in no-nav mode)
      if (lbZoomScale <= 1 && !lightboxEl.classList.contains("lightbox-no-nav")) {
        const touchEndX = e.changedTouches[0].clientX;
        const touchEndY = e.changedTouches[0].clientY;
        const diffX = touchEndX - touchStartX;
        const diffY = touchEndY - touchStartY;

        if (Math.abs(diffX) > 50 && Math.abs(diffX) > Math.abs(diffY)) {
          if (diffX > 0) {
            qs("#lightbox-prev")?.click();
          } else {
            qs("#lightbox-next")?.click();
          }
        }
      }
    }, { passive: false });
  }

  document.addEventListener("click", async (event) => {
    const closeTrigger = event.target.closest("[data-admin-close]");
    if (closeTrigger) {
      closeAdminModal();
      return;
    }

    const button = event.target.closest(
      ".js-admin-mode-toggle, .js-admin-create-exhibition, .js-admin-edit-exhibition, .js-admin-delete-exhibition, .js-admin-open-upload, .js-admin-refresh, .js-admin-logout, .js-admin-delete-photo"
    );
    if (!button) return;
    try {
      if (button.classList.contains("js-admin-mode-toggle")) {
        state.editMode = !state.editMode;
        localStore.setItem("c2gno.admin.editMode", state.editMode ? "true" : "false");
        document.body.dataset.adminEdit = (state.adminIdentity && state.editMode) ? "true" : "false";
        if (state.exhibitions.length && (qs("#exhibition-grid") || qs("#exhibition-grid-archive"))) {
          renderExhibitions(state.exhibitions);
        }
        renderAdminDock();
        return;
      } else if (button.classList.contains("js-admin-create-exhibition")) {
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
        await requestJson("/api/admin/auth/logout", { method: "POST", auth: true });
        state.adminIdentity = null;
        state.adminExhibitions = [];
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
        await submitOnce(event.target, () => handleAdminLoginSubmit(event.target));
      } catch (error) {
        window.alert(error.message);
      }
    }
    if (event.target.matches("#admin-exhibition-form")) {
      event.preventDefault();
      try {
        await submitOnce(event.target, () => submitExhibitionForm(event.target));
      } catch (error) {
        window.alert(error.message);
      }
    }
    if (event.target.matches("#admin-upload-form")) {
      event.preventDefault();
      try {
        await submitOnce(event.target, () => submitUploadForm(event.target));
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
  await loadPublicExhibitions();
  if (page !== "home") {
    await loadFeed();
    setupFeedObserver();
  }

  if (page === 'home') await loadHomePreview();


}

init();

window.addEventListener("pageshow", async (event) => {
  if (!event.persisted) return;
  await verifyAdminSession();
  await refreshAdminViews();
});

// ── Location Dropdown Logic ───────────────────────────────
async function populateCitySelectVisitor(citySelect, countryId, selectedCityEn = "") {
  if (!citySelect) return;
  const requestId = Symbol();
  citySelect.cityRequestId = requestId;
  const english = state.lang === 'en';
  const placeholder = text => citySelect.replaceChildren(new Option(text, ''));
  citySelect.disabled = true;
  if (!countryId || !COUNTRY_DATA[countryId]) {
    placeholder(english ? 'Select country first' : '국가를 먼저 선택하세요');
    return;
  }
  placeholder(english ? 'Loading cities…' : '도시를 불러오는 중…');
  try {
    const cities = await getCitiesData(COUNTRY_DATA[countryId].iso2.toUpperCase());
    if (citySelect.cityRequestId !== requestId) return;
    placeholder(english ? 'Select city' : '도시 선택');
    for (const city of cities) {
      const option = new Option(city.name, city.name, false, city.name === selectedCityEn);
      option.dataset.lat = city.lat ?? '';
      option.dataset.lng = city.lng ?? '';
      citySelect.append(option);
    }
    if (selectedCityEn && !cities.some(city => city.name === selectedCityEn)) {
      citySelect.append(new Option(selectedCityEn, selectedCityEn, true, true));
    }
    citySelect.disabled = false;
  } catch {
    if (citySelect.cityRequestId !== requestId) return;
    placeholder(english ? 'Could not load cities. Select country again.' : '도시 로딩 실패. 국가를 다시 선택해주세요.');
    if (selectedCityEn) {
      citySelect.append(new Option(selectedCityEn, selectedCityEn, true, true));
      citySelect.disabled = false;
    }
  }
}

function createVisitorLocationRowElement(loc = {}) {
  const row = document.createElement("div");
  row.className = "visitor-loc-row";

  const countryId = loc.country_id || "";
  const cityKo = loc.city_ko || "";
  const cityEn = loc.city_en || "";
  const lat = loc.latitude !== null && loc.latitude !== undefined ? loc.latitude : "";
  const lng = loc.longitude !== null && loc.longitude !== undefined ? loc.longitude : "";

  const countryOptions = Object.keys(COUNTRY_DATA)
    .sort((a,b) => COUNTRY_DATA[a].nameEn.localeCompare(COUNTRY_DATA[b].nameEn))
    .map(id => {
      const c = COUNTRY_DATA[id];
      const selected = countryId === id ? "selected" : "";
      return `<option value="${id}" ${selected}>${c.nameEn} (${c.nameKo})</option>`;
    }).join("");

  row.innerHTML = `
    <div class="visitor-loc-header">
      <span class="visitor-loc-tag">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path><circle cx="12" cy="10" r="3"></circle></svg>
        <span>Location</span>
      </span>
      <button type="button" class="btn-remove-vloc location-btn-remove" title="Delete Location" aria-label="Delete Location">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"></path><path d="M10 11v6M14 11v6"></path><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"></path></svg>
        <span>Delete</span>
      </button>
    </div>
    <div class="visitor-loc-fields">
      <div>
        <label>Country</label>
        <select class="vloc-country-id">
          <option value="">-- Country --</option>
          ${countryOptions}
        </select>
      </div>
      <div>
        <label>City (EN)</label>
        <select class="vloc-city-en">
          <option value="">Select country first</option>
        </select>
      </div>
      <div>
        <label>City (KO)</label>
        <input type="text" class="vloc-city-ko" value="${escapeHtml(cityKo)}" placeholder="서울" />
      </div>
      <div>
        <label>Lat</label>
        <input type="number" step="any" class="vloc-latitude" value="${lat}" placeholder="37.5665" />
      </div>
      <div>
        <label>Lng</label>
        <input type="number" step="any" class="vloc-longitude" value="${lng}" placeholder="126.9780" />
      </div>
    </div>
  `;

  const countrySelect = row.querySelector(".vloc-country-id");
  const citySelect = row.querySelector(".vloc-city-en");
  const latInput = row.querySelector(".vloc-latitude");
  const lngInput = row.querySelector(".vloc-longitude");

  if (countryId) {
    populateCitySelectVisitor(citySelect, countryId, cityEn);
  }

  countrySelect.addEventListener("change", async () => {
    latInput.value = "";
    lngInput.value = "";
    row.querySelector(".vloc-city-ko").value = "";
    await populateCitySelectVisitor(citySelect, countrySelect.value);
  });

  citySelect.addEventListener("change", () => {
    const opt = citySelect.options[citySelect.selectedIndex];
    if (opt && opt.value) {
      if (opt.dataset.lat) latInput.value = opt.dataset.lat;
      if (opt.dataset.lng) lngInput.value = opt.dataset.lng;
    }
  });

  row.querySelector(".btn-remove-vloc").addEventListener("click", () => {
    row.remove();
  });

  return row;
}

function collectLocationsFromVisitorContainer(container) {
  if (!container) return [];
  const rows = container.querySelectorAll(".visitor-loc-row");
  const locations = [];
  rows.forEach((row, idx) => {
    const country_id = row.querySelector(".vloc-country-id")?.value || null;
    const city_en = row.querySelector(".vloc-city-en")?.value || null;
    const city_ko = row.querySelector(".vloc-city-ko")?.value || null;
    const latVal = row.querySelector(".vloc-latitude")?.value;
    const lngVal = row.querySelector(".vloc-longitude")?.value;
    const latitude = latVal ? parseFloat(latVal) : null;
    const longitude = lngVal ? parseFloat(lngVal) : null;

    if (country_id || city_en || city_ko || latitude !== null || longitude !== null) {
      locations.push({
        country_id,
        city_en,
        city_ko,
        latitude,
        longitude,
        sort_order: idx
      });
    }
  });
  return locations;
}
