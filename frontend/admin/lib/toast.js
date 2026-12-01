// Bottom-center toast notification (#admin-toast). Shared by app.js and settings.js.
// The element is created lazily on first call (no import-time DOM access).
// toastTimer is module state; each admin page loads exactly one entry script
// (index/dashboard -> app.js, settings -> settings.js), so there is one timer per page as before.

let toastTimer = null;

export function showToast(message, type = "success") {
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
