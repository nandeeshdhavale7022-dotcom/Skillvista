const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

export class ApiError extends Error {
  readonly requiresLogin: boolean
  readonly status?: number

  constructor(
    message: string,
    requiresLogin = false,
    status?: number,
  ) {
    super(message)
    this.name = 'ApiError'
    this.requiresLogin = requiresLogin
    this.status = status
  }
}

export async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')

  let response: Response
  try {
    response = await fetch(`${apiBaseUrl}${path}`, {
      ...init,
      credentials: 'same-origin',
      headers,
    })
  } catch {
    throw new ApiError('Cannot reach the Flask backend. Start the backend and try again.')
  }

  const contentType = response.headers.get('content-type') || ''
  if (!contentType.includes('application/json')) {
    const redirectedPath = response.redirected ? new URL(response.url).pathname : ''
    if (redirectedPath === '/login' || response.status === 401) {
      throw new ApiError('Your session has ended. Log in to continue.', true, response.status)
    }
    if (response.status === 403) {
      throw new ApiError('Administrator access is required for this action.', false, 403)
    }
    throw new ApiError(
      `The backend returned an unexpected response (${response.status}).`,
      false,
      response.status,
    )
  }

  const payload = (await response.json()) as T & { message?: string }
  if (!response.ok) {
    throw new ApiError(payload.message || `The request failed (${response.status}).`, false, response.status)
  }
  return payload
}
