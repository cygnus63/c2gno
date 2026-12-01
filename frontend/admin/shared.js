import { fetchJson } from "/assets/visitor/request.js?v=20260927";
import { localStore } from "/assets/visitor/storage.js?v=20260927";

export async function api(path, options = {}) {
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

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

// ── Toast notification ────────────────────────────────────
let toastTimer = null;

export function showToast(message, type = "success") {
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

// ── Page shell (called explicitly by app.js / settings.js; nothing runs at import) ──

// Authentication is carried by the server-managed HttpOnly cookie.
// Purge credentials left by older releases.
export function purgeLegacyAdminToken() {
  localStore.removeItem("c2gno.admin.token");
}

export function bindLogoutButton() {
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
}

export function bindThemeToggle() {
  const themeToggle = document.querySelector("#theme-toggle");
  if (themeToggle) {
    themeToggle.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", current);
      localStore.setItem("c2gno.theme", current);
    });
  }
}
