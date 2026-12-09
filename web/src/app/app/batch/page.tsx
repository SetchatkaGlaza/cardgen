'use client'

import Link from 'next/link'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useSession } from '@/components/session'
import { Icon } from '@/components/ui'
import { api, ApiError, raw } from '@/lib/api'
import { dt, gens, MARKETPLACES, type MP, TONES } from '@/lib/data'

type Batch = {
  id: number
  filename: string
  status: 'queued' | 'running' | 'done' | 'failed'
  total: number
  done: number
  failed: number
  marketplace: MP
  tone: string
  error: string
  has_result: boolean
  created_at: string
  started_at: string | null
  finished_at: string | null
  preview: string[]
}
type Preview = { count: number; rows: { sku: string; title: string; keywords: string[] }[]; balance: number }

const STATUS = { queued: 'В очереди', running: 'Обрабатывается', done: 'Готово', failed: 'Ошибка' }

function secs(b: Batch) {
  if (!b.started_at || !b.finished_at) return ''
  const s = Math.round((new Date(b.finished_at).getTime() - new Date(b.started_at).getTime()) / 1000)
  return s < 60 ? `${s} с` : `${Math.floor(s / 60)} мин ${s % 60} с`
}

export default function BatchPage() {
  const { me, reload } = useSession()
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<Preview | null>(null)
  const [mp, setMp] = useState<MP>(me.default_marketplace)
  const [tone, setTone] = useState('selling')
  const [error, setError] = useState<{ text: string; noCredits?: boolean } | null>(null)
  const [busy, setBusy] = useState(false)
  const [list, setList] = useState<Batch[]>([])
  const [drag, setDrag] = useState(false)
  const input = useRef<HTMLInputElement>(null)

  const load = useCallback(() => api<Batch[]>('/api/batches').then(setList).catch(() => {}), [])
  useEffect(() => {
    load()
  }, [load])

  // пока есть незавершённые пакеты — обновляем прогресс раз в секунду
  const active = list.some((b) => b.status === 'queued' || b.status === 'running')
  useEffect(() => {
    if (!active) return
    const t = setInterval(async () => {
      await load()
    }, 1000)
    return () => clearInterval(t)
  }, [active, load])
  const wasActive = useRef(false)
  useEffect(() => {
    if (wasActive.current && !active) reload()
    wasActive.current = active
  }, [active, reload])

  async function pick(f: File | undefined) {
    if (!f) return
    setFile(f)
    setPreview(null)
    setError(null)
    const fd = new FormData()
    fd.append('file', f)
    const r = await raw('/api/batches/preview', { method: 'POST', body: fd })
    const data = await r.json()
    if (!r.ok) {
      setError({ text: typeof data.detail === 'string' ? data.detail : 'Не удалось прочитать файл' })
      setFile(null)
      return
    }
    setPreview(data)
  }

  async function start() {
    if (!file) return
    setBusy(true)
    setError(null)
    const fd = new FormData()
    fd.append('file', file)
    fd.append('marketplace', mp)
    fd.append('tone', tone)
    try {
      const r = await raw('/api/batches', { method: 'POST', body: fd })
      const data = await r.json()
      if (!r.ok) throw new ApiError(r.status, typeof data.detail === 'string' ? data.detail : data.detail?.message || 'Ошибка', data)
      setFile(null)
      setPreview(null)
      await load()
      reload()
    } catch (e) {
      setError({ text: (e as Error).message, noCredits: e instanceof ApiError && e.status === 402 })
    } finally {
      setBusy(false)
    }
  }

  const enough = preview ? preview.count <= me.balance : true

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Пакет Excel</h1>
          <p className="mt-1 text-ink-2">До 100 товаров за раз. Одна строка — один кредит, ошибочные строки не списываются.</p>
        </div>
        <a href="/api/batches/template" className="btn-ghost">
          <Icon name="download" /> Шаблон Excel
        </a>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDrag(true)
          }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDrag(false)
            pick(e.dataTransfer.files[0])
          }}
          className={`card grid min-h-[260px] place-items-center border-2 border-dashed p-8 text-center transition ${drag ? 'border-brand bg-brand-soft' : 'border-line'}`}
        >
          <input ref={input} type="file" accept=".xlsx" className="sr-only" aria-label="Файл Excel" onChange={(e) => pick(e.target.files?.[0])} />
          {!preview ? (
            <div>
              <div className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-brand-soft text-brand">
                <Icon name="upload" className="h-6 w-6" />
              </div>
              <div className="mt-4 text-lg font-extrabold">Перетащите файл .xlsx</div>
              <p className="mt-1 text-sm text-muted">Колонки: Название, Характеристики, Ключевые слова, Маркетплейс</p>
              <button className="btn-primary mt-5" onClick={() => input.current?.click()}>
                Выбрать файл
              </button>
            </div>
          ) : (
            <div className="w-full text-left">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <div className="font-extrabold">{file?.name}</div>
                  <div className="text-sm text-muted">Найдено товаров: {preview.count}</div>
                </div>
                <button
                  className="btn text-muted hover:text-ink"
                  onClick={() => {
                    setFile(null)
                    setPreview(null)
                  }}
                >
                  <Icon name="x" /> Другой файл
                </button>
              </div>
              <ul className="mt-4 divide-y divide-line rounded-xl border border-line text-sm">
                {preview.rows.map((r, i) => (
                  <li key={i} className="flex gap-3 px-4 py-2.5">
                    <span className="w-16 shrink-0 text-muted">{r.sku || i + 1}</span>
                    <span className="flex-1 truncate font-bold">{r.title}</span>
                    <span className="hidden truncate text-muted sm:block">{r.keywords.slice(0, 2).join(', ')}</span>
                  </li>
                ))}
                {preview.count > preview.rows.length && <li className="px-4 py-2.5 text-muted">и ещё {preview.count - preview.rows.length}…</li>}
              </ul>
            </div>
          )}
        </div>

        <div className="card h-fit space-y-4 p-5">
          <div>
            <div className="label">Маркетплейс по умолчанию</div>
            <select className="input" value={mp} onChange={(e) => setMp(e.target.value as MP)}>
              {Object.entries(MARKETPLACES).map(([k, v]) => (
                <option key={k} value={k}>
                  {v.title}
                </option>
              ))}
            </select>
            <div className="mt-1 text-xs text-muted">Если в строке указан свой маркетплейс — берётся он</div>
          </div>
          <div>
            <div className="label">Тон</div>
            <select className="input" value={tone} onChange={(e) => setTone(e.target.value)}>
              {Object.entries(TONES).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </div>
          <div className="rounded-xl bg-paper p-3 text-sm">
            <div className="flex justify-between">
              <span className="text-muted">Спишется</span>
              <b>{preview ? gens(preview.count) : '—'}</b>
            </div>
            <div className="mt-1 flex justify-between">
              <span className="text-muted">На балансе</span>
              <b className={enough ? '' : 'text-bad'}>{gens(me.balance)}</b>
            </div>
          </div>
          {error && (
            <div className="rounded-xl bg-[#fff0f0] p-3 text-sm font-bold text-bad">
              {error.text}
              {error.noCredits && (
                <Link href="/app/billing" className="mt-1 block text-brand underline">
                  Пополнить баланс
                </Link>
              )}
            </div>
          )}
          {!enough && !error && (
            <Link href="/app/billing" className="btn-dark w-full">
              Не хватает {preview!.count - me.balance} — пополнить
            </Link>
          )}
          <button className="btn-primary w-full py-3" disabled={!preview || busy || !enough} onClick={start}>
            {busy ? 'Ставим в очередь…' : 'Запустить обработку'}
          </button>
        </div>
      </div>

      <h2 className="mt-10 mb-3 text-lg font-extrabold">Мои пакеты</h2>
      <div className="card divide-y divide-line">
        {list.length === 0 && <div className="p-8 text-center text-muted">Пока пусто — загрузите первый файл</div>}
        {list.map((b) => {
          const pct = b.total ? Math.round(((b.done + b.failed) / b.total) * 100) : 0
          return (
            <div key={b.id} className="flex flex-wrap items-center gap-4 px-5 py-4">
              <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-[#e7f7ef] text-ok">
                <Icon name="table" />
              </div>
              <div className="min-w-[200px] flex-1">
                <div className="font-bold">{b.filename}</div>
                <div className="text-sm text-muted">
                  {dt(b.created_at)} · {MARKETPLACES[b.marketplace].title} · {b.total} товаров {secs(b) && `· за ${secs(b)}`}
                </div>
                {(b.status === 'running' || b.status === 'queued') && (
                  <div className="mt-2 h-2 max-w-md overflow-hidden rounded-full bg-paper">
                    <div className="h-full rounded-full bg-brand transition-all duration-500" style={{ width: `${pct}%` }} />
                  </div>
                )}
              </div>
              <div className="text-right text-sm">
                <div className={`font-bold ${b.status === 'done' ? 'text-ok' : b.status === 'failed' ? 'text-bad' : 'text-brand'}`}>
                  {STATUS[b.status]} {b.status === 'running' && `· ${b.done + b.failed}/${b.total}`}
                </div>
                {b.failed > 0 && <div className="text-xs text-muted">ошибок: {b.failed}, кредиты возвращены</div>}
              </div>
              {b.has_result && (
                <a href={`/api/batches/${b.id}/result`} className="btn-dark">
                  <Icon name="download" /> Скачать
                </a>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
