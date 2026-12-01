// JSON fetch helper shared by app.js and exhibition.js.
// The caller passes the current admin token explicitly (each page keeps it in its own `state`).

export async function requestJson(path, options = {}, adminToken = "") {
  const headers = new Headers(options.headers || {});
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (options.auth && adminToken) {
    headers.set("Authorization", `Bearer ${adminToken}`);
  }
  const response = await fetch(path, {
    ...options,
    headers,
  });
  if (!response.ok) {
    let detail = "Request failed";
    try {
      const payload = await response.json();
      detail = payload.detail || detail;
    } catch {
      detail = response.statusText || detail;
    }
    throw new Error(detail);
  }
  if (response.status === 204) return null;
  return response.json();
}
