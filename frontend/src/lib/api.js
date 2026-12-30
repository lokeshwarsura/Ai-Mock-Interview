const DEFAULT_URL = import.meta.env.DEV ? 'http://localhost:8001' : 'https://ai-interview-ldm8.onrender.com'
const BASE = (import.meta.env.VITE_API_URL || DEFAULT_URL).replace(/\/$/, '')
const TIMEOUT_MS = 90_000 // Free hosting can take about a minute to wake up.
const LOGIN_PATHS = ['/auth/login', '/auth/register']
const TOKEN_KEY = 'interview-practice-token'

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

export const token = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (value) => localStorage.setItem(TOKEN_KEY, value),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

let onSignedOut = () => {}
export function setSignedOutHandler(handler) {
  onSignedOut = handler
}

export async function api(path, { method = 'GET', body } = {}) {
  const headers = {}
  const sentToken = token.get()
  if (sentToken) headers.Authorization = `Bearer ${sentToken}`
  const isForm = body instanceof FormData
  if (body && !isForm) headers['Content-Type'] = 'application/json'

  let response
  try {
    response = await fetch(`${BASE}/api${path}`, {
      method,
      headers,
      body: isForm ? body : body && JSON.stringify(body),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    })
  } catch {
    throw new ApiError("Can't reach the server. Check your connection, then try again.", 0)
  }
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (response.ok) return data
  if (response.status === 401 && !LOGIN_PATHS.includes(path)) {
    token.clear()
    onSignedOut()
  }
  const detail = typeof data?.detail === 'string' ? data.detail : 'Something went wrong on the server. Try again.'
  throw new ApiError(detail, response.status)
}
