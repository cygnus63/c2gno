import { COUNTRY_DATA } from "./countries.js";

// cities.js (~9MB) is loaded lazily only when city dropdown is first opened
let _CITIES_DATA = null;
async function getCitiesData() {
  if (!_CITIES_DATA) {
    const mod = await import("./cities.js");
    _CITIES_DATA = mod.CITIES_DATA;
  }
  return _CITIES_DATA;
}

// ── DOM refs ─────────────────────────────────────────────
const authPanel      = document.querySelector("#auth-panel");
const dashboardPanel = document.querySelector("#dashboard-panel");
const loginForm      = document.querySelector("#login-form");
const authStatus     = document.querySelector("#auth-status");
const createStatus   = document.querySelector("#create-status");
const exhibitionForm = document.querySelector("#exhibition-form");
const exhibitionList = document.querySelector("#exhibition-list");
const refreshButton  = document.querySelector("#refresh-button");
const floatingRefreshButton = document.querySelector("#floating-refresh-button");
const logoutButton   = document.querySelector("#logout-button");

// New DOM refs
const filterSearch   = document.querySelector("#filter-search");
const filterStatus   = document.querySelector("#filter-status");
const openCreateModalBtn = document.querySelector("#open-create-modal");
const createModal    = document.querySelector("#create-modal");
const createModalClose = document.querySelector("#create-modal-close");

const storageKey = "c2gno.admin.token";

// ── Auth helpers ──────────────────────────────────────────
function getToken()        { return window.localStorage.getItem(storageKey); }
function setToken(token)   { window.localStorage.setItem(storageKey, token); }
function clearToken()      { window.localStorage.removeItem(storageKey); }

// ── API ───────────────────────────────────────────────────
async function api(path, options = {}) {
  const token   = getToken();
  const headers = new Headers(options.headers || {});
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(path, { credentials: "same-origin", ...options, headers });
  if (!response.ok) {
    if (response.status === 401) {
      clearToken();
      showAuth();
      throw new Error("로그인이 만료되었습니다.");
    }
    const payload = await response.json().catch(() => ({}));
    console.error(`API Error (${response.status}) on ${path}:`, payload);
    // Pydantic 422 returns detail as an array of validation errors
    let msg;
    if (Array.isArray(payload.detail)) {
      msg = payload.detail.map((e) => {
        const loc = Array.isArray(e.loc) ? `[${e.loc.join(" -> ")}] ` : "";
        return `${loc}${e.msg || JSON.stringify(e)}`;
      }).join(" / ");
    } else {
      msg = payload.detail || "요청에 실패했습니다.";
    }
    throw new Error(msg);
  }
  if (response.status === 204) return null;
  return response.json();
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

// ── Toast notification ────────────────────────────────────
let toastTimer = null;

function showToast(message, type = "success") {
  let toast = document.querySelector("#admin-toast");
  if (!toast) {
    toast = document.createElement("div");
    toast.id = "admin-toast";
    toast.style.cssText = `
      position:fixed; bottom:28px; left:50%; transform:translateX(-50%) translateY(12px);
      z-index:9999; padding:12px 20px; border-radius:999px;
      font-size:14px; font-weight:700; white-space:nowrap;
      box-shadow:0 8px 24px rgba(0,0,0,0.14);
      opacity:0; transition:opacity 0.22s ease, transform 0.22s ease;
      pointer-events:none;
    `;
    document.body.appendChild(toast);
  }
  toast.textContent = message;
  toast.style.background = type === "error" ? "#dc2626" : "#191919";
  toast.style.color = "#ffffff";
  requestAnimationFrame(() => {
    toast.style.opacity = "1";
    toast.style.transform = "translateX(-50%) translateY(0)";
  });
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transform = "translateX(-50%) translateY(12px)";
  }, 2800);
}

// ── Session ───────────────────────────────────────────────
async function login(email, password) {
  const payload = await api("/api/admin/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  setToken(payload.access_token);
}

// ── Mock data for local preview ─────────────────────────
function mockExhibitionsAdmin() {
  const GRADIENTS = [
    ["#0f0c29","#302b63","#24243e"],["#1a1a2e","#16213e","#0f3460"],["#0f2027","#203a43","#2c5364"],
    ["#232526","#414345","#6e6e6e"],["#141414","#2e2e2e","#888888"],["#0d0d0d","#1a1a1a","#4a4a4a"],
  ];
  function mockImg(label, idx) {
    const [c1,c2,c3] = GRADIENTS[idx % GRADIENTS.length];
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 400"><defs><linearGradient id="g${idx}" x1="0" x2="1" y1="0" y2="1"><stop offset="0%" stop-color="${c1}"/><stop offset="50%" stop-color="${c2}"/><stop offset="100%" stop-color="${c3}"/></linearGradient></defs><rect width="100%" height="100%" fill="url(#g${idx})"/><text x="50%" y="50%" fill="rgba(255,255,255,0.8)" font-size="22" text-anchor="middle" dominant-baseline="middle" font-family="sans-serif">${label}</text></svg>`;
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
  }
  const specs = ["Spain Alley","Seoul Night","Window Light","Transit Blur","Quiet Rain","Lisbon Sun","Stair Echo","Blue Hour","Room Tone"];
  const photos = specs.map((label, i) => ({
    id: i+1, exhibition_id: (i%3)+1, webp_url: mockImg(label, i), thumb_url: mockImg(label, i),
    original_filename: `${label.toLowerCase().replace(/ /g,"_")}.jpg`, processing_status: "READY",
  }));
  return [
    { id:1, slug:"spain-notes",      title_ko:"Spain Notes",     title_en:"Spain Notes",     description_ko:"골목과 오후의 그림자를 모은 여행 전시",  status:"ENDED",  sort_order:1, photos:[photos[0],photos[5],photos[6]] },
    { id:2, slug:"seoul-after-dark", title_ko:"Seoul After Dark", title_en:"Seoul After Dark", description_ko:"도시의 푸른 밤과 인공 조명을 기록한 전시", status:"ACTIVE", sort_order:2, photos:[photos[1],photos[7],photos[3]] },
    { id:3, slug:"interior-quiet",   title_ko:"Interior Quiet",   title_en:"Interior Quiet",   description_ko:"창과 벽, 실내의 정적을 따라간 장면들",   status:"HIDDEN", sort_order:3, photos:[photos[2],photos[4]] },
  ];
}

function renderMockDashboard() {
  renderExhibitions(mockExhibitionsAdmin());
}

// Detect local static preview (no real backend)
function isLocalPreview() {
  // Port 8095 is the proxy server with real backend, not a static preview
  const localPorts = ["8080","8081","8082","8083","8084","8085","8086","8087","8088","8089","8090","8091","8092","8093","8094"];
  return localPorts.includes(window.location.port);
}

async function ensureSession() {
  const token = getToken();
  const isDashboardPage = window.location.pathname.endsWith("/dashboard.html");

  // In local static preview, just show dashboard with mock data
  if (isLocalPreview() && isDashboardPage) {
    authPanel?.classList.add("hidden");
    dashboardPanel?.classList.remove("hidden");
    renderMockDashboard();
    return;
  }

  if (!token) {
    if (isDashboardPage) { window.location.href = "/admin/"; return; }
    authPanel?.classList.remove("hidden");
    dashboardPanel?.classList.add("hidden");
    return;
  }
  try {
    await api("/api/admin/me");
    if (!isDashboardPage) { window.location.href = "/admin/dashboard.html"; return; }
    authPanel?.classList.add("hidden");
    dashboardPanel?.classList.remove("hidden");
    await loadExhibitions();
  } catch {
    clearToken();
    if (isDashboardPage) { window.location.href = "/admin/"; return; }
    authPanel?.classList.remove("hidden");
    dashboardPanel?.classList.add("hidden");
  }
}

// ── Status chip helpers ───────────────────────────────────
const STATUS_META = {
  HIDDEN: { label: "Hidden",  cls: "hidden-status",  icon: `<svg width="10" height="10" viewBox="0 0 24 24" fill="none"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24M1 1l22 22" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>` },
  ACTIVE: { label: "Active",  cls: "active-status",  icon: `<svg width="10" height="10" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="4" fill="currentColor"/></svg>` },
  ENDED:  { label: "Ended",   cls: "ended-status",   icon: `<svg width="10" height="10" viewBox="0 0 24 24" fill="none"><path d="M20 6L9 17l-5-5" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>` },
};

function statusChips(exhibition) {
  return Object.entries(STATUS_META)
    .map(([value, meta]) => {
      const selected = value === exhibition.status ? " selected" : "";
      return `<button class="chip ${meta.cls}${selected}" data-action="status" data-id="${exhibition.id}" data-status="${value}" title="${value}로 변경">
        ${meta.icon} ${meta.label}
      </button>`;
    })
    .join("");
}

function galleryChips(exhibition) {
  const show = exhibition.show_in_gallery !== false;
  return `
    <button class="chip gallery-on-status${show ? ' selected' : ''}" data-action="gallery" data-id="${exhibition.id}" data-gallery="true" title="갤러리 표시">
      ${STATUS_META.ACTIVE.icon} Gallery On
    </button>
    <button class="chip gallery-off-status${!show ? ' selected' : ''}" data-action="gallery" data-id="${exhibition.id}" data-gallery="false" title="갤러리 숨김">
      ${STATUS_META.HIDDEN.icon} Gallery Off
    </button>
  `;
}

// ── Photo cards ───────────────────────────────────────────
function photoCards(photos, coverPhotoId, exhibitionId) {
  if (!photos.length) {
    return `<p style="color:var(--muted);font-size:13px;padding:4px 0;">아직 업로드된 사진이 없습니다.</p>`;
  }
  return photos.map((photo) => {
    const statusCls = (photo.processing_status || "").toLowerCase();
    const statusLabel = { READY: "완료", PENDING: "처리 중", FAILED: "실패" }[photo.processing_status] || photo.processing_status;
    const isCover = photo.id === coverPhotoId;
    return `
      <div class="photo-card${isCover ? ' is-cover' : ''}">
        <img src="${escapeHtml(photo.thumb_url || photo.webp_url || "")}" alt="${escapeHtml(photo.original_filename || "")}" loading="lazy" />
        <button class="photo-cover-btn${isCover ? ' active' : ''}" data-action="set-cover" data-exhibition-id="${exhibitionId}" data-photo-id="${photo.id}" aria-label="커버로 지정" title="커버로 지정">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="${isCover ? 'currentColor' : 'none'}"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
        </button>
        <button class="photo-delete-btn" data-action="delete-photo" data-photo-id="${photo.id}" aria-label="사진 삭제">
          <svg width="12" height="12" viewBox="0 0 18 18" fill="none"><path d="M1 1L17 17M17 1L1 17" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>
        </button>
        <div class="photo-card-footer">
          <span>${escapeHtml(photo.original_filename || "")}</span>
          <span class="photo-card-status ${statusCls}">${statusLabel}</span>
        </div>
      </div>`;
  }).join("");
}


// ── Modal & Filter Events ────────────────────────────────
openCreateModalBtn?.addEventListener("click", () => createModal?.classList.remove("hidden"));
createModalClose?.addEventListener("click", () => createModal?.classList.add("hidden"));
createModal?.addEventListener("click", (e) => { if (e.target === createModal) createModal.classList.add("hidden"); });

filterSearch?.addEventListener("input", () => renderExhibitions(cachedExhibitions));
filterStatus?.addEventListener("change", () => renderExhibitions(cachedExhibitions));

// ── Render exhibitions ────────────────────────────────────
function renderExhibitions(exhibitions) {
  if (!exhibitionList) return;
  
  // Apply filters
  let filtered = exhibitions;
  if (filterSearch && filterSearch.value) {
    const q = filterSearch.value.toLowerCase();
    filtered = filtered.filter(ex => 
      (ex.title_ko || "").toLowerCase().includes(q) || 
      (ex.title_en || "").toLowerCase().includes(q) || 
      (ex.slug || "").toLowerCase().includes(q)
    );
  }
  if (filterStatus && filterStatus.value !== "ALL") {
    filtered = filtered.filter(ex => ex.status === filterStatus.value);
  }

  if (!filtered.length) {
    exhibitionList.innerHTML = `<p style="color:var(--muted);font-size:14px;padding:8px 0;">조건에 맞는 전시가 없거나 생성된 전시가 없습니다.</p>`;
    return;
  }

  // Save expanded rows state before overwriting
  const expandedRowIds = new Set();
  exhibitionList.querySelectorAll('.exhibition-row.expanded').forEach(row => {
    expandedRowIds.add(Number(row.dataset.id));
  });

  exhibitionList.innerHTML = filtered.map((ex) => `
    <div class="exhibition-row" data-id="${ex.id}" draggable="true">
      <div class="row-header">
        <div class="drag-handle" title="드래그하여 순서 변경">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none"><path d="M8 6h8M8 12h8M8 18h8" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
        </div>
        <div class="row-info" data-action="toggle-accordion" data-id="${ex.id}">
          <h3>${escapeHtml(ex.title_ko)}</h3>
          <p>${ex.photos ? ex.photos.length : 0} Photos · /${escapeHtml(ex.slug)}</p>
        </div>
        <div class="row-controls">
          <div class="toggle-group" aria-label="전시 상태">
            <span class="toggle-indicator"></span>
            ${statusChips(ex)}
          </div>
          <span class="controls-divider"></span>
          <div class="toggle-group" aria-label="갤러리 노출 여부">
            <span class="toggle-indicator"></span>
            ${galleryChips(ex)}
          </div>
          <span class="controls-divider"></span>
          <div class="row-actions">
            <button class="btn-icon" data-action="edit" data-id="${ex.id}" title="수정" aria-label="전시 수정">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            </button>
            <button class="btn-icon" data-action="delete" data-id="${ex.id}" data-title="${escapeHtml(ex.title_ko)}" title="삭제" aria-label="전시 삭제" style="color:var(--danger);">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none"><polyline points="3 6 5 6 21 6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M10 11v6M14 11v6" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            </button>
            <button class="accordion-toggle" data-action="toggle-accordion" data-id="${ex.id}">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none"><path d="M6 9l6 6 6-6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            </button>
          </div>
        </div>
      </div>
      <div class="row-body-container">
        <div class="row-body" id="row-body-${ex.id}"></div>
      </div>
    </div>
  `).join("");

  // Attach Accordion Toggle for Lazy Rendering
  document.querySelectorAll("[data-action='toggle-accordion']").forEach(btn => {
    btn.addEventListener("click", () => {
      const row = btn.closest(".exhibition-row");
      const isExpanded = row.classList.contains("expanded");
      const exId = Number(row.dataset.id);
      
      row.classList.toggle("expanded");
      
      if (!isExpanded) {
        const body = document.querySelector(`#row-body-${exId}`);
        if (!body.innerHTML.trim()) {
          const ex = exhibitions.find(e => e.id === exId);
          body.innerHTML = `
            <div style="padding: 24px;">
              <div class="upload-section" style="border:none; padding:0 0 16px;">
                <div class="upload-section-title">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="17 8 12 3 7 8" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="12" y1="3" x2="12" y2="15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
                  사진 업로드
                </div>
                <label class="dropzone" data-exhibition-id="${ex.id}">
                  <div class="dropzone-icon">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none"><rect x="3" y="3" width="18" height="18" rx="3" stroke="currentColor" stroke-width="2"/><circle cx="8.5" cy="8.5" r="1.5" fill="currentColor"/><polyline points="21 15 16 10 5 21" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
                  </div>
                  <div class="dropzone-text">
                    <strong>클릭하거나 드래그하여 업로드</strong>
                    <span>JPG, PNG, WEBP 지원</span>
                  </div>
                  <input type="file" class="upload-input" data-id="${ex.id}" accept="image/*" multiple hidden />
                </label>
              </div>
              <div class="photo-grid" style="padding:0;">${photoCards(ex.photos || [], ex.cover_photo_id, ex.id)}</div>
            </div>
          `;
          attachInnerListeners(row, ex);
        }
      }
    });
  });

  // Attach basic row listeners
  attachRowListeners(exhibitions);
  
  // Attach Drag & Drop
  setupDragAndDrop();

  // ── Toggle indicator: position sliding pill behind selected chip ──
  initToggleIndicators();

  // Restore expanded rows state
  expandedRowIds.forEach(id => {
    const row = exhibitionList.querySelector(`.exhibition-row[data-id="${id}"]`);
    if (row) {
      const btn = row.querySelector("[data-action='toggle-accordion']");
      if (btn) btn.click();
    }
  });
}

function attachInnerListeners(row, ex) {
  const zone = row.querySelector(".dropzone");
  const input = row.querySelector(".upload-input");
  
  zone?.addEventListener("dragover",  (e) => { e.preventDefault(); zone.classList.add("drag-over"); });
  zone?.addEventListener("dragleave", ()  => zone.classList.remove("drag-over"));
  zone?.addEventListener("drop", async (e) => {
    e.preventDefault();
    zone.classList.remove("drag-over");
    await uploadFiles(ex.id, [...e.dataTransfer.files]);
  });
  input?.addEventListener("change", async () => {
    await uploadFiles(ex.id, [...input.files]);
    input.value = "";
  });

  row.querySelectorAll("[data-action='delete-photo']").forEach(btn => {
    btn.addEventListener("click", async () => {
      if (!confirm("이 사진을 삭제할까요?")) return;
      try {
        await api(`/api/admin/photos/${btn.dataset.photoId}`, { method: "DELETE" });
        showToast("사진이 삭제되었습니다.");
        await loadExhibitions();
      } catch (err) { showToast(err.message, "error"); }
    });
  });

  row.querySelectorAll("[data-action='set-cover']").forEach(btn => {
    btn.addEventListener("click", async () => {
      try {
        await api(`/api/admin/exhibitions/${btn.dataset.exhibitionId}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ cover_photo_id: Number(btn.dataset.photoId) }),
        });
        showToast("커버 사진이 지정되었습니다.");
        await loadExhibitions();
      } catch (err) { showToast(err.message, "error"); }
    });
  });
}

// ── Toggle indicator: sliding pill animation ──────────────
function positionIndicator(group) {
  const indicator = group.querySelector('.toggle-indicator');
  const selected = group.querySelector('.chip.selected');
  if (!indicator || !selected) {
    if (indicator) indicator.style.opacity = '0';
    return;
  }
  const groupRect = group.getBoundingClientRect();
  const chipRect = selected.getBoundingClientRect();
  indicator.style.width = chipRect.width + 'px';
  indicator.style.height = chipRect.height + 'px';
  indicator.style.left = (chipRect.left - groupRect.left) + 'px';
  indicator.style.top = (chipRect.top - groupRect.top) + 'px';
  indicator.style.opacity = '1';
}

function initToggleIndicators() {
  document.querySelectorAll('.toggle-group').forEach(group => {
    // Initial position (no animation on first render)
    requestAnimationFrame(() => {
      const indicator = group.querySelector('.toggle-indicator');
      if (indicator) indicator.style.transition = 'none';
      positionIndicator(group);
      // Re-enable transition after initial placement
      requestAnimationFrame(() => {
        if (indicator) indicator.style.transition = '';
      });
    });

    // Click: animate indicator to clicked chip
    group.querySelectorAll('.chip').forEach(chip => {
      chip.addEventListener('click', () => {
        // Immediately move selected class for visual feedback
        group.querySelectorAll('.chip').forEach(c => c.classList.remove('selected'));
        chip.classList.add('selected');
        positionIndicator(group);
      });
    });
  });
}

function attachRowListeners(exhibitions) {
  document.querySelectorAll("[data-action='status']").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      try {
        const newStatus = btn.dataset.status;
        await api(`/api/admin/exhibitions/${btn.dataset.id}/status`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ status: newStatus }),
        });
        
        if (newStatus === "HIDDEN") {
          await api(`/api/admin/exhibitions/${btn.dataset.id}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ show_in_gallery: false }),
          });
        }
        
        showToast(`상태가 ${newStatus}로 변경되었습니다.`);
        await loadExhibitions();
      } catch (err) { showToast(err.message, "error"); }
    });
  });

  document.querySelectorAll("[data-action='gallery']").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      try {
        await api(`/api/admin/exhibitions/${btn.dataset.id}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ show_in_gallery: btn.dataset.gallery === "true" }),
        });
        showToast(`갤러리 표시 상태가 변경되었습니다.`);
        await loadExhibitions();
      } catch (err) { showToast(err.message, "error"); }
    });
  });

  document.querySelectorAll("[data-action='edit']").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      openEditModal(exhibitions.find((ex) => ex.id === Number(btn.dataset.id)));
    });
  });

  document.querySelectorAll("[data-action='delete']").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      if (!confirm(`'${btn.dataset.title}' 전시를 삭제할까요? 사진도 함께 삭제됩니다.`)) return;
      try {
        await api(`/api/admin/exhibitions/${btn.dataset.id}`, { method: "DELETE" });
        showToast("전시가 삭제되었습니다.");
        await loadExhibitions();
      } catch (err) { showToast(err.message, "error"); }
    });
  });
}

function setupDragAndDrop() {
  const rows = document.querySelectorAll('.exhibition-row');
  let draggedRow = null;

  rows.forEach(row => {
    row.addEventListener('dragstart', (e) => {
      draggedRow = row;
      row.classList.add('is-dragging');
      e.dataTransfer.effectAllowed = 'move';
    });

    row.addEventListener('dragend', () => {
      row.classList.remove('is-dragging');
      draggedRow = null;
      rows.forEach(r => r.classList.remove('drag-over', 'drag-above', 'drag-below'));
    });

    row.addEventListener('dragover', (e) => {
      e.preventDefault();
      if (row === draggedRow) return;
      
      const rect = row.getBoundingClientRect();
      const mid = rect.top + rect.height / 2;
      
      if (e.clientY < mid) {
        row.classList.add('drag-above');
        row.classList.remove('drag-below');
      } else {
        row.classList.add('drag-below');
        row.classList.remove('drag-above');
      }
      row.classList.add('drag-over');
    });

    row.addEventListener('dragleave', () => {
      row.classList.remove('drag-over', 'drag-above', 'drag-below');
    });

    row.addEventListener('drop', async (e) => {
      e.preventDefault();
      row.classList.remove('drag-over', 'drag-above', 'drag-below');
      
      if (!draggedRow || draggedRow === row) return;
      
      const rect = row.getBoundingClientRect();
      const mid = rect.top + rect.height / 2;
      const parent = row.parentNode;
      
      if (e.clientY < mid) {
        parent.insertBefore(draggedRow, row);
      } else {
        parent.insertBefore(draggedRow, row.nextSibling);
      }
      
      const newOrder = Array.from(parent.querySelectorAll('.exhibition-row')).map(r => Number(r.dataset.id));
      
      try {
        await api('/api/admin/exhibitions/reorder', {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ exhibition_ids: newOrder })
        });
        showToast("순서가 저장되었습니다.");
        await loadExhibitions();
      } catch (err) {
        showToast(err.message, "error");
        await loadExhibitions();
      }
    });
  });
}
// ── Edit modal ────────────────────────────────────────────
function openEditModal(exhibition) {
  let modal = document.querySelector("#edit-modal");
  if (!modal) {
    modal = document.createElement("div");
    modal.id = "edit-modal";
    modal.className = "admin-modal-overlay";
    document.body.appendChild(modal);
  }

  modal.innerHTML = `
    <div class="admin-modal-box">
      <button id="edit-modal-close" class="admin-modal-close" aria-label="닫기">
        <svg width="14" height="14" viewBox="0 0 18 18" fill="none"><path d="M1 1L17 17M17 1L1 17" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>
      </button>
      <p class="admin-modal-eyebrow">Admin Mode</p>
      <h2 class="admin-modal-title">전시 수정</h2>
      <form id="edit-form" class="grid-form exhibition-grid-form" data-id="${exhibition.id}">
        <label class="col-span-6">
          한글 제목
          <input name="title_ko" value="${escapeHtml(exhibition.title_ko)}" required />
        </label>
        <label class="col-span-6">
          영문 제목
          <input name="title_en" value="${escapeHtml(exhibition.title_en)}" required />
        </label>
        <label class="col-span-4">
          Slug
          <input name="slug" value="${escapeHtml(exhibition.slug)}" required />
        </label>
        <label class="col-span-3">
          상태
          <select name="status">
            ${["ACTIVE","HIDDEN","ENDED"].map((s) => `<option value="${s}"${s === exhibition.status ? " selected" : ""}>${s}</option>`).join("")}
          </select>
        </label>
        <label class="col-span-3">
          갤러리 표시
          <select name="show_in_gallery">
            <option value="true"${exhibition.show_in_gallery !== false ? " selected" : ""}>Yes</option>
            <option value="false"${exhibition.show_in_gallery === false ? " selected" : ""}>No</option>
          </select>
        </label>
        <label class="col-span-2">
          정렬 순서
          <input name="sort_order" type="number" min="0" value="${exhibition.sort_order}" />
        </label>
        <div class="location-manage-section col-span-12">
          <div class="location-manage-header">
            <span class="location-manage-title">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path><circle cx="12" cy="10" r="3"></circle></svg>
              <span>전시 위치 목록 (Locations)</span>
            </span>
            <button type="button" id="btn-add-edit-location" class="btn-add-location-row">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"></path></svg>
              <span>장소 추가</span>
            </button>
          </div>
          <div id="edit-locations-container"></div>
        </div>
        <label class="col-span-6">
          한글 설명
          <textarea name="description_ko">${escapeHtml(exhibition.description_ko || "")}</textarea>
        </label>
        <label class="col-span-6">
          영문 설명
          <textarea name="description_en">${escapeHtml(exhibition.description_en || "")}</textarea>
        </label>
        <div class="wide col-span-12">
          <button type="submit" class="btn btn-primary">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="17 21 17 13 7 13 7 21" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="7 3 7 8 15 8" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            저장
          </button>
        </div>
      </form>
    </div>
  `;

  modal.classList.remove("hidden");

  const editForm = document.querySelector("#edit-form");
  const editLocContainer = editForm.querySelector("#edit-locations-container");
  const initialLocs = (exhibition.locations && exhibition.locations.length > 0)
    ? exhibition.locations
    : [{ country_id: exhibition.country_id, city_ko: exhibition.city_ko, city_en: exhibition.city_en, latitude: exhibition.latitude, longitude: exhibition.longitude }];

  initialLocs.forEach((loc) => {
    editLocContainer.appendChild(createLocationRowElement(loc));
  });
  updateLocationIndexes(editLocContainer);
  initLocationDragAndDrop(editLocContainer);

  document.querySelector("#btn-add-edit-location").addEventListener("click", () => {
    editLocContainer.appendChild(createLocationRowElement({}));
    updateLocationIndexes(editLocContainer);
  });

  document.querySelector("#edit-modal-close").addEventListener("click", () => modal.remove());
  modal.addEventListener("click", (e) => { if (e.target === modal) modal.remove(); });

  document.querySelector("#edit-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const payload = Object.fromEntries(fd.entries());
    payload.sort_order = Number(payload.sort_order || 0);
    payload.show_in_gallery = payload.show_in_gallery === "true";
    payload.locations = collectLocationsFromContainer(editLocContainer);

    try {
      await api(`/api/admin/exhibitions/${e.target.dataset.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      modal.remove();
      showToast("전시가 수정되었습니다.");
      await loadExhibitions();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

// ── Upload ────────────────────────────────────────────────
async function pollPhoto(photoId) {
  for (let i = 0; i < 20; i++) {
    const status = await api(`/api/admin/photos/${photoId}/status`);
    if (["READY", "FAILED"].includes(status.processing_status)) return status;
    await new Promise((r) => setTimeout(r, 1200));
  }
  return null;
}

async function uploadFiles(exhibitionId, files) {
  if (!files.length) return;
  console.log("=== Upload Debug ===", files.map(f => ({ name: f.name, size: f.size, type: f.type })));
  showToast(`${files.length}개 파일 준비 중...`);
  const formData = new FormData();
  let preparedCount = 0;

  for (const rawFile of files) {
    if (rawFile.size === 0) {
      showToast(`에러: '${rawFile.name || '파일'}'의 용량이 0바이트입니다. (Mac 사진 앱/iCloud에서 바로 드래그할 경우 발생할 수 있으니 폴더로 옮긴 후 올리거나 클릭하여 선택해주세요)`, "error");
      return;
    }
    try {
      const buffer = await rawFile.arrayBuffer();
      if (!buffer || buffer.byteLength === 0) {
        throw new Error("읽은 파일 데이터가 0바이트입니다");
      }
      const memoryFile = new File([buffer], rawFile.name || "photo.jpg", {
        type: rawFile.type || "image/jpeg",
        lastModified: rawFile.lastModified || Date.now(),
      });
      formData.append("files", memoryFile);
      formData.append("file", memoryFile);
      preparedCount++;
    } catch (readErr) {
      console.error("File read error:", readErr);
      showToast(`업로드 실패: '${rawFile.name || '파일'}'을(를) 브라우저에서 읽을 수 없습니다! (macOS 보안 권한이나 Mac 사진 앱 드래그 시 발생하는 오류입니다. 데스크톱/다운로드 폴더에 저장 후 '클릭'해서 선택해주세요!)`, "error");
      return;
    }
  }

  if (preparedCount === 0) return;
  showToast(`${preparedCount}개 파일 업로드 전송 중...`);
  try {
    const payload = await api(`/api/admin/exhibitions/${exhibitionId}/photos`, {
      method: "POST",
      body: formData,
    });
    let photoIds = [];
    if (payload.items) {
      photoIds = payload.items.map(item => item.photo_id);
    } else if (payload.photo_id) {
      photoIds = [payload.photo_id];
    }
    if (photoIds.length > 0) {
      showToast(`${photoIds.length}개 파일 처리 중...`);
      await Promise.all(photoIds.map(id => pollPhoto(id)));
    }
    showToast("업로드 및 처리 완료!");
  } catch (err) {
    showToast(err.message, "error");
  }
  await loadExhibitions();
}

// ── Load ──────────────────────────────────────────────────
async function loadExhibitions() {
  try {
    const exhibitions = await api("/api/admin/exhibitions");
    cachedExhibitions = exhibitions;
    renderExhibitions(exhibitions);
  } catch (err) {
    showToast(err.message, "error");
  }
}

// ── Inbox ─────────────────────────────────────────────────
let cachedExhibitions = [];

async function loadInbox() {
  const grid = document.querySelector("#inbox-grid");
  if (!grid) return;
  try {
    const [photos, exhibitions] = await Promise.all([
      api("/api/admin/photos/unassigned"),
      api("/api/admin/exhibitions"),
    ]);
    cachedExhibitions = exhibitions;
    renderInbox(photos, exhibitions);
  } catch (err) {
    showToast(err.message, "error");
  }
}

function renderInbox(photos, exhibitions) {
  const grid = document.querySelector("#inbox-grid");
  const badge = document.querySelector("#inbox-count");
  if (!grid) return;

  // Update badge
  if (badge) {
    badge.textContent = photos.length;
    badge.classList.toggle("hidden", photos.length === 0);
  }

  if (!photos.length) {
    grid.innerHTML = `<div class="inbox-empty">미배정 사진이 없습니다.</div>`;
    return;
  }

  const exhibitionOptions = exhibitions
    .map((ex) => `<option value="${ex.id}">${escapeHtml(ex.title_ko)}</option>`)
    .join("");

  grid.innerHTML = photos.map((photo) => `
    <div class="inbox-card" data-photo-id="${photo.id}">
      <img src="${escapeHtml(photo.thumb_url || photo.webp_url || "")}" alt="${escapeHtml(photo.original_filename || "")}" loading="lazy" />
      <div class="inbox-card-footer">
        <span>${escapeHtml(photo.original_filename || "")}</span>
        <select class="inbox-assign-select" data-photo-id="${photo.id}">
          <option value="">전시 선택...</option>
          ${exhibitionOptions}
        </select>
      </div>
    </div>
  `).join("");

  grid.querySelectorAll(".inbox-assign-select").forEach((sel) => {
    sel.addEventListener("change", async () => {
      const photoId = sel.dataset.photoId;
      const exhibitionId = sel.value;
      if (!exhibitionId) return;
      try {
        await api(`/api/admin/photos/${photoId}/assign`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ exhibition_id: Number(exhibitionId) }),
        });
        showToast("전시에 배정되었습니다.");
        await Promise.all([loadInbox(), loadExhibitions()]);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
}

// Backup logic has been moved to settings.js

// ── Tab switching ─────────────────────────────────────────
document.querySelectorAll(".admin-tab").forEach((tab) => {
  tab.addEventListener("click", async () => {
    document.querySelectorAll(".admin-tab").forEach((t) => t.classList.remove("active"));
    document.querySelectorAll(".admin-tab-panel").forEach((p) => p.classList.remove("active"));
    tab.classList.add("active");
    const panelId = `tab-${tab.dataset.tab}`;
    document.querySelector(`#${panelId}`)?.classList.add("active");
    if (tab.dataset.tab === "inbox") await loadInbox();
  });
});

// ── Event listeners ───────────────────────────────────────
loginForm?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const submitBtn = loginForm.querySelector('[type="submit"]');
  const fd = new FormData(loginForm);
  if (authStatus) { authStatus.textContent = "로그인 중..."; authStatus.className = "status-msg"; }
  if (submitBtn) submitBtn.disabled = true;
  try {
    await login(fd.get("email"), fd.get("password"));
    if (authStatus) authStatus.textContent = "";
    await ensureSession();
  } catch (err) {
    if (authStatus) { authStatus.textContent = err.message; authStatus.className = "status-msg error"; }
  } finally {
    if (submitBtn) submitBtn.disabled = false;
  }
});

exhibitionForm?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const submitBtn = exhibitionForm.querySelector('[type="submit"]');
  if (submitBtn) submitBtn.disabled = true;
  const fd = new FormData(exhibitionForm);
  const payload = Object.fromEntries(fd.entries());
  payload.sort_order = payload.sort_order ? Number(payload.sort_order) : undefined;
  if (payload.sort_order === undefined) delete payload.sort_order;
  if (payload.show_in_gallery) payload.show_in_gallery = payload.show_in_gallery === "true";
  
  const createLocContainer = exhibitionForm.querySelector("#create-locations-container");
  if (createLocContainer) {
    payload.locations = collectLocationsFromContainer(createLocContainer);
  }
  
  if (createStatus) { createStatus.textContent = ""; createStatus.className = "status-msg"; }
  try {
    await api("/api/admin/exhibitions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    exhibitionForm.reset();
    if (createStatus) { createStatus.textContent = "전시가 생성되었습니다."; createStatus.className = "status-msg success"; }
    showToast("전시가 생성되었습니다.");
    createModal?.classList.add("hidden");
    await loadExhibitions();
  } catch (err) {
    if (createStatus) { createStatus.textContent = err.message; createStatus.className = "status-msg error"; }
    showToast(err.message, "error");
  } finally {
    if (submitBtn) submitBtn.disabled = false;
  }
});

const handleRefresh = async () => {
  if (document.querySelector("#tab-inbox")?.classList.contains("active")) {
    await Promise.all([loadExhibitions(), loadInbox()]);
  } else {
    await loadExhibitions();
  }
  showToast("새로고침 완료");
};

refreshButton?.addEventListener("click", handleRefresh);
floatingRefreshButton?.addEventListener("click", handleRefresh);

logoutButton?.addEventListener("click", async () => {
  try {
    // Server-side: expire the HttpOnly cookie
    await fetch("/api/admin/auth/logout", { method: "POST", credentials: "same-origin" });
  } catch { /* ignore network errors on logout */ }
  clearToken();
  ensureSession();
});

// ── Keyboard: Escape closes any open modal ──────────────────────
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  const modal = document.querySelector(".admin-modal-overlay:not(.hidden)");
  if (modal) {
    modal.classList.add("hidden");
    e.preventDefault();
  }
  const createMod = document.querySelector("#create-modal:not(.hidden)");
  if (createMod) {
    createMod.classList.add("hidden");
    e.preventDefault();
  }
});

// ── Boot ──────────────────────────────────────────────────
ensureSession();

// ── Theme Toggle ──────────────────────────────────────────
const themeToggle = document.querySelector("#theme-toggle");
if (themeToggle) {
  themeToggle.addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", current);
    localStorage.setItem("c2gno.theme", current);
  });
}

// ── Location Dropdown Logic ───────────────────────────────
function populateCountrySelect(selectElement, selectedCountryId = "") {
  if (!selectElement) return;
  selectElement.innerHTML = `<option value="">-- 국가 선택 --</option>` + 
    Object.keys(COUNTRY_DATA).sort((a,b) => COUNTRY_DATA[a].nameEn.localeCompare(COUNTRY_DATA[b].nameEn)).map(id => {
      const c = COUNTRY_DATA[id];
      const selected = id === selectedCountryId ? "selected" : "";
      return `<option value="${id}" ${selected}>${c.nameEn} (${c.nameKo})</option>`;
    }).join("");
}

async function populateCitySelect(citySelect, countryId, selectedCityEn = "") {
  if (!citySelect) return;
  if (!countryId || !COUNTRY_DATA[countryId]) {
    citySelect.innerHTML = `<option value="">국가를 먼저 선택하세요</option>`;
    return;
  }
  const iso2 = COUNTRY_DATA[countryId].iso2.toUpperCase();
  // Load 9MB cities data on-demand only when first needed
  citySelect.innerHTML = `<option value="">도시 목록 불러오는 중...</option>`;
  const citiesData = await getCitiesData();
  const cities = citiesData[iso2] || [];
  citySelect.innerHTML = `<option value="">-- 도시 선택 --</option>` + 
    cities.map(c => {
      const selected = c.name === selectedCityEn ? "selected" : "";
      return `<option value="${c.name}" data-lat="${c.lat}" data-lng="${c.lng}" ${selected}>${c.name}</option>`;
    }).join("");
}

function createLocationRowElement(loc = {}) {
  const row = document.createElement("div");
  row.className = "location-row-item";

  const countryId = loc.country_id || "";
  const cityKo = loc.city_ko || "";
  const cityEn = loc.city_en || "";
  const lat = loc.latitude !== null && loc.latitude !== undefined ? loc.latitude : "";
  const lng = loc.longitude !== null && loc.longitude !== undefined ? loc.longitude : "";

  row.draggable = true;

  row.innerHTML = `
    <div class="location-row-header">
      <span class="location-row-tag loc-index-label">
        <span class="loc-drag-handle" title="드래그하여 순서 변경">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="5" r="1" fill="currentColor"/><circle cx="9" cy="12" r="1" fill="currentColor"/><circle cx="9" cy="19" r="1" fill="currentColor"/><circle cx="15" cy="5" r="1" fill="currentColor"/><circle cx="15" cy="12" r="1" fill="currentColor"/><circle cx="15" cy="19" r="1" fill="currentColor"/></svg>
        </span>
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path><circle cx="12" cy="10" r="3"></circle></svg>
        <span class="loc-index-text">장소</span>
      </span>
      <button type="button" class="btn-remove-loc location-btn-remove" title="장소 삭제" aria-label="장소 삭제">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"></path><path d="M10 11v6M14 11v6"></path><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"></path></svg>
        <span>삭제</span>
      </button>
    </div>
    <div class="location-fields-grid">
      <div>
        <label>국가</label>
        <select class="loc-country-id">
          <option value="">-- 국가 선택 --</option>
        </select>
      </div>
      <div>
        <label>도시 (EN)</label>
        <select class="loc-city-en">
          <option value="">국가를 먼저 선택하세요</option>
        </select>
      </div>
      <div>
        <label>도시 (KO)</label>
        <input type="text" class="loc-city-ko" value="${escapeHtml(cityKo)}" placeholder="서울" />
      </div>
      <div>
        <label>위도</label>
        <input type="number" step="any" class="loc-latitude" value="${lat}" placeholder="37.5665" />
      </div>
      <div>
        <label>경도</label>
        <input type="number" step="any" class="loc-longitude" value="${lng}" placeholder="126.9780" />
      </div>
    </div>
  `;

  const countrySelect = row.querySelector(".loc-country-id");
  const citySelect = row.querySelector(".loc-city-en");
  const latInput = row.querySelector(".loc-latitude");
  const lngInput = row.querySelector(".loc-longitude");

  populateCountrySelect(countrySelect, countryId);
  if (countryId) {
    populateCitySelect(citySelect, countryId, cityEn);
  }

  countrySelect.addEventListener("change", async () => {
    await populateCitySelect(citySelect, countrySelect.value);
    latInput.value = "";
    lngInput.value = "";
  });

  citySelect.addEventListener("change", () => {
    const opt = citySelect.options[citySelect.selectedIndex];
    if (opt && opt.value) {
      if (opt.dataset.lat) latInput.value = opt.dataset.lat;
      if (opt.dataset.lng) lngInput.value = opt.dataset.lng;
    }
  });

  row.querySelector(".btn-remove-loc").addEventListener("click", () => {
    const container = row.parentElement;
    row.remove();
    updateLocationIndexes(container);
  });

  return row;
}

function updateLocationIndexes(container) {
  if (!container) return;
  const rows = container.querySelectorAll(".location-row-item");
  rows.forEach((r, idx) => {
    const lbl = r.querySelector(".loc-index-text") || r.querySelector(".loc-index-label");
    if (lbl) lbl.textContent = `장소 #${idx + 1}`;
  });
}

function initLocationDragAndDrop(container) {
  if (!container) return;
  let draggingEl = null;

  // Use event delegation on the container for better performance
  container.addEventListener("dragstart", (e) => {
    const row = e.target.closest(".location-row-item");
    if (!row) return;
    draggingEl = row;
    // Delay adding class so the ghost image renders correctly
    requestAnimationFrame(() => row.classList.add("is-dragging"));
    e.dataTransfer.effectAllowed = "move";
  });

  container.addEventListener("dragend", () => {
    if (draggingEl) {
      draggingEl.classList.remove("is-dragging");
      draggingEl = null;
    }
    container.querySelectorAll(".drag-over").forEach(el => el.classList.remove("drag-over"));
    updateLocationIndexes(container);
  });

  container.addEventListener("dragover", (e) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = "move";
    const target = e.target.closest(".location-row-item");
    if (!target || target === draggingEl) return;
    container.querySelectorAll(".drag-over").forEach(el => el.classList.remove("drag-over"));
    target.classList.add("drag-over");
  });

  container.addEventListener("dragleave", (e) => {
    // Only remove if leaving the container entirely
    if (!container.contains(e.relatedTarget)) {
      container.querySelectorAll(".drag-over").forEach(el => el.classList.remove("drag-over"));
    }
  });

  container.addEventListener("drop", (e) => {
    e.preventDefault();
    const target = e.target.closest(".location-row-item");
    if (!target || !draggingEl || target === draggingEl) return;

    // Determine drop position: before or after target
    const targetRect = target.getBoundingClientRect();
    const targetMidY = targetRect.top + targetRect.height / 2;
    const targetMidX = targetRect.left + targetRect.width / 2;
    // For 2-column grid, use X midpoint; for 1-column, Y midpoint
    const isBefore = container.children.length > 1
      ? (e.clientY < targetMidY || (e.clientY === targetMidY && e.clientX < targetMidX))
      : e.clientY < targetMidY;

    if (isBefore) {
      container.insertBefore(draggingEl, target);
    } else {
      container.insertBefore(draggingEl, target.nextSibling);
    }

    target.classList.remove("drag-over");
    updateLocationIndexes(container);
  });
}

function collectLocationsFromContainer(container) {
  if (!container) return [];
  const rows = container.querySelectorAll(".location-row-item");
  const locations = [];
  rows.forEach((row, idx) => {
    const country_id = row.querySelector(".loc-country-id")?.value || null;
    const city_en = row.querySelector(".loc-city-en")?.value || null;
    const city_ko = row.querySelector(".loc-city-ko")?.value || null;
    const latVal = row.querySelector(".loc-latitude")?.value;
    const lngVal = row.querySelector(".loc-longitude")?.value;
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

// Initialize on page load for the create form
document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector("#exhibition-form");
  if (form) {
    const createLocContainer = form.querySelector("#create-locations-container");
    const btnAdd = form.querySelector("#btn-add-create-location");

    if (createLocContainer) {
      // Add initial location row
      createLocContainer.appendChild(createLocationRowElement({}));
      updateLocationIndexes(createLocContainer);
      initLocationDragAndDrop(createLocContainer);

      if (btnAdd) {
        btnAdd.addEventListener("click", () => {
          createLocContainer.appendChild(createLocationRowElement({}));
          updateLocationIndexes(createLocContainer);
        });
      }
    }

    form.addEventListener("submit", (e) => {
      // Intercept form submit payload and attach locations
      const createLocs = collectLocationsFromContainer(createLocContainer);
      form.dataset.locationsJson = JSON.stringify(createLocs);
    });
  }
});
