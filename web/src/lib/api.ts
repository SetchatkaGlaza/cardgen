// Клиент API. Сессия — httpOnly-cookie, поэтому токены в JS не хранятся.
// Access живёт 15 минут: при ответе 401 «token_expired» один раз обновляем сессию и повторяем запрос.

export class ApiError extends Error {
  status: number
  data: unknown
  constructor(status: number, message: string, data?: unknown) {
    super(message)
    this.status = status
    this.data = data
  }
}

let refreshing: Promise<boolean> | null = null

async function refresh(): Promise<boolean> {
  if (!refreshing) {
    refreshing = fetch('/api/auth/refresh', { method: 'POST', credentials: 'include' })
      .then((r) => r.ok)
      .catch(() => false)
      .finally(() => setTimeout(() => (refreshing = null), 0))
  }
  return refreshing
}

function messageOf(data: unknown, status: number): string {
  if (data && typeof data === 'object' && 'detail' in data) {
    const d = (data as { detail: unknown }).detail
    if (typeof d === 'string') return d
    if (d && typeof d === 'object' && 'message' in d) return String((d as { message: unknown }).message)
  }
  return status >= 500 ? 'Сервер временно недоступен, попробуйте ещё раз' : `Ошибка ${status}`
}

export async function raw(path: string, init: RequestInit = {}, retry = true): Promise<Response> {
  const res = await fetch(path, { credentials: 'include', ...init })
  if (res.status === 401 && retry && !path.startsWith('/api/auth/')) {
    if (await refresh()) return raw(path, init, false)
  }
  return res
}

export async function api<T = unknown>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, ...rest } = init
  if (json !== undefined) {
    rest.method = rest.method || 'POST'
    rest.body = JSON.stringify(json)
    rest.headers = { 'Content-Type': 'application/json', ...(rest.headers || {}) }
  }
  const res = await raw(path, rest)
  const data = res.headers.get('content-type')?.includes('json') ? await res.json() : null
  if (!res.ok) throw new ApiError(res.status, messageOf(data, res.status), data)
  return data as T
}

export type StreamEvent =
  | { type: 'start'; generation_id: number; credits: number; balance: number }
  | { type: 'delta'; text: string }
  | { type: 'done'; generation: Generation; balance: number }
  | { type: 'error'; message: string; detail?: string; balance: number }

/** POST с потоковым ответом text/event-stream: события приходят по мере генерации. */
export async function stream(path: string, body: unknown, onEvent: (e: StreamEvent) => void, signal?: AbortSignal) {
  const res = await raw(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  })
  if (!res.ok || !res.body) {
    const data = res.headers.get('content-type')?.includes('json') ? await res.json() : null
    throw new ApiError(res.status, messageOf(data, res.status), data)
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    let i: number
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const chunk = buf.slice(0, i)
      buf = buf.slice(i + 2)
      for (const line of chunk.split('\n')) {
        if (line.startsWith('data: ')) onEvent(JSON.parse(line.slice(6)))
      }
    }
  }
}

export type Seo = {
  length: number
  max_len: number
  rec_min: number
  rec_max: number
  length_status: 'ok' | 'short' | 'long' | 'over'
  keywords: { keyword: string; count: number }[]
  issues: { level: 'ok' | 'info' | 'warn' | 'error'; text: string }[]
  marks: { start: number; end: number; text: string; reason: string; kind: 'keyword' | 'forbidden' | 'style' }[]
  score: number
}

export type Generation = {
  id: number
  kind: 'generate' | 'regenerate' | 'shorten' | 'batch'
  parent_id: number | null
  batch_id: number | null
  marketplace: 'wb' | 'ozon' | 'ym'
  tone: string
  title: string
  features: string
  keywords: string[]
  result: string
  seo: Seo
  status: 'running' | 'ok' | 'error'
  error: string
  credits: number
  latency_ms: number
  created_at: string
}

export type Me = {
  id: number
  email: string | null
  name: string
  tg_username: string | null
  avatar_url: string | null
  role: 'user' | 'admin'
  plan: string
  plan_title: string
  balance: number
  generations: number
  default_marketplace: 'wb' | 'ozon' | 'ym'
  default_tone: string
  has_telegram: boolean
  demo: { llm: boolean; yookassa: boolean; telegram: boolean; mail: boolean }
}
