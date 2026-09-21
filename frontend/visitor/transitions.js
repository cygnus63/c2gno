// CSS property support alone does not imply cross-document transitions.
(() => {
  const root = document.documentElement;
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
