import re

with open('frontend/admin/app.js', 'r') as f:
    content = f.read()

# 1. Add new DOM refs
dom_refs = """const floatingRefreshButton = document.querySelector("#floating-refresh-button");
const logoutButton   = document.querySelector("#logout-button");

// New DOM refs
const filterSearch   = document.querySelector("#filter-search");
const filterStatus   = document.querySelector("#filter-status");
const openCreateModalBtn = document.querySelector("#open-create-modal");
const createModal    = document.querySelector("#create-modal");
const createModalClose = document.querySelector("#create-modal-close");
"""
content = content.replace('const floatingRefreshButton = document.querySelector("#floating-refresh-button");\nconst logoutButton   = document.querySelector("#logout-button");\n', dom_refs)

# 2. Add event listeners for Modal & Filter
events_code = """
// ── Modal & Filter Events ────────────────────────────────
openCreateModalBtn?.addEventListener("click", () => createModal?.classList.remove("hidden"));
createModalClose?.addEventListener("click", () => createModal?.classList.add("hidden"));
createModal?.addEventListener("click", (e) => { if (e.target === createModal) createModal.classList.add("hidden"); });

filterSearch?.addEventListener("input", () => renderExhibitions(cachedExhibitions));
filterStatus?.addEventListener("change", () => renderExhibitions(cachedExhibitions));

// ── Render exhibitions ────────────────────────────────────"""
content = content.replace('// ── Render exhibitions ────────────────────────────────────', events_code)

# 3. Replace renderExhibitions function
import re

new_render = """function renderExhibitions(exhibitions) {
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

  exhibitionList.innerHTML = filtered.map((ex) => `
    <div class="exhibition-row" data-id="${ex.id}" draggable="true">
      <div class="row-header">
        <div class="drag-handle" title="드래그하여 순서 변경">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none"><path d="M8 6h8M8 12h8M8 18h8" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
        </div>
        <div class="row-info" data-action="toggle-accordion" data-id="${ex.id}">
          <h3>${escapeHtml(ex.title_ko)} <small>/${escapeHtml(ex.slug)}</small></h3>
          <p>${ex.photos ? ex.photos.length : 0} Photos · Gallery: ${ex.show_in_gallery !== false ? 'Yes' : 'No'}</p>
        </div>
        <div class="row-chips">
          ${statusChips(ex)}
        </div>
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
      <div class="row-body" id="row-body-${ex.id}"></div>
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

function attachRowListeners(exhibitions) {
  document.querySelectorAll("[data-action='status']").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      try {
        await api(`/api/admin/exhibitions/${btn.dataset.id}/status`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ status: btn.dataset.status }),
        });
        showToast(`상태가 ${btn.dataset.status}로 변경되었습니다.`);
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
// ── Edit modal ────────────────────────────────────────────"""

pattern = re.compile(r'function renderExhibitions\(exhibitions\) \{.*?\n// ── Edit modal ────────────────────────────────────────────', re.DOTALL)
content = pattern.sub(new_render, content)

with open('frontend/admin/app.js', 'w') as f:
    f.write(content)
