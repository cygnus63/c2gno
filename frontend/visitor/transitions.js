// CSS property support alone does not imply cross-document transitions.
(() => {
  const root = document.documentElement;
  // Safari can expose the transition events while still producing an uneven
  // full-page snapshot fade. Use native navigation there, including history.
  const isSafari = /Apple/.test(navigator.vendor) &&
    /Safari/.test(navigator.userAgent) &&
    !/CriOS|FxiOS|EdgiOS|OPiOS|Chrome|Chromium|Android/.test(navigator.userAgent);
  if (isSafari) {
    const skipSnapshotTransition = (event) => event.viewTransition?.skipTransition();
    window.addEventListener("pageswap", skipSnapshotTransition);
    window.addEventListener("pagereveal", skipSnapshotTransition);
  }
  if (!("onpagereveal" in window) || !("onpageswap" in window)) {
    root.classList.add("page-transition-fallback");
  }

  // Never restore an outgoing fade when returning via the browser cache.
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) {
      root.classList.remove("page-transition-fallback");
      document.body.classList.remove("page-leaving");
    }
  });
})();
