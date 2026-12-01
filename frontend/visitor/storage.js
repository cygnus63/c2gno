// Storage can be disabled by browser policy or fail when its quota is full.
// Keep controls usable for the current page even when persistence is unavailable.
function safeStorage(name) {
  const fallback = new Map();
  return {
    getItem(key) {
      if (fallback.has(key)) return fallback.get(key);
      try { return window[name].getItem(key); } catch { return null; }
    },
    setItem(key, value) {
      fallback.set(key, String(value));
      try { window[name].setItem(key, String(value)); } catch { /* Memory fallback. */ }
    },
    removeItem(key) {
      fallback.set(key, null);
      try { window[name].removeItem(key); } catch { /* Memory fallback. */ }
    },
  };
}
export const localStore = safeStorage('localStorage');
export const sessionStore = safeStorage('sessionStorage');
