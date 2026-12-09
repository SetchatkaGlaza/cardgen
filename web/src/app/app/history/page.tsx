'use client'

import { useEffect, useState } from 'react'
import { Highlighted } from '@/components/Highlighted'
import { Icon, MpBadge, ScoreRing } from '@/components/ui'
import { api, type Generation } from '@/lib/api'
import { dt, num, TONES } from '@/lib/data'

type Page = { items: Generation[]; total: number; page: number; per_page: number }
const KIND = { generate: 'Генерация', regenerate: 'Перегенерация', shorten: 'Сокращение', batch: 'Пакет' }

export default function HistoryPage() {
  const [q, setQ] = useState('')
  const [query, setQuery] = useState('')
  const [mp, setMp] = useState('')
  const [page, setPage] = useState(1)
  const [data, setData] = useState<Page | null>(null)
  const [open, setOpen] = useState<number | null>(null)
  const [copied, setCopied] = useState<number | null>(null)

  useEffect(() => {
    const t = setTimeout(() => {
      setQuery(q)
      setPage(1)
    }, 300)
    return () => clearTimeout(t)
  }, [q])

  useEffect(() => {
    const p = new URLSearchParams({ q: query, marketplace: mp, page: String(page), per_page: '15' })
    api<Page>(`/api/generations?${p}`).then(setData).catch(() => {})
  }, [query, mp, page])

  const exportUrl = `/api/generations/export?${new URLSearchParams({ q: query, marketplace: mp })}`
  const pages = data ? Math.max(1, Math.ceil(data.total / data.per_page)) : 1

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">История</h1>
          <p className="mt-1 text-ink-2">{data ? `${num(data.total)} описаний` : 'Загружаем…'}</p>
        </div>
        <a href={exportUrl} className="btn-dark">
          <Icon name="download" /> Экспорт в Excel
        </a>
      </div>

      <div className="mb-4 flex flex-wrap gap-2">
        <div className="relative min-w-[240px] flex-1">
          <Icon name="search" className="absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-muted" />
          <input className="input pl-10" placeholder="Поиск по названию и тексту" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <div className="flex gap-1 rounded-xl border border-line bg-white p-1">
          {[
            ['', 'Все'],
            ['wb', 'WB'],
            ['ozon', 'Ozon'],
            ['ym', 'ЯМ'],
          ].map(([k, t]) => (
            <button
              key={k}
              onClick={() => {
                setMp(k)
                setPage(1)
              }}
              className={`rounded-lg px-3 py-1.5 text-sm font-bold ${mp === k ? 'bg-ink text-white' : 'text-muted hover:text-ink'}`}
            >
              {t}
            </button>
          ))}
        </div>
      </div>

      <div className="card divide-y divide-line">
        {data?.items.length === 0 && <div className="p-10 text-center text-muted">Ничего не найдено</div>}
        {data?.items.map((g) => (
          <div key={g.id}>
            <button onClick={() => setOpen(open === g.id ? null : g.id)} className="flex w-full items-center gap-4 px-5 py-4 text-left hover:bg-paper/60">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <MpBadge mp={g.marketplace} />
                  <span className="truncate font-bold">{g.title}</span>
                </div>
                <div className="mt-1 truncate text-sm text-muted">
                  {dt(g.created_at)} · {KIND[g.kind]} · {TONES[g.tone as keyof typeof TONES] || g.tone}
                  {g.status === 'ok' ? ` · ${g.seo?.length} знаков` : ''}
                </div>
              </div>
              {g.status === 'ok' ? <ScoreRing score={g.seo?.score ?? 0} size={44} /> : <span className="chip bg-[#fff0f0] text-bad">Ошибка · кредит возвращён</span>}
            </button>
            {open === g.id && g.status === 'ok' && (
              <div className="border-t border-line bg-paper/40 px-5 py-5">
                <Highlighted text={g.result} marks={g.seo?.marks} />
                <div className="mt-4 flex gap-2">
                  <button
                    className="btn-primary"
                    onClick={async () => {
                      await navigator.clipboard.writeText(g.result).catch(() => {})
                      setCopied(g.id)
                      setTimeout(() => setCopied(null), 1500)
                    }}
                  >
                    <Icon name={copied === g.id ? 'check' : 'copy'} /> {copied === g.id ? 'Скопировано' : 'Копировать'}
                  </button>
                </div>
              </div>
            )}
            {open === g.id && g.status !== 'ok' && <div className="border-t border-line px-5 py-4 text-sm text-bad">{g.error}</div>}
          </div>
        ))}
      </div>

      {pages > 1 && (
        <div className="mt-4 flex items-center justify-center gap-2">
          <button className="btn-ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Назад
          </button>
          <span className="px-3 text-sm font-bold text-muted">
            {page} из {pages}
          </span>
          <button className="btn-ghost" disabled={page >= pages} onClick={() => setPage(page + 1)}>
            Дальше
          </button>
        </div>
      )}
    </div>
  )
}
