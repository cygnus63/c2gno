// Theme toggle button (#theme-toggle) -> flips <html data-theme> and persists to localStorage "c2gno.theme".
// The initial theme is applied by the inline <script> in each HTML <head> (kept inline for FOUC prevention).
// Call bindThemeToggle() explicitly from the page entry script; nothing runs at import time.

export function bindThemeToggle() {
  const themeToggle = document.querySelector("#theme-toggle");
  if (themeToggle) {
    themeToggle.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", current);
      localStorage.setItem("c2gno.theme", current);
    });
  }
}
