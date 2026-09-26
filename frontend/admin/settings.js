import { localStore, sessionStore } from "/assets/visitor/storage.js?v=20260927";
import { fetchJson, hasAccessTokenCookieMarker } from "/assets/visitor/request.js?v=20260927";
import "/assets/visitor/dialogs.js";
localStore.removeItem("c2gno.admin.token");

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  try {
    return await fetchJson(path, { ...options, headers });
  } catch (error) {
    if (error.status === 401 && !path.endsWith('/auth/login')) {
      if (!document.querySelector('#login-form')) window.location.replace('/admin/');
    }
    throw error;
  }
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

let toastTimer = null;
function showToast(message, type = "success") {
  let toast = document.querySelector("#admin-toast");
  if (!toast) {
    toast = document.createElement("div");
    toast.id = "admin-toast";
    toast.setAttribute("role", "status");
    toast.style.cssText = `
      position:fixed; bottom:28px; left:50%; transform:translateX(-50%) translateY(12px);
      z-index:9999; padding:12px 20px; border-radius:999px;
      font-size:14px; font-weight:700; white-space:normal; max-width:calc(100vw - 32px); overflow-wrap:anywhere;
      box-shadow:0 8px 24px rgba(0,0,0,0.14);
      opacity:0; transition:opacity 0.22s ease, transform 0.22s ease;
      pointer-events:none;
    `;
    document.body.appendChild(toast);
  }
  toast.textContent = message;
  toast.style.background = type === "error" ? "#b91c1c" : "var(--primary-bg)";
  toast.style.color = "var(--primary-fg)";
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

document.querySelector("#logout-button")?.addEventListener("click", async () => {
  const button = document.querySelector('#logout-button');
  if (button.disabled) return;
  button.disabled = true;
  try {
    await api('/api/admin/auth/logout', { method: 'POST' });
    window.location.replace('/admin/');
  } catch (error) {
    showToast(error.message + ' 로그아웃되지 않았습니다.', 'error');
  } finally {
    button.disabled = false;
  }
});

// Setup Tabs
document.querySelectorAll(".admin-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".admin-tab").forEach(t => t.classList.remove("active"));
    document.querySelectorAll(".admin-tab-panel").forEach(p => p.classList.remove("active"));
    tab.classList.add("active");
    document.querySelector(`#tab-${tab.dataset.tab}`).classList.add("active");
    if (tab.dataset.tab === "backups") loadBackups();
    if (tab.dataset.tab === "bot-settings") loadSettings();
  });
});

async function ensureSession() {
  if (!hasAccessTokenCookieMarker()) {
    window.location.replace('/admin/');
    return;
  }
  try {
    await api("/api/admin/me");
    loadSettings();
  } catch (error) {
    if (error.status === 401) {
      window.location.replace('/admin/');
    } else showToast(error.message, 'error');
  }
}

// Bot Settings Logic
function setSettingsReady(ready) {
  document.querySelectorAll("#bot-settings-form [type='submit'], #auto-backup-form [type='submit']")
    .forEach(button => { button.disabled = !ready; });
}

function showSettingsState(message, { error = false, retry = false } = {}) {
  const state = document.querySelector("#settings-load-state");
  if (!state) return;
  state.className = `admin-list-state${error ? " error" : ""}${message ? "" : " hidden"}`;
  state.replaceChildren();
  if (!message) return;
  const text = document.createElement("span");
  text.textContent = message;
  state.appendChild(text);
  if (retry) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "btn btn-secondary btn-sm";
    button.textContent = "다시 시도";
    button.addEventListener("click", loadSettings, { once: true });
    state.appendChild(button);
  }
}

async function loadSettings() {
  setSettingsReady(false);
  showSettingsState("설정을 불러오는 중...");
  try {
    const data = await api("/api/admin/content");
    const settings = data.items.filter(item => item.key.startsWith("system."));
    const form = document.querySelector("#bot-settings-form");
    const backupForm = document.querySelector("#auto-backup-form");
    
    settings.forEach(setting => {
      const input = form?.querySelector(`[name="${setting.key}"]`);
      if (input) {
        input.value = setting.value_en;
      }
      const bInput = backupForm?.querySelector(`[name="${setting.key}"]`);
      if (bInput) {
        bInput.value = setting.value_en;
      }
    });
    showSettingsState("");
    setSettingsReady(true);
  } catch (err) {
    showSettingsState(err.message || "설정을 불러오지 못했습니다.", { error: true, retry: true });
  }
}

async function saveSettingsForm(form, successMessage) {
  const button = form.querySelector('[type="submit"]');
  if (button.disabled) return;
  button.disabled = true;
  try {
    const items = Object.fromEntries(new FormData(form).entries());
    await api("/api/admin/content/system", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ items }),
    });
    showToast(successMessage);
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    button.disabled = false;
  }
}

document.querySelector("#bot-settings-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  await saveSettingsForm(e.target, "설정이 저장되었습니다.");
});

document.querySelector("#auto-backup-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  await saveSettingsForm(e.target, "자동 백업 설정이 저장되었습니다.");
});

document.querySelector("#btn-test-telegram")?.addEventListener("click", async () => {
  const btn = document.querySelector("#btn-test-telegram");
  btn.disabled = true;
  showToast("테스트 알림 전송 중...");
  try {
    await api("/api/admin/system/test-telegram", { method: "POST" });
    showToast("테스트 알림이 성공적으로 전송되었습니다.", "success");
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    btn.disabled = false;
  }
});

// Backup Logic
async function loadBackups() {
  const list = document.querySelector("#backup-list");
  if (!list) return;
  list.innerHTML = '<tr><td colspan="4"><div class="admin-list-state" role="status">백업 목록을 불러오는 중...</div></td></tr>';
  try {
    const data = await api("/api/admin/backups");
    renderBackups(data.items || []);
  } catch (err) {
    list.innerHTML = '<tr><td colspan="4"><div class="admin-list-state" role="status"><span>백업 목록을 불러오지 못했습니다.</span><button type="button">다시 시도</button></div></td></tr>';
    list.querySelector('button').addEventListener('click', loadBackups, { once: true });
    showToast(err.message, "error");
  }
}

function renderBackups(backups) {
  const list = document.querySelector("#backup-list");
  if (!list) return;

  if (!backups.length) {
    list.innerHTML = '<tr><td colspan="4"><div class="admin-list-state" role="status">생성된 백업이 없습니다.</div></td></tr>';
    return;
  }

  function formatBytes(bytes, decimals = 2) {
    if (!+bytes) return '0 Bytes';
    const k = 1024;
    const dm = decimals < 0 ? 0 : decimals;
    const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB', 'PB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(dm))} ${sizes[i]}`;
  }

  list.innerHTML = backups.map((b) => `
    <tr style="border-bottom:1px solid var(--line);">
      <td data-label="파일명" style="padding:12px 16px;"><strong>${escapeHtml(b.filename)}</strong></td>
      <td data-label="크기" style="padding:12px 16px; color:var(--muted);">${formatBytes(b.size)}</td>
      <td data-label="생성 일시" style="padding:12px 16px; color:var(--muted);">${new Date(b.created_at).toLocaleString()}</td>
      <td data-label="작업" class="backup-actions" style="padding:12px 16px; text-align:right;">
        <button class="btn btn-ghost btn-sm" data-action="download-backup" data-filename="${escapeHtml(b.filename)}">
          내보내기
        </button>
        <button class="btn btn-ghost btn-sm" data-action="delete-backup" data-filename="${escapeHtml(b.filename)}" style="color:var(--danger);">
          삭제
        </button>
        <button class="btn btn-ghost btn-sm" data-action="restore-backup" data-filename="${escapeHtml(b.filename)}" style="color:var(--danger);">
          복구
        </button>
      </td>
    </tr>
  `).join("");

  list.querySelectorAll("[data-action='restore-backup']").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (btn.disabled) return;
      const filename = btn.dataset.filename;
      if (!confirm(`정말로 '${filename}' 시점으로 복구하시겠습니까?\n이후 업로드된 데이터는 모두 손실됩니다!`)) return;
      btn.disabled = true;
      showToast("복구를 진행합니다. 시간이 다소 소요될 수 있습니다...");
      try {
        await api(`/api/admin/backups/${encodeURIComponent(filename)}/restore`, { method: "POST" });
        showToast("복구가 완료되었습니다! 페이지를 새로고침합니다.", "success");
        setTimeout(() => window.location.reload(), 1500);
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        btn.disabled = false;
      }
    });
  });

  list.querySelectorAll("[data-action='delete-backup']").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const filename = btn.dataset.filename;
      if (!confirm(`정말로 '${filename}' 백업을 삭제하시겠습니까?\n이 작업은 되돌릴 수 없습니다.`)) return;
      try {
        await api(`/api/admin/backups/${encodeURIComponent(filename)}`, { method: "DELETE" });
        showToast("백업이 삭제되었습니다.", "success");
        await loadBackups();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });

  list.querySelectorAll("[data-action='download-backup']").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const filename = btn.dataset.filename;
      showToast("백업 파일을 다운로드 중입니다...");
      try {
        const response = await fetch(`/api/admin/backups/${encodeURIComponent(filename)}/download`, {
          credentials: "same-origin"
        });
        if (!response.ok) {
          const body = await response.json().catch(() => ({}));
          throw new Error(body.detail || "다운로드에 실패했습니다.");
        }
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        a.remove();
        showToast("다운로드가 완료되었습니다.", "success");
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
}

document.querySelector("#btn-create-backup")?.addEventListener("click", async () => {
  const btn = document.querySelector("#btn-create-backup");
  btn.disabled = true;
  showToast("백업 준비 중...", "info");
  
  try {
    // 1. 비동기 백업 트리거
    await api("/api/admin/backups", { method: "POST" });
    
    // 2. 상태 폴링 시작
    const pollInterval = setInterval(async () => {
      try {
        const statusRes = await api("/api/admin/backups/status");
        
        if (statusRes.state === "running") {
          showToast(`[${statusRes.progress}%] ${statusRes.message}`, "info");
        } else if (statusRes.state === "completed") {
          clearInterval(pollInterval);
          showToast("백업이 성공적으로 생성되었습니다.", "success");
          btn.disabled = false;
          await loadBackups();
        } else if (statusRes.state === "skipped") {
          clearInterval(pollInterval);
          showToast(statusRes.message, "info"); // 변경 없음 스킵 메시지
          btn.disabled = false;
        } else if (statusRes.state === "error") {
          clearInterval(pollInterval);
          showToast(statusRes.message, "error");
          btn.disabled = false;
        }
      } catch (err) {
        clearInterval(pollInterval);
        showToast("상태 확인 중 오류: " + err.message, "error");
        btn.disabled = false;
      }
    }, 1000); // 1초마다 상태 확인
    
  } catch (err) {
    showToast(err.message, "error");
    btn.disabled = false;
  }
});

ensureSession();

window.addEventListener("pageshow", (event) => {
  if (event.persisted) ensureSession();
});

// Theme Toggle
const themeToggle = document.querySelector("#theme-toggle");
if (themeToggle) {
  themeToggle.addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", current);
    localStore.setItem("c2gno.theme", current);
  });
}
