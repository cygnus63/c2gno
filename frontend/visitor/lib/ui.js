// Fixed page-shell behaviours shared by app.js and exhibition.js
// (hamburger menu, hidden admin-login trigger, upload preview, single-flight form submit).
// Nothing runs at import time; each function binds listeners only when called.

import { qs } from "./dom.js?v=20261201";

// Page-level (document/window) listeners of the current setupHamburger call.
let hamburgerListeners = null;

// `getCopy` is called lazily on every open/close and must return an object
// with `openMenu` / `closeMenu` labels for the current language.
// Safe to call again after the header is re-rendered (exhibition.js does on every
// reload): the previous call's document/window listeners are removed, not stacked.
export function setupHamburger(getCopy) {
  const btn = qs("#hamburger");
  const nav = qs("#site-nav");
  if (!btn || !nav) return;
  hamburgerListeners?.abort();
  hamburgerListeners = new AbortController();
  const { signal } = hamburgerListeners;

  function openMenu() {
    document.body.classList.add("nav-open");
    btn.setAttribute("aria-expanded", "true");
    btn.setAttribute("aria-label", getCopy().closeMenu);
  }
  function closeMenu() {
    document.body.classList.remove("nav-open");
    btn.setAttribute("aria-expanded", "false");
    btn.setAttribute("aria-label", getCopy().openMenu);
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
  }, { signal });

  // Close on Escape key
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.body.classList.contains("nav-open")) closeMenu();
  }, { signal });

  // Close when clicking outside nav/hamburger on overlay
  document.addEventListener("click", (e) => {
    if (
      document.body.classList.contains("nav-open") &&
      !e.target.closest("#site-nav") &&
      !e.target.closest("#hamburger")
    ) {
      closeMenu();
    }
  }, { signal });
}

// Hidden admin login: 5 quick clicks (each within 500ms) on the footer text.
// `isAdmin` is evaluated on every click; `onTrigger` opens the login modal.
export function bindFooterLoginTrigger(isAdmin, onTrigger) {
  let footerClickCount = 0;
  let footerClickTimer = null;
  const footerInner = qs(".footer-inner");
  if (footerInner) {
    footerInner.addEventListener("click", () => {
      if (isAdmin()) return;
      footerClickCount++;
      clearTimeout(footerClickTimer);
      if (footerClickCount >= 5) {
        footerClickCount = 0;
        onTrigger();
      } else {
        footerClickTimer = setTimeout(() => {
          footerClickCount = 0;
        }, 500);
      }
    });
  }
}

// File preview on selection inside the admin upload form (call right after the form is rendered).
export function bindUploadPreview() {
  const input = document.getElementById("admin-upload-input");
  const preview = document.getElementById("admin-upload-preview");
  if (input && preview) {
    let previewUrls = [];
    input.addEventListener("change", () => {
      // Release the previous selection's object URLs along with its previews.
      previewUrls.forEach((url) => URL.revokeObjectURL(url));
      previewUrls = [];
      preview.innerHTML = "";
      [...input.files].forEach((file) => {
        const url = URL.createObjectURL(file);
        previewUrls.push(url);
        const img = document.createElement("img");
        img.src = url;
        img.alt = file.name;
        preview.appendChild(img);
      });
    });
  }
}

// Runs `action` at most once at a time per form: disables the submit button and
// marks the form busy until the action settles. Returns undefined if already submitting.
export async function submitOnce(form, action) {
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
