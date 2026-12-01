// Authenticated JSON fetch wrapper for /api/admin/*. Shared by app.js and settings.js.
// Throws Error(payload.detail || "요청에 실패했습니다.") on non-2xx; returns null on 204.

import { getToken } from "./auth.js";

export async function api(path, options = {}) {
  const token   = getToken();
  const headers = new Headers(options.headers || {});
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.detail || "요청에 실패했습니다.");
  }
  if (response.status === 204) return null;
  return response.json();
}
