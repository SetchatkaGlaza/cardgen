'use client'

import Link from 'next/link'
import { useEffect, useRef, useState } from 'react'
import { Highlighted } from '@/components/Highlighted'
import { SeoPanel } from '@/components/SeoPanel'
import { useSession } from '@/components/session'
import { Icon } from '@/components/ui'
import { api, ApiError, stream, type Generation, type Seo } from '@/lib/api'
import { MARKETPLACES, type MP, TONES } from '@/lib/data'

const EXAMPLE = {
  title: 'Плед вязаный крупной вязки 150x200',
  features: 'Материал: акрил 70%, шерсть 30%\nРазмер: 150x200 см\nЦвет: графит\nВес: 1,4 кг',
  keywords: ['плед вязаный', 'плед на диван', 'теплый плед'],
}

function KeywordInput({ value, onChange }: { value: string[]; onChange: (v: string[]) => void }) {
  const [draft, setDraft] = useState('')
  const add = (raw: string) => {
    const parts = raw.split(/[,;\n]/).map((s) => s.trim()).filter(Boolean)
    if (parts.length) onChange([...value, ...parts.filter((p) => !value.includes(p))].slice(0, 10))
    setDraft('')
  }
  return (
    <div className="input flex min-h-[46px] flex-wrap items-center gap-1.5 py-2">
      {value.map((k) => (
        <span key={k} className="chip bg-brand-soft text-brand">
          {k}
          <button type="button" onClick={() => onChange(value.filter((x) => x !== k))} className="opacity-60 hover:opacity-100" aria-label={`Убрать ${k}`}>
            <Icon name="x" className="h-3 w-3" />
          </button>
        </span>
      ))}
      <input
        className="min-w-[140px] flex-1 bg-transparent outline-none placeholder:text-muted/70"
        placeholder={value.length ? 'ещё запрос…' : 'запрос и Enter, через запятую'}
        value={draft}
        onChange={(e) => (e.target.value.includes(',') ? add(e.target.value) : setDraft(e.target.value))}
        onKeyDown={(e) => {
          if (e.key === 'Enter') {
            e.preventDefault()
            add(draft)
          } else if (e.key === 'Backspace' && !draft && value.length) onChange(value.slice(0, -1))
        }}
        onBlur={() => draft && add(draft)}
      />
    </div>
  )
}

function Segmented<T extends string>({ value, options, onChange, cols }: { value: T; options: Record<T, string>; onChange: (v: T) => void; cols?: number }) {
  return (
    <div className="grid gap-1 rounded-xl bg-paper p-1" style={{ gridTemplateColumns: `repeat(${cols ?? Object.keys(options).length}, minmax(0, 1fr))` }}>
      {(Object.keys(options) as T[]).map((k) => (
        <button type="button" key={k} onClick={() => onChange(k)} className={`truncate rounded-lg px-1 py-2 text-[13px] font-bold whitespace-nowrap transition ${value === k ? 'bg-white text-ink shadow-sm' : 'text-muted hover:text-ink'}`}>
          {options[k]}
        </button>
      ))}
    </div>
  )
}

const KIND_LABEL: Record<string, string> = { generate: 'Вариант', regenerate: 'Вариант', shorten: 'Короткий', batch: 'Пакет' }

export default function GeneratorPage() {
  const { me, setBalance } = useSession()
  const [title, setTitle] = useState('')
  const [features, setFeatures] = useState('')
  const [keywords, setKeywords] = useState<string[]>([])
  const [mp, setMp] = useState<MP>(me.default_marketplace)
  const [tone, setTone] = useState<keyof typeof TONES>((me.default_tone as keyof typeof TONES) || 'selling')

  const [live, setLive] = useState('')
  const [busy, setBusy] = useState<false | 'generate' | 'regenerate' | 'shorten'>(false)
  const [versions, setVersions] = useState<Generation[]>([])
  const [active, setActive] = useState(0)
  const [error, setError] = useState<{ text: string; noCredits?: boolean } | null>(null)
  const [copied, setCopied] = useState(false)
  const [editing, setEditing] = useState(false)
  const [edited, setEdited] = useState('')
  const [editedSeo, setEditedSeo] = useState<Seo | null>(null)
  const abort = useRef<AbortController | null>(null)
  const outRef = useRef<HTMLDivElement>(null)

  const cur = versions[active]
  const mpInfo = MARKETPLACES[cur?.marketplace || mp]

  useEffect(() => () => abort.current?.abort(), [])

  // ручная правка текста — SEO пересчитывается через полсекунды после остановки ввода
  useEffect(() => {
    if (!editing || !cur) return
    const t = setTimeout(() => {
      api<Seo>('/api/seo/check', { json: { text: edited, keywords: cur.keywords, marketplace: cur.marketplace } }).then(setEditedSeo).catch(() => {})
    }, 450)
    return () => clearTimeout(t)
  }, [edited, editing, cur])

  async function run(kind: 'generate' | 'regenerate' | 'shorten') {
    setError(null)
    setEditing(false)
    setLive('')
    setBusy(kind)
    abort.current = new AbortController()
    if (window.innerWidth < 1024) setTimeout(() => outRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50)
    const path = kind === 'generate' ? '/api/generate' : `/api/generations/${cur!.id}/${kind}`
    const body = kind === 'generate' ? { title, features, keywords, marketplace: mp, tone } : undefined
    try {
      await stream(
        path,
        body,
        (e) => {
          if (e.type === 'start') setBalance(e.balance) // уже с учётом блокировки
          else if (e.type === 'delta') setLive((t) => t + e.text)
          else if (e.type === 'done') {
            setBalance(e.balance)
            setVersions((v) => {
              const next = kind === 'generate' ? [e.generation] : [...v, e.generation]
              setActive(next.length - 1)
              return next
            })
            setLive('')
          } else if (e.type === 'error') {
            setBalance(e.balance)
            setError({ text: e.message })
            setLive('')
          }
        },
        abort.current.signal,
      )
    } catch (err) {
      if (err instanceof ApiError) setError({ text: err.message, noCredits: err.status === 402 })
      else if ((err as Error).name !== 'AbortError') setError({ text: 'Связь прервалась. Если генерация не завершилась, кредит вернётся автоматически.' })
      setLive('')
    } finally {
      setBusy(false)
    }
  }

  async function copy() {
    const text = editing ? edited : cur?.result || ''
    try {
      await navigator.clipboard.writeText(text)
    } catch {
      const ta = document.createElement('textarea')
      ta.value = text
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      ta.remove()
    }
    setCopied(true)
    setTimeout(() => setCopied(false), 1600)
  }

  const shownSeo = editing && editedSeo ? editedSeo : cur?.seo
  const canSubmit = title.trim().length >= 3 && !busy
  const shortenUsed = versions.filter((v) => v.kind === 'shorten').length

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Новое описание</h1>
          <p className="mt-1 text-ink-2">Заполните карточку — текст появится справа через пару секунд.</p>
        </div>
        <button
          className="btn-ghost"
          onClick={() => {
            setTitle(EXAMPLE.title)
            setFeatures(EXAMPLE.features)
            setKeywords(EXAMPLE.keywords)
          }}
        >
          Заполнить примером
        </button>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,420px)_minmax(0,1fr)]">
        <form
          className="card h-fit space-y-5 p-5 sm:p-6 lg:sticky lg:top-6"
          onSubmit={(e) => {
            e.preventDefault()
            if (canSubmit) run('generate')
          }}
        >
          <div>
            <label className="label" htmlFor="title">Название товара</label>
            <input id="title" className="input" maxLength={300} placeholder="Например: Плед вязаный 150x200" value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <div>
            <label className="label" htmlFor="features">Характеристики</label>
            <textarea id="features" rows={6} maxLength={3000} className="input resize-y leading-relaxed" placeholder={'Материал: хлопок 100%\nРазмер: 150x200 см\nЦвет: графит'} value={features} onChange={(e) => setFeatures(e.target.value)} />
            <div className="mt-1 text-xs text-muted">По одной на строку. Нейросеть не выдумывает — пишет только по этим фактам.</div>
          </div>
          <div>
            <div className="label">Ключевые слова</div>
            <KeywordInput value={keywords} onChange={setKeywords} />
          </div>
          <div>
            <div className="label">Маркетплейс</div>
            <Segmented value={mp} onChange={setMp} options={{ wb: 'Wildberries', ozon: 'Ozon', ym: 'Яндекс Маркет' }} />
          </div>
          <div>
            <div className="label">Тон</div>
            <Segmented value={tone} onChange={setTone} options={TONES} cols={2} />
          </div>
          <button className="btn-primary w-full py-3.5 text-base" disabled={!canSubmit}>
            {busy === 'generate' ? (
              <>
                <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" /> Пишем описание…
              </>
            ) : (
              <>
                <Icon name="spark" /> Сгенерировать · 1 кредит
              </>
            )}
          </button>
          <div className="text-center text-xs text-muted">Осталось: {me.balance} · при сбое нейросети кредит возвращается</div>
        </form>

        <div ref={outRef} className="min-w-0 scroll-mt-28 space-y-5">
          {error && (
            <div className={`card flex flex-wrap items-center justify-between gap-3 p-4 ${error.noCredits ? 'border-brand/40 bg-brand-soft' : 'border-bad/30 bg-[#fff6f6]'}`}>
              <div className="flex gap-2 text-sm font-bold">
                <Icon name="alert" className={`mt-0.5 h-4 w-4 shrink-0 ${error.noCredits ? 'text-brand' : 'text-bad'}`} />
                {error.text}
              </div>
              {error.noCredits && (
                <Link href="/app/billing" className="btn-primary">
                  Выбрать тариф
                </Link>
              )}
            </div>
          )}

          {!cur && !busy && (
            <div className="card grid min-h-[420px] place-items-center p-10 text-center">
              <div>
                <div className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-brand-soft text-brand">
                  <Icon name="spark" className="h-6 w-6" />
                </div>
                <div className="mt-4 text-lg font-extrabold">Здесь появится описание</div>
                <p className="mx-auto mt-1 max-w-sm text-sm text-muted">Текст печатается в реальном времени. После — SEO-проверка, подсветка ключей и стоп-слов.</p>
              </div>
            </div>
          )}

          {(cur || busy) && (
            <div className="card overflow-hidden">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-5 py-3">
                <div className="flex flex-wrap items-center gap-1">
                  {versions.map((v, i) => (
                    <button
                      key={v.id}
                      onClick={() => {
                        setActive(i)
                        setEditing(false)
                      }}
                      className={`rounded-lg px-2.5 py-1 text-xs font-bold ${i === active && !busy ? 'bg-ink text-white' : 'text-muted hover:bg-paper'}`}
                    >
                      {KIND_LABEL[v.kind]} {v.kind === 'shorten' ? '' : versions.slice(0, i + 1).filter((x) => x.kind !== 'shorten').length}
                    </button>
                  ))}
                  {busy && <span className="rounded-lg bg-brand-soft px-2.5 py-1 text-xs font-bold text-brand">{busy === 'shorten' ? 'Сокращаем…' : 'Пишем…'}</span>}
                </div>
                <div className="text-xs font-bold text-muted">
                  {mpInfo.title} · {busy ? live.length : (editing ? edited : cur?.result || '').length} / {mpInfo.max} знаков
                </div>
              </div>
              <div className="min-h-[300px] p-5 sm:p-6">
                {busy ? (
                  live ? (
                    <Highlighted text={live} caret />
                  ) : (
                    <div className="space-y-2.5">
                      {[92, 100, 78, 96, 60].map((w, i) => (
                        <div key={i} className="h-3.5 animate-pulse rounded bg-paper" style={{ width: `${w}%` }} />
                      ))}
                    </div>
                  )
                ) : editing ? (
                  <textarea className="input min-h-[360px] resize-y text-[15px] leading-[1.7]" value={edited} onChange={(e) => setEdited(e.target.value)} />
                ) : (
                  cur && <Highlighted text={cur.result} marks={cur.seo?.marks} />
                )}
              </div>
              {cur && !busy && (
                <div className="flex flex-wrap gap-2 border-t border-line bg-paper/50 px-5 py-3">
                  <button className="btn-primary" onClick={copy}>
                    <Icon name={copied ? 'check' : 'copy'} /> {copied ? 'Скопировано' : 'Копировать'}
                  </button>
                  <button className="btn-ghost" onClick={() => run('regenerate')} title="Новый вариант того же товара">
                    <Icon name="refresh" /> Перегенерировать · 1
                  </button>
                  <button className="btn-ghost" onClick={() => run('shorten')} disabled={cur.result.length <= 1000} title={cur.result.length <= 1000 ? 'Текст уже короче 1000 знаков' : ''}>
                    <Icon name="scissors" /> Сократить до 1000 {shortenUsed < 2 ? '· бесплатно' : '· 1'}
                  </button>
                  <button
                    className="btn ml-auto text-ink-2 hover:text-ink"
                    onClick={() => {
                      if (!editing) {
                        setEdited(cur.result)
                        setEditedSeo(cur.seo)
                      }
                      setEditing(!editing)
                    }}
                  >
                    {editing ? 'Готово' : 'Править вручную'}
                  </button>
                </div>
              )}
            </div>
          )}

          {shownSeo && !busy && <SeoPanel seo={shownSeo} />}
        </div>
      </div>
    </div>
  )
}
