import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError, stream, type StreamEvent } from './api'

const enc = new TextEncoder()

function sse(chunks: string[]): Response {
  const body = new ReadableStream<Uint8Array>({
    start(c) {
      for (const ch of chunks) c.enqueue(enc.encode(ch))
      c.close()
    },
  })
  return new Response(body, { status: 200, headers: { 'content-type': 'text/event-stream' } })
}

const json = (status: number, data: unknown) =>
  new Response(JSON.stringify(data), { status, headers: { 'content-type': 'application/json' } })

afterEach(() => vi.unstubAllGlobals())

describe('stream (SSE)', () => {
  it('собирает события, разрезанные на произвольные куски', async () => {
    const start = 'data: {"type":"start","generation_id":7,"credits":1,"balance":4}\n\n'
    const d1 = 'data: {"type":"delta","text":"Плед "}\n\n'
    const d2 = 'data: {"type":"delta","text":"вязаный"}\n\n'
    // границы чанков посреди JSON и посреди разделителя \n\n — как бывает в реальной сети
    const all = start + d1 + d2
    const cuts = [10, 70, 71, all.length - 3]
    const parts = cuts.map((c, i) => all.slice(i ? cuts[i - 1] : 0, c)).concat(all.slice(cuts.at(-1)))
    vi.stubGlobal('fetch', vi.fn(async () => sse(parts)))

    const got: StreamEvent[] = []
    await stream('/api/generate', { title: 'x' }, (e) => got.push(e))

    expect(got.map((e) => e.type)).toEqual(['start', 'delta', 'delta'])
    expect(got.filter((e) => e.type === 'delta').map((e) => (e as { text: string }).text).join('')).toBe('Плед вязаный')
    expect(got[0]).toMatchObject({ generation_id: 7, balance: 4 })
  })

  it('ошибка до начала потока превращается в ApiError с текстом сервера', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => json(402, { detail: { message: 'Закончились генерации' } })))
    await expect(stream('/api/generate', {}, () => {})).rejects.toMatchObject({ status: 402, message: 'Закончились генерации' })
  })
})

describe('api', () => {
  it('на 401 один раз обновляет сессию и повторяет запрос', async () => {
    const calls: string[] = []
    let meCalls = 0
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) => {
        calls.push(url)
        if (url === '/api/auth/refresh') return json(200, { ok: true })
        meCalls += 1
        return meCalls === 1 ? json(401, { detail: 'token_expired' }) : json(200, { id: 1 })
      }),
    )
    await expect(api('/api/me')).resolves.toEqual({ id: 1 })
    expect(calls).toEqual(['/api/me', '/api/auth/refresh', '/api/me'])
  })

  it('если refresh не удался — отдаёт 401 без бесконечного цикла', async () => {
    const f = vi.fn(async (url: string) => (url === '/api/auth/refresh' ? json(401, {}) : json(401, { detail: 'Нужно войти' })))
    vi.stubGlobal('fetch', f)
    const err = (await api('/api/me').catch((e: unknown) => e)) as ApiError
    expect(err).toBeInstanceOf(ApiError)
    expect(err.status).toBe(401)
    expect(f).toHaveBeenCalledTimes(2)
  })

  it('json-тело отправляется POST-ом с заголовком', async () => {
    const f = vi.fn(async (_url: string, _init?: RequestInit) => json(200, {}))
    vi.stubGlobal('fetch', f)
    await api('/api/billing/checkout', { json: { plan: 'start' } })
    const init = f.mock.calls[0][1]!
    expect(init.method).toBe('POST')
    expect(init.body).toBe('{"plan":"start"}')
    expect((init.headers as Record<string, string>)['Content-Type']).toBe('application/json')
  })

  it('5xx без тела — понятное сообщение', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('Bad Gateway', { status: 502 })))
    await expect(api('/api/me')).rejects.toMatchObject({ message: 'Сервер временно недоступен, попробуйте ещё раз' })
  })
})
