// Vite proxies /api to FastAPI in development. Set VITE_API_URL to an absolute
// API base URL when deploying frontend and backend separately.
const API = (import.meta.env.VITE_API_URL || '/api/v1').replace(/\/+$/, '')
export const API_BASE = API

export type SessionUser = { id: number; username: string; full_name: string; role: string }

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = sessionStorage.getItem('access_token')
  const headers = new Headers(options.headers)
  headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)
  let response: Response
  try {
    response = await fetch(`${API}${path}`, { ...options, headers })
  } catch {
    throw new Error('Cannot reach the backend. Check the API URL and backend deployment, then try again.')
  }
  if (!response.ok) {
    const error = await response.json().catch(() => ({
      detail: response.status >= 500
        ? 'Backend service unavailable. Check the backend deployment logs.'
        : 'Request failed',
    }))
    throw new Error(error.detail ?? `Request failed (${response.status})`)
  }
  return response.json() as Promise<T>
}

export async function login(username: string, password: string) {
  const result = await request<{ access_token: string; user: SessionUser }>('/auth/login', {
    method: 'POST', body: JSON.stringify({ username, password }),
  })
  sessionStorage.setItem('access_token', result.access_token)
  return result.user
}
