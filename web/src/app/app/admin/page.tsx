'use client'

import { useRouter } from 'next/navigation'
import { useCallback, useEffect, useState } from 'react'
import { useSession } from '@/components/session'
import { Icon } from '@/components/ui'
import { api } from '@/lib/api'
import { dt, num, pct, rub } from '@/lib/data'

type Stats = {
  days: number
  kpi: Record<string, number | null>
  series: { day: string; revenue: number; generations: number; cost: number; errors: number }[]
  plans: {
    code: string
    title: string
    price: number
    credits: number
    price_per_credit: number
    cost_per_credit: number
    fee_per_credit: number
    margin_per_credit: number
    margin_pct: number | null
    sold: number
    revenue: number
    generations: number
    llm_cost: number
    margin: number
  }[]
  model: { name: string; price_in: number; price_out: number; fee_pct: number }
  mode: Record<string, string>
}
type U = { id: number; email: string | null; name: string; tg_username: string | null; role: string; plan_title: string; is_blocked: boolean; balance: number; generations: number; llm_cost: number; revenue: number; created_at: string; last_login_at: string | null }
type P = { id: number; plan_title: string; credits: number; amount: number; status: string; user_email: string | null; user_tg: string | null; payment_method: string; created_at: string; provider_id: string }
type G = { id: number; user: string; kind: string; title: string; marketplace: string; status: string; error: string; model: string; tokens_in: number; tokens_out: number; cost_rub: number; latency_ms: number; score: number | null; created_at: string }
type M = { id: number; to: string; subject: string; status: string; html: string; created_at: string }
type W = { id: number; event: string; object_id: string; result: string; received_at: string }

const TABS = [
  ['overview', 'Обзор'],
  ['users', 'Пользователи'],
  ['payments', 'Платежи'],
  ['generations', 'Генерации'],
  ['emails', 'Письма'],
  ['webhooks', 'Вебхуки ЮKassa'],
] as const

function Kpi({ label, value, sub, accent }: { label: string; value: string; sub?: string; accent?: boolean }) {
  return (
    <div className={`rounded-2xl border p-4 ${accent ? 'border-ink bg-ink text-white' : 'border-line bg-white'}`}>
      <div className={`text-xs font-bold ${accent ? 'text-white/60' : 'text-muted'}`}>{label}</div>
      <div className="mt-1 text-2xl font-extrabold tracking-tight">{value}</div>
      {sub && <div className={`mt-0.5 text-xs ${accent ? 'text-lime' : 'text-muted'}`}>{sub}</div>}
    </div>
  )
}

function Chart({ series }: { series: Stats['series'] }) {
  const W = 760
  const H = 220
  const pad = 28
  const maxR = Math.max(1, ...series.map((s) => s.revenue))
  const maxG = Math.max(1, ...series.map((s) => s.generations))
  const bw = (W - pad * 2) / series.length
  const line = series.map((s, i) => `${i ? 'L' : 'M'}${pad + bw * i + bw / 2},${H - pad - ((H - pad * 2) * s.generations) / maxG}`).join(' ')
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full">
      {[0.25, 0.5, 0.75, 1].map((f) => (
        <line key={f} x1={pad} x2={W - pad} y1={H - pad - (H - pad * 2) * f} y2={H - pad - (H - pad * 2) * f} stroke="#ececf3" />
      ))}
      {series.map((s, i) => {
        const h = ((H - pad * 2) * s.revenue) / maxR
        return (
          <g key={s.day}>
            <rect x={pad + bw * i + bw * 0.18} y={H - pad - h} width={bw * 0.64} height={h} rx={3} fill="#6d4aff" opacity={0.85}>
              <title>
                {s.day}: {rub(s.revenue)}, {s.generations} генераций
              </title>
            </rect>
            {i % 5 === 0 && (
              <text x={pad + bw * i + bw / 2} y={H - 8} fontSize="10" textAnchor="middle" fill="#6b7080">
                {s.day.slice(8, 10)}.{s.day.slice(5, 7)}
              </text>
            )}
          </g>
        )
      })}
      <path d={line} fill="none" stroke="#9bd400" strokeWidth="2.5" strokeLinejoin="round" />
      <text x={pad} y={14} fontSize="11" fill="#6b7080">
        макс. {rub(maxR)} в день
      </text>
    </svg>
  )
}

const cap = (t: string) => (t ? t[0].toUpperCase() + t.slice(1) : t)

export default function AdminPage() {
  const { me } = useSession()
  const router = useRouter()
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('overview')
  const [days, setDays] = useState(30)
  const [stats, setStats] = useState<Stats | null>(null)
  const [users, setUsers] = useState<U[]>([])
  const [uq, setUq] = useState('')
  const [payments, setPayments] = useState<P[]>([])
  const [generations, setGenerations] = useState<G[]>([])
  const [emails, setEmails] = useState<M[]>([])
  const [mail, setMail] = useState<M | null>(null)
  const [webhooks, setWebhooks] = useState<W[]>([])
  const [toast, setToast] = useState('')

  useEffect(() => {
    if (me.role !== 'admin') router.replace('/app')
  }, [me, router])

  const loadStats = useCallback(() => api<Stats>(`/api/admin/stats?days=${days}`).then(setStats).catch(() => {}), [days])
  useEffect(() => {
    loadStats()
  }, [loadStats])
  useEffect(() => {
    if (tab === 'users') {
      const t = setTimeout(() => api<{ items: U[] }>(`/api/admin/users?q=${encodeURIComponent(uq)}`).then((d) => setUsers(d.items)), 250)
      return () => clearTimeout(t)
    }
    if (tab === 'payments') api<P[]>('/api/admin/payments').then(setPayments)
    if (tab === 'generations') api<G[]>('/api/admin/generations').then(setGenerations)
    if (tab === 'emails') api<M[]>('/api/admin/emails').then(setEmails)
    if (tab === 'webhooks') api<W[]>('/api/admin/webhooks').then(setWebhooks)
  }, [tab, uq])

  function flash(t: string) {
    setToast(t)
    setTimeout(() => setToast(''), 3500)
  }

  async function addCredits(u: U) {
    const v = prompt(`Сколько кредитов начислить ${u.email || u.tg_username}? (минус — списать)`, '10')
    if (!v) return
    try {
      const r = await api<{ balance: number }>(`/api/admin/users/${u.id}/credits`, { json: { amount: Number(v), note: 'Ручная корректировка' } })
      setUsers((list) => list.map((x) => (x.id === u.id ? { ...x, balance: r.balance } : x)))
      flash(`Баланс: ${r.balance}`)
    } catch (e) {
      flash((e as Error).message)
    }
  }

  async function toggleBlock(u: U) {
    await api(`/api/admin/users/${u.id}/block`, { json: { blocked: !u.is_blocked } })
    setUsers((list) => list.map((x) => (x.id === u.id ? { ...x, is_blocked: !u.is_blocked } : x)))
  }

  async function resend(p: P) {
    try {
      const r = await api<{ balance_before: number; balance_after: number; events: number; last_result: string }>(`/api/admin/payments/${p.id}/resend-webhook`, { method: 'POST' })
      flash(`Касса повторила уведомление. Баланс: ${r.balance_before} → ${r.balance_after}. ${cap(r.last_result) || 'Повтор отброшен'}`)
    } catch (e) {
      flash((e as Error).message)
    }
  }

  const k = stats?.kpi

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Админка</h1>
          <p className="mt-1 text-ink-2">
            Выручка, себестоимость нейросети и маржа · {stats && `модель: ${stats.model.name}, касса: ${stats.mode.yookassa === 'live' ? 'боевая' : 'эмулятор'}`}
          </p>
        </div>
        <div className="flex gap-1 rounded-xl border border-line bg-white p-1">
          {[7, 30, 90].map((d) => (
            <button key={d} onClick={() => setDays(d)} className={`rounded-lg px-3 py-1.5 text-sm font-bold ${days === d ? 'bg-ink text-white' : 'text-muted'}`}>
              {d} дней
            </button>
          ))}
        </div>
      </div>

      <div className="mb-5 flex gap-1 overflow-x-auto overflow-y-hidden border-b border-line [scrollbar-width:none]">
        {TABS.map(([key, t]) => (
          <button key={key} onClick={() => setTab(key)} className={`-mb-px shrink-0 border-b-2 px-3 py-2.5 text-sm font-bold ${tab === key ? 'border-brand text-brand' : 'border-transparent text-muted hover:text-ink'}`}>
            {t}
          </button>
        ))}
      </div>

      {tab === 'overview' && stats && k && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Kpi label="Выручка" value={rub(k.revenue ?? 0)} sub={`${k.payments} оплат · ARPPU ${rub(k.arppu ?? 0)}`} accent />
            <Kpi label="Валовая маржа" value={rub(k.margin ?? 0)} sub={k.margin_pct != null ? `${pct(k.margin_pct)} после кассы и нейросети` : ''} />
            <Kpi label="Себестоимость нейросети" value={rub(k.llm_cost ?? 0)} sub={`${(k.avg_cost ?? 0).toFixed(3).replace('.', ',')} ₽ за генерацию`} />
            <Kpi label="Комиссия кассы" value={rub(k.fees ?? 0)} sub={`${pct(stats.model.fee_pct)} от оборота`} />
            <Kpi label="Генерации" value={num(k.generations ?? 0)} sub={`ошибок: ${k.errors} · кредиты возвращены`} />
            <Kpi label="Токены" value={`${num(Math.round(((k.tokens_in ?? 0) + (k.tokens_out ?? 0)) / 1000))} тыс.`} sub={`вход ${num(k.tokens_in ?? 0)} · выход ${num(k.tokens_out ?? 0)}`} />
            <Kpi label="Пользователи" value={num(k.users_total ?? 0)} sub={`+${k.users_new} за период`} />
            <Kpi label="Платящие" value={num(k.paying_users ?? 0)} sub={`конверсия ${pct(k.conversion_pct)}`} />
          </div>

          <div className="card p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="font-extrabold">Выручка и генерации по дням</div>
              <div className="flex gap-4 text-xs font-bold text-muted">
                <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-brand" /> выручка</span>
                <span className="flex items-center gap-1.5"><span className="h-0.5 w-4 bg-[#9bd400]" /> генерации</span>
              </div>
            </div>
            <Chart series={stats.series} />
          </div>

          <div className="card overflow-x-auto">
            <div className="flex flex-wrap items-baseline justify-between gap-2 px-5 pt-5">
              <div className="font-extrabold">Маржа по тарифам</div>
              <div className="text-xs text-muted">
                Цена нейросети: {stats.model.price_in} ₽ / {stats.model.price_out} ₽ за 1 млн токенов (вход / выход)
              </div>
            </div>
            <table className="table mt-3 min-w-[860px]">
              <thead>
                <tr>
                  <th>Тариф</th>
                  <th className="text-right">Цена генерации</th>
                  <th className="text-right">Нейросеть</th>
                  <th className="text-right">Касса</th>
                  <th className="text-right">Маржа с генерации</th>
                  <th className="text-right">Продано</th>
                  <th className="text-right">Выручка</th>
                  <th className="text-right">Затраты на нейросеть</th>
                  <th className="text-right">Маржа за период</th>
                </tr>
              </thead>
              <tbody>
                {stats.plans.map((p) => (
                  <tr key={p.code}>
                    <td className="font-extrabold">
                      {p.title}
                      <div className="text-xs font-normal text-muted">
                        {p.price ? `${p.price} ₽ · ${p.credits} шт.` : `${p.credits} бесплатно`}
                      </div>
                    </td>
                    <td className="text-right">{p.price_per_credit ? rub(p.price_per_credit) : '—'}</td>
                    <td className="text-right text-muted">{p.cost_per_credit.toFixed(3).replace('.', ',')} ₽</td>
                    <td className="text-right text-muted">{p.fee_per_credit ? `${p.fee_per_credit.toFixed(2).replace('.', ',')} ₽` : '—'}</td>
                    <td className="text-right font-bold">
                      {p.margin_pct != null ? (
                        <>
                          {rub(p.margin_per_credit)} <span className="chip ml-1 bg-[#e7f7ef] text-ok">{pct(p.margin_pct)}</span>
                        </>
                      ) : (
                        <span className="text-bad">−{p.cost_per_credit.toFixed(3).replace('.', ',')} ₽</span>
                      )}
                    </td>
                    <td className="text-right">{p.sold || '—'}</td>
                    <td className="text-right">{rub(p.revenue)}</td>
                    <td className="text-right text-muted">{rub(p.llm_cost)}</td>
                    <td className={`text-right font-extrabold ${p.margin < 0 ? 'text-bad' : 'text-ok'}`}>{rub(p.margin)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="px-5 py-3 text-xs text-muted">«Free» — стоимость привлечения: бесплатные генерации оплачиваются из маржи платных тарифов. Затраты считаются по токенам каждой генерации.</p>
          </div>
        </div>
      )}

      {tab === 'users' && (
        <div>
          <input className="input mb-3 max-w-sm" placeholder="Поиск: e-mail, имя, @telegram" value={uq} onChange={(e) => setUq(e.target.value)} />
          <div className="card overflow-x-auto">
            <table className="table min-w-[900px]">
              <thead>
                <tr>
                  <th>Пользователь</th>
                  <th>Тариф</th>
                  <th className="text-right">Баланс</th>
                  <th className="text-right">Генераций</th>
                  <th className="text-right">Оплатил</th>
                  <th className="text-right">Нейросеть</th>
                  <th>Регистрация</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id} className={u.is_blocked ? 'opacity-50' : ''}>
                    <td>
                      <div className="font-bold">
                        {u.email || `@${u.tg_username}`} {u.role === 'admin' && <span className="chip ml-1 bg-ink text-white">админ</span>}
                      </div>
                      <div className="text-xs text-muted">
                        {u.name}
                        {u.email && u.tg_username ? ` · @${u.tg_username}` : ''}
                        {!u.email && ' · Telegram'}
                      </div>
                    </td>
                    <td>{u.plan_title}</td>
                    <td className="text-right font-bold">{u.balance}</td>
                    <td className="text-right">{u.generations}</td>
                    <td className="text-right">{u.revenue ? rub(u.revenue) : '—'}</td>
                    <td className="text-right text-muted">{rub(u.llm_cost)}</td>
                    <td className="text-muted">{dt(u.created_at, false)}</td>
                    <td className="text-right whitespace-nowrap">
                      <button className="btn-ghost px-2.5 py-1.5 text-xs" onClick={() => addCredits(u)}>
                        ± кредиты
                      </button>{' '}
                      {u.role !== 'admin' && (
                        <button className="btn px-2.5 py-1.5 text-xs text-muted hover:text-bad" onClick={() => toggleBlock(u)}>
                          {u.is_blocked ? 'Разблокировать' : 'Блок'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'payments' && (
        <div className="card overflow-x-auto">
          <table className="table min-w-[860px]">
            <thead>
              <tr>
                <th>Дата</th>
                <th>Пользователь</th>
                <th>Тариф</th>
                <th className="text-right">Сумма</th>
                <th>Статус</th>
                <th>ID в ЮKassa</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {payments.map((p) => (
                <tr key={p.id}>
                  <td className="whitespace-nowrap">{dt(p.created_at)}</td>
                  <td>{p.user_email || `@${p.user_tg}`}</td>
                  <td className="font-bold">{p.plan_title}</td>
                  <td className="text-right">{rub(p.amount)}</td>
                  <td>
                    <span className={`chip ${p.status === 'succeeded' ? 'bg-[#e7f7ef] text-ok' : p.status === 'canceled' ? 'bg-[#fff0f0] text-bad' : 'bg-paper text-muted'}`}>
                      {{ succeeded: 'оплачен', canceled: 'отменён', pending: 'ожидает' }[p.status]}
                    </span>
                  </td>
                  <td className="font-mono text-xs text-muted">{p.provider_id?.slice(0, 18)}…</td>
                  <td className="text-right">
                    {p.status !== 'pending' && stats?.mode.yookassa !== 'live' && (
                      <button className="btn-ghost px-2.5 py-1.5 text-xs whitespace-nowrap" onClick={() => resend(p)} title="Проверка идемпотентности: касса шлёт уведомление повторно">
                        Повторить вебхук
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'generations' && (
        <div className="card overflow-x-auto">
          <table className="table min-w-[960px]">
            <thead>
              <tr>
                <th>Дата</th>
                <th>Пользователь</th>
                <th>Товар</th>
                <th>Модель</th>
                <th className="text-right">Токены</th>
                <th className="text-right">Себестоимость</th>
                <th className="text-right">Время</th>
                <th className="text-right">SEO</th>
              </tr>
            </thead>
            <tbody>
              {generations.map((g) => (
                <tr key={g.id}>
                  <td className="whitespace-nowrap">{dt(g.created_at)}</td>
                  <td className="max-w-[180px] truncate">{g.user}</td>
                  <td className="max-w-[260px]">
                    <div className="truncate font-bold">{g.title}</div>
                    {g.status === 'error' && <div className="truncate text-xs text-bad">{g.error}</div>}
                  </td>
                  <td className="text-muted">{g.model}</td>
                  <td className="text-right text-muted">
                    {g.tokens_in} / {g.tokens_out}
                  </td>
                  <td className="text-right">{g.cost_rub.toFixed(4).replace('.', ',')} ₽</td>
                  <td className="text-right text-muted">{(g.latency_ms / 1000).toFixed(1).replace('.', ',')} с</td>
                  <td className="text-right font-bold">{g.score ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'emails' && (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <div className="card divide-y divide-line">
            {emails.map((m) => (
              <button key={m.id} onClick={() => setMail(m)} className={`block w-full px-4 py-3 text-left hover:bg-paper ${mail?.id === m.id ? 'bg-brand-soft' : ''}`}>
                <div className="flex justify-between gap-2 text-xs text-muted">
                  <span className="truncate">{m.to}</span>
                  <span className="shrink-0">{dt(m.created_at)}</span>
                </div>
                <div className="truncate text-sm font-bold">{m.subject}</div>
              </button>
            ))}
          </div>
          <div className="card min-h-[300px] p-2">
            {mail ? (
              <iframe title="Письмо" sandbox="" srcDoc={mail.html} className="h-[480px] w-full rounded-xl" />
            ) : (
              <div className="grid h-full place-items-center p-8 text-center text-sm text-muted">
                <div>
                  <Icon name="mail" className="mx-auto mb-2 h-6 w-6" />
                  Без SMTP письма складываются сюда: коды входа и чеки эмулятора кассы.
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'webhooks' && (
        <div className="card overflow-x-auto">
          <table className="table min-w-[760px]">
            <thead>
              <tr>
                <th>Получено</th>
                <th>Событие</th>
                <th>Платёж</th>
                <th>Результат</th>
              </tr>
            </thead>
            <tbody>
              {webhooks.map((w) => (
                <tr key={w.id}>
                  <td className="whitespace-nowrap">{dt(w.received_at)}</td>
                  <td className="font-mono text-xs">{w.event}</td>
                  <td className="font-mono text-xs text-muted">{w.object_id.slice(0, 18)}…</td>
                  <td>{w.result}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {toast && <div className="fixed right-5 bottom-5 z-50 max-w-sm rounded-xl bg-ink px-4 py-3 text-sm font-bold text-white shadow-xl">{toast}</div>}
    </div>
  )
}
