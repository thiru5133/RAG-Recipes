export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

const envBaseUrl = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')
const baseUrl = import.meta.env.PROD ? '' : envBaseUrl

export function getApiBaseUrl() {
  return baseUrl
}

export async function request(path, init = {}) {
  const url = `${baseUrl}${path}`
  const response = await fetch(url, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init.headers || {}),
    },
  })

  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const message = body?.detail || `Request failed (${response.status})`
    throw new ApiError(message, response.status)
  }

  return response.json()
}
