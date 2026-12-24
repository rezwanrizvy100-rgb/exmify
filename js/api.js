// Talks to the Django API. Every failure becomes an ApiError with a status.
export class ApiError extends Error {
  constructor(status, data) {
    super(data.error || data.detail || 'Could not reach the server.');
    this.status = status; // 0 means offline or timed out
    this.data = data;
  }

  get signedOut() {
    return this.status === 403 && /credentials/i.test(this.data.detail || '');
  }
}

const csrfToken = () => document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)?.[1] ?? '';

export async function api(path, body) {
  const file = body instanceof FormData; // photo uploads need longer on mobile data
  const options = { credentials: 'same-origin', signal: AbortSignal.timeout(file ? 90000 : 10000) };
  if (body !== undefined) {
    if (!csrfToken()) await fetch('/api/login/', { credentials: 'same-origin' }).catch(() => {});
    options.method = 'POST';
    options.headers = { 'X-CSRFToken': csrfToken() };
    if (!file) options.headers['Content-Type'] = 'application/json';
    options.body = file ? body : JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new ApiError(0, {});
  }
  const data = await response.json().catch(() => null);
  if (response.ok && data) return data;
  throw new ApiError(response.status, data ?? {});
}
