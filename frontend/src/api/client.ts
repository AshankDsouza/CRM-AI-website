const TOKEN_KEY = 'crm_token'

export const tokenStore = {
  get: (): string | null => localStorage.getItem(TOKEN_KEY),
  set: (token: string): void => localStorage.setItem(TOKEN_KEY, token),
  clear: (): void => localStorage.removeItem(TOKEN_KEY),
}

type HttpMethod = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'

interface RequestOptions {
  method?: HttpMethod
  body?: unknown
}

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

interface ValidationIssue {
  msg: string
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isValidationIssue(value: unknown): value is ValidationIssue {
  return isRecord(value) && typeof value.msg === 'string'
}

function errorMessage(data: unknown, status: number): string {
  const detail = isRecord(data) ? data.detail : undefined
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const messages = detail.filter(isValidationIssue).map((d) => d.msg)
    if (messages.length > 0) return messages.join(', ')
  }
  return `Request failed (${status})`
}

export async function api<T>(path: string, { method = 'GET', body }: RequestOptions = {}): Promise<T> {
  const isForm = body instanceof FormData
  const headers: Record<string, string> = {}
  // For FormData the browser sets multipart Content-Type (with boundary) itself.
  if (!isForm) headers['Content-Type'] = 'application/json'
  const token = tokenStore.get()
  if (token) headers.Authorization = `Bearer ${token}`

  const init: RequestInit = { method, headers }
  if (isForm) init.body = body
  else if (body !== undefined) init.body = JSON.stringify(body)

  const res = await fetch(`/api${path}`, init)
  const data: unknown = await res.json().catch(() => null)

  if (!res.ok) throw new ApiError(errorMessage(data, res.status), res.status)
  return data as T
}
