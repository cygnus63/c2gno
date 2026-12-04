// JSON request wrapper shared by app.js and exhibition.js.
// Adds a JSON Content-Type for non-FormData bodies, then delegates to main's
// shared fetchJson (../request.js — same URL + ?v= as the page imports, so the
// browser reuses the same module instance).
import { fetchJson } from "../request.js?v=20260927";

export async function requestJson(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  return fetchJson(path, { ...options, headers });
}
