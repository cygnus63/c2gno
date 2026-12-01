// Admin access-token storage (localStorage). Shared by app.js and settings.js.
// No import-time side effects: localStorage is only touched when a function is called.

const storageKey = "c2gno.admin.token";

export function getToken()        { return window.localStorage.getItem(storageKey); }
export function setToken(token)   { window.localStorage.setItem(storageKey, token); }
export function clearToken()      { window.localStorage.removeItem(storageKey); }
