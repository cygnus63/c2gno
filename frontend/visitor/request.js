// Shared HTTP handling: failures retain status, and stalled requests can be retried.
export class RequestError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.name = 'RequestError';
    this.status = status;
  }
}

const ACCESS_TOKEN_PRESENT_COOKIE = 'access_token_present';

export function hasAccessTokenCookieMarker() {
  return document.cookie
    .split(';')
    .some((cookie) => cookie.trim().startsWith(`${ACCESS_TOKEN_PRESENT_COOKIE}=`));
}

export function clearAccessTokenCookieMarker() {
  document.cookie = `${ACCESS_TOKEN_PRESENT_COOKIE}=; Path=/; Max-Age=0; SameSite=Lax`;
}

export async function fetchJson(path, options = {}) {
  const { timeout = 30000, auth, ...init } = options;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  const english = document.documentElement.lang === 'en';
  try {
    const response = await fetch(path, { credentials: 'same-origin', ...init, signal: init.signal || controller.signal });
    if (!response.ok) {
      if (response.status === 401 && !path.endsWith('/auth/login')) {
        clearAccessTokenCookieMarker();
      }
      const payload = await response.json().catch(() => ({}));
      const messages = {
        401: path.endsWith('/auth/login')
          ? (english ? 'Check your email and password.' : '이메일과 비밀번호를 확인해주세요.')
          : (english ? 'Your session expired. Sign in again.' : '로그인이 만료되었습니다. 다시 로그인해주세요.'),
        403: english ? 'You do not have permission.' : '이 작업을 수행할 권한이 없습니다.',
        409: payload.detail === 'Slug already exists'
          ? (english ? 'This URL slug is already in use.' : '이미 사용 중인 Slug입니다. 다른 값을 입력해주세요.')
          : (english ? 'Data is in use. Please try again shortly.' : '다른 작업이 데이터를 사용 중입니다. 잠시 후 다시 시도해주세요.'),
        429: english ? 'Too many requests. Please try again in a minute.' : '요청이 너무 많습니다. 잠시 후 다시 시도해주세요.',
      };
      let detail = Array.isArray(payload.detail)
        ? payload.detail.map(e => `${(e.loc || []).slice(1).join('.')}: ${e.msg}`).join(' / ')
        : typeof payload.detail === 'string' ? payload.detail : '';
      if (response.status >= 500) detail = english ? 'The server is unavailable. Please try again.' : '서버에 연결할 수 없습니다. 잠시 후 다시 시도해주세요.';
      throw new RequestError(messages[response.status] || detail || (english ? 'Request failed. Please try again.' : '요청에 실패했습니다. 다시 시도해주세요.'), response.status);
    }
    if (response.status === 204) return null;
    try { return await response.json(); }
    catch { throw new RequestError(english ? 'Invalid server response. Please try again.' : '서버 응답을 읽을 수 없습니다. 다시 시도해주세요.'); }
  } catch (error) {
    if (error instanceof RequestError) throw error;
    throw new RequestError(english ? 'Connection failed or timed out. Please try again.' : '연결이 끊겼거나 응답이 지연되고 있습니다. 다시 시도해주세요.');
  } finally {
    clearTimeout(timer);
  }
}
