// Tiny DOM query helpers. No import-time side effects.

export function qs(selector) {
  return document.querySelector(selector);
}
