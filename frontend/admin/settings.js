// ============================================================
// c2gno Admin — entry script for settings.html (bot settings / backups)
// ============================================================
// Fixed shell (rarely edited) — shared helpers live in ./lib/:
//   lib/auth.js   getToken / clearToken (localStorage token)
//   lib/api.js    api() — authenticated fetch wrapper
//   lib/html.js   escapeHtml()
//   lib/toast.js  showToast()
//   lib/theme.js  bindThemeToggle()
//
// Sections in this file:
//   Logout / Setup Tabs / ensureSession()   page shell + auth gate (redirects to /admin/)
//   Bot Settings Logic                      loads system.* content keys into
//                                           #bot-settings-form / #auto-backup-form, saves them,
//                                           Telegram test button
//   Backup Logic                         *  backup table rows (renderBackups) + row actions
//                                           (download / delete / restore), create-backup button
//   Boot + Theme Toggle
//   (* = rendered UI: markup, labels, user-facing text)
// ============================================================

import { getToken, clearToken } from "./lib/auth.js";
import { api } from "./lib/api.js";
import { escapeHtml } from "./lib/html.js";
import { showToast } from "./lib/toast.js";
import { bindThemeToggle } from "./lib/theme.js";

document.querySelector("#logout-button")?.addEventListener("click", () => {
  clearToken();
  window.location.href = "/admin/";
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
  if (!getToken()) {
    window.location.href = "/admin/";
    return;
  }
  try {
    await api("/api/admin/me");
    loadSettings();
  } catch {
    clearToken();
    window.location.href = "/admin/";
  }
}

// Bot Settings Logic
async function loadSettings() {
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
  } catch (err) {
    showToast("설정을 불러오는데 실패했습니다.", "error");
  }
}

// Shared submit handler for #bot-settings-form and #auto-backup-form:
// PATCH each field as a content key (value_ko = value_en = value), then reload the scheduler.
async function saveSystemSettings(e, successMessage) {
  e.preventDefault();
  const formData = new FormData(e.target);
  const updates = [];
  
  for (let [key, value] of formData.entries()) {
    updates.push(api("/api/admin/content", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key, value_ko: value, value_en: value })
    }));
  }

  try {
    await Promise.all(updates);
    await api("/api/admin/system/reload-scheduler", { method: "POST" });
    showToast(successMessage);
  } catch (err) {
    showToast(err.message, "error");
  }
}

document.querySelector("#bot-settings-form")?.addEventListener("submit", (e) => saveSystemSettings(e, "설정이 저장되었습니다."));

document.querySelector("#auto-backup-form")?.addEventListener("submit", (e) => saveSystemSettings(e, "자동 백업 설정이 저장되었습니다."));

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
  try {
    const data = await api("/api/admin/backups");
    renderBackups(data.items || []);
  } catch (err) {
    showToast(err.message, "error");
  }
}

function renderBackups(backups) {
  const list = document.querySelector("#backup-list");
  if (!list) return;

  if (!backups.length) {
    list.innerHTML = `<tr><td colspan="4" style="text-align:center; padding:24px; color:var(--muted);">생성된 백업이 없습니다.</td></tr>`;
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
    <tr style="border-bottom:1px solid var(--border);">
      <td style="padding:12px 16px;"><strong>${escapeHtml(b.filename)}</strong></td>
      <td style="padding:12px 16px; color:var(--text-secondary);">${formatBytes(b.size)}</td>
      <td style="padding:12px 16px; color:var(--text-secondary);">${new Date(b.created_at).toLocaleString()}</td>
      <td style="padding:12px 16px; text-align:right;">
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
      const filename = btn.dataset.filename;
      if (!confirm(`정말로 '${filename}' 시점으로 복구하시겠습니까?\n이후 업로드된 데이터는 모두 손실됩니다!`)) return;
      showToast("복구를 진행합니다. 시간이 다소 소요될 수 있습니다...");
      try {
        await api(`/api/admin/backups/${encodeURIComponent(filename)}/restore`, { method: "POST" });
        showToast("복구가 완료되었습니다! 페이지를 새로고침합니다.", "success");
        setTimeout(() => window.location.reload(), 1500);
      } catch (err) {
        showToast(err.message, "error");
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
          headers: { "Authorization": `Bearer ${getToken()}` }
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
  showToast("백업 생성 중입니다...");
  try {
    await api("/api/admin/backups", { method: "POST" });
    showToast("백업이 성공적으로 생성되었습니다.");
    await loadBackups();
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    btn.disabled = false;
  }
});

ensureSession();

// Theme Toggle
bindThemeToggle();
