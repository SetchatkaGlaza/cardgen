'use client'

import { useSearchParams } from 'next/navigation'
import { Suspense, useCallback, useEffect, useState } from 'react'
import { useSession } from '@/components/session'
import { Icon } from '@/components/ui'
import { api, ApiError } from '@/lib/api'
import { dt, gens, PLANS, rub } from '@/lib/data'

type Payment = {
  id: number
  plan: string
  plan_title: string
  credits: number
  amount: number
  status: 'pending' | 'succeeded' | 'canceled'
  payment_method: string
  cancel_reason: string
  receipt_email: string | null
  created_at: string
  paid_at: string | null
  balance?: number
}
type Entry = { id: number; amount: number; kind: string; kind_title: string; ref: string; note: string; created_at: string }

const PAY_STATUS = { pending: 'Ожидает оплаты', succeeded: 'Оплачен', canceled: 'Отменён' }
// причины отказа ЮKassa: cancellation_details.reason
const CANCEL = {
  insufficient_funds: 'недостаточно средств',
  expired_on_confirmation: 'оплата не завершена',
  card_expired: 'истёк срок действия карты',
  '3d_secure_failed': 'не пройдено подтверждение 3-D Secure',
  call_issuer: 'банк отклонил платёж, обратитесь в банк',
  canceled_by_merchant: 'платёж отменён магазином',
  country_forbidden: 'оплата картой этой страны недоступна',
  fraud_suspected: 'платёж заблокирован из-за подозрения в мошенничестве',
  general_decline: 'банк отклонил платёж',
  identification_required: 'превышен лимит для неидентифицированного кошелька',
  invalid_card_number: 'неверный номер карты',
  invalid_csc: 'неверный код CVV2/CVC2',
  issuer_unavailable: 'банк недоступен, попробуйте позже',
  payment_method_limit_exceeded: 'превышен лимит платежей по карте',
  payment_method_restricted: 'операции по карте запрещены',
  permission_revoked: 'разрешение на автоплатежи отозвано',
  internal_timeout: 'технический сбой, попробуйте ещё раз',
} as Record<string, string>

function Billing() {
  const { me, reload } = useSession()
  const params = useSearchParams()
  const returned = params.get('payment')
  const [payments, setPayments] = useState<Payment[]>([])
  const [ledger, setLedger] = useState<Entry[]>([])
  const [result, setResult] = useState<Payment | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [needEmail, setNeedEmail] = useState<string | null>(null)
  const [email, setEmail] = useState('')
  const [error, setError] = useState('')
  const [tab, setTab] = useState<'payments' | 'ledger'>('payments')

  const load = useCallback(() => {
    api<Payment[]>('/api/billing/payments').then(setPayments).catch(() => {})
    api<{ items: Entry[] }>('/api/billing/ledger').then((d) => setLedger(d.items)).catch(() => {})
  }, [])
  useEffect(() => {
    load()
  }, [load])

  // вернулись со страницы оплаты: ждём уведомление кассы (или сами уточняем статус)
  useEffect(() => {
    if (!returned) return
    let n = 0
    let stop = false
    const tick = async () => {
      try {
        const p = await api<Payment>(`/api/billing/payments/${returned}`)
        if (stop) return
        setResult(p)
        if (p.status !== 'pending' || ++n > 20) {
          load()
          reload()
          return
        }
      } catch {
        return
      }
      setTimeout(tick, 1000)
    }
    tick()
    return () => {
      stop = true
    }
  }, [returned, load, reload])

  async function buy(plan: string, withEmail?: string) {
    setBusy(plan)
    setError('')
    try {
      const r = await api<{ confirmation_url: string }>('/api/billing/checkout', { json: { plan, email: withEmail || undefined } })
      window.location.href = r.confirmation_url
    } catch (e) {
      const d = e instanceof ApiError ? (e.data as { detail?: { need_email?: boolean } }) : null
      if (d?.detail?.need_email) setNeedEmail(plan)
      else setError((e as Error).message)
      setBusy(null)
    }
  }

  const preselect = params.get('plan')

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Тарифы и оплата</h1>
        <p className="mt-1 text-ink-2">
          На балансе <b>{gens(me.balance)}</b>. Генерации не сгорают.
        </p>
      </div>

      {result && (
        <div
          className={`card mb-6 flex items-center gap-4 p-5 ${
            result.status === 'succeeded' ? 'border-ok/40 bg-[#f0fbf5]' : result.status === 'canceled' ? 'border-bad/30 bg-[#fff6f6]' : 'bg-white'
          }`}
        >
          <div
            className={`grid h-11 w-11 shrink-0 place-items-center rounded-full text-white ${
              result.status === 'succeeded' ? 'bg-ok' : result.status === 'canceled' ? 'bg-bad' : 'bg-brand'
            }`}
          >
            {result.status === 'pending' ? <span className="h-5 w-5 animate-spin rounded-full border-2 border-white/30 border-t-white" /> : <Icon name={result.status === 'succeeded' ? 'check' : 'x'} className="h-5 w-5" />}
          </div>
          <div>
            <div className="font-extrabold">
              {result.status === 'succeeded'
                ? `Оплачено: +${gens(result.credits)}`
                : result.status === 'canceled'
                  ? 'Оплата не прошла'
                  : 'Ждём подтверждение от банка…'}
            </div>
            <div className="text-sm text-ink-2">
              {result.status === 'succeeded'
                ? `Тариф «${result.plan_title}», ${rub(result.amount)}. Чек отправлен на ${result.receipt_email}.`
                : result.status === 'canceled'
                  ? `Причина: ${CANCEL[result.cancel_reason] || result.cancel_reason || 'отменено'}. Деньги не списаны.`
                  : 'Обычно это занимает несколько секунд.'}
            </div>
          </div>
        </div>
      )}

      {error && <div className="mb-4 rounded-xl bg-[#fff0f0] p-3 text-sm font-bold text-bad">{error}</div>}

      <div className="grid gap-5 md:grid-cols-3">
        {PLANS.map((p) => {
          const current = me.plan === p.code
          const hot = p.code === 'pro'
          const pre = preselect === p.code
          return (
            <div key={p.code} className={`card relative flex flex-col p-6 ${hot ? 'border-ink ring-1 ring-ink' : ''} ${pre ? 'ring-4 ring-brand/30' : ''}`}>
              <div className="flex items-center justify-between">
                <div className="text-lg font-extrabold">{p.title}</div>
                {current ? <span className="chip bg-brand-soft text-brand">Текущий</span> : 'badge' in p ? <span className="chip bg-lime text-ink">{p.badge}</span> : null}
              </div>
              <div className="mt-3 flex items-end gap-1">
                <span className="text-4xl font-extrabold tracking-tight">{p.price}</span>
                <span className="mb-1 font-bold text-muted">₽</span>
              </div>
              <div className="text-sm text-muted">
                {p.credits} генераций{p.price ? ` · ${(p.price / p.credits).toFixed(2).replace('.', ',')} ₽ за шт.` : ''}
              </div>
              <ul className="mt-5 flex-1 space-y-2 text-sm">
                {p.features.map((f) => (
                  <li key={f} className="flex gap-2">
                    <Icon name="check" className="mt-0.5 h-4 w-4 shrink-0 text-ok" />
                    {f}
                  </li>
                ))}
              </ul>
              {p.price > 0 &&
                (needEmail === p.code ? (
                  <form
                    className="mt-5 space-y-2"
                    onSubmit={(e) => {
                      e.preventDefault()
                      buy(p.code, email)
                    }}
                  >
                    <label className="label">E-mail для чека по 54-ФЗ</label>
                    <input className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.ru" />
                    <button className="btn-primary w-full">Перейти к оплате</button>
                  </form>
                ) : (
                  <button className={`mt-5 w-full py-3 ${hot ? 'btn-primary' : 'btn-dark'}`} disabled={!!busy} onClick={() => buy(p.code)}>
                    {busy === p.code ? 'Создаём платёж…' : `Купить за ${p.price} ₽`}
                  </button>
                ))}
            </div>
          )
        })}
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-1 text-sm text-muted">
        <span className="flex items-center gap-1.5"><Icon name="shield" /> Оплата через ЮKassa</span>
        <span className="flex items-center gap-1.5"><Icon name="receipt" /> Чек по 54-ФЗ на e-mail</span>
        <span className="flex items-center gap-1.5"><Icon name="refresh" /> Сбой нейросети — кредит возвращается</span>
      </div>

      <div className="mt-10 mb-3 flex gap-1">
        {(
          [
            ['payments', 'Платежи'],
            ['ledger', 'Журнал операций'],
          ] as const
        ).map(([k, t]) => (
          <button key={k} onClick={() => setTab(k)} className={`rounded-lg px-3 py-1.5 text-sm font-bold ${tab === k ? 'bg-ink text-white' : 'text-muted hover:text-ink'}`}>
            {t}
          </button>
        ))}
      </div>
      <div className="card overflow-x-auto">
        {tab === 'payments' ? (
          <table className="table min-w-[640px]">
            <thead>
              <tr>
                <th>Дата</th>
                <th>Тариф</th>
                <th>Сумма</th>
                <th>Статус</th>
                <th>Способ</th>
              </tr>
            </thead>
            <tbody>
              {payments.length === 0 && (
                <tr>
                  <td colSpan={5} className="py-8 text-center text-muted">Платежей пока нет</td>
                </tr>
              )}
              {payments.map((p) => (
                <tr key={p.id}>
                  <td>{dt(p.created_at)}</td>
                  <td className="font-bold">
                    {p.plan_title} · {p.credits}
                  </td>
                  <td>{rub(p.amount)}</td>
                  <td>
                    <span className={`chip ${p.status === 'succeeded' ? 'bg-[#e7f7ef] text-ok' : p.status === 'canceled' ? 'bg-[#fff0f0] text-bad' : 'bg-paper text-muted'}`}>{PAY_STATUS[p.status]}</span>
                  </td>
                  <td className="text-muted">{p.payment_method || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <table className="table min-w-[640px]">
            <thead>
              <tr>
                <th>Дата</th>
                <th>Операция</th>
                <th>Комментарий</th>
                <th className="text-right">Кредиты</th>
              </tr>
            </thead>
            <tbody>
              {ledger.map((e) => (
                <tr key={e.id}>
                  <td className="whitespace-nowrap">{dt(e.created_at)}</td>
                  <td className="font-bold">{e.kind_title}</td>
                  <td className="max-w-[340px] truncate text-muted">{e.note}</td>
                  <td className={`text-right font-extrabold ${e.amount > 0 ? 'text-ok' : 'text-ink'}`}>{e.amount > 0 ? `+${e.amount}` : e.amount}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      {tab === 'ledger' && <p className="mt-2 text-xs text-muted">Перед генерацией кредит блокируется, после ответа нейросети блокировка снимается и кредит списывается — или возвращается при ошибке. Баланс — сумма всех строк.</p>}
    </div>
  )
}

export default function BillingPage() {
  return (
    <Suspense>
      <Billing />
    </Suspense>
  )
}
