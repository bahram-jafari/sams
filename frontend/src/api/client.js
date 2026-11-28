import axios from 'axios';

/** Access token lives in memory only (D-04); the refresh token is an HttpOnly cookie handled by the browser. */
let accessToken = null;
let onSessionLost = () => {};
export const setAccessToken = (t) => { accessToken = t; };
export const setSessionLostHandler = (fn) => { onSessionLost = fn; };

export const api = axios.create({ baseURL: '/api/v1', withCredentials: true });

api.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`;
  return config;
});

let refreshing = null;   // one shared refresh for all parallel 401 responses (Section 8.3)

export function refreshSession() {
  refreshing ??= api.post('/auth/refresh/').then((r) => {
    setAccessToken(r.data.access);
    return r.data;
  }).finally(() => { refreshing = null; });
  return refreshing;
}

api.interceptors.response.use(undefined, async (error) => {
  const req = error.config;
  const unauthorized = error.response?.status === 401;
  if (!unauthorized || !req || req._retried || (req.url || '').includes('/auth/')) throw error;
  req._retried = true;
  try {
    await refreshSession();
    req.headers.Authorization = `Bearer ${accessToken}`;
    return api(req);
  } catch {
    setAccessToken(null);
    onSessionLost();
    throw error;
  }
});

/** Normalise any failure to {status, code, message, details}. */
export function toApiError(err) {
  const data = err?.response?.data;
  if (data && typeof data === 'object' && data.code) {
    return { status: err.response.status, code: data.code, message: data.message, details: data.details || {} };
  }
  if (err?.response) return { status: err.response.status, code: 'ERROR', message: 'The request failed.', details: {} };
  return { status: 0, code: 'NETWORK', message: 'Cannot reach the server. Check your connection and try again.', details: {} };
}

/** First error message for a field from a details object. */
export const fieldError = (details, name) => {
  const v = details?.[name];
  return Array.isArray(v) ? v.join(' ') : v || '';
};

export const get = (url, params) => api.get(url, { params }).then((r) => r.data);
export const post = (url, body, config) => api.post(url, body, config).then((r) => r.data);
export const put = (url, body) => api.put(url, body).then((r) => r.data);
export const patch = (url, body, config) => api.patch(url, body, config).then((r) => r.data);
export const del = (url) => api.delete(url).then((r) => r.data);

/** Download a protected file or CSV through the API (the browser cannot send the bearer header on a link). */
export async function download(url, params, fallbackName = 'download') {
  const r = await api.get(url, { params, responseType: 'blob' });
  const disposition = r.headers['content-disposition'] || '';
  const match = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposition);
  const name = match ? decodeURIComponent(match[1]) : fallbackName;
  const href = URL.createObjectURL(r.data);
  const a = document.createElement('a');
  a.href = href;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(href);
}
