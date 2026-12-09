'use client'

import { useRouter, useSearchParams } from 'next/navigation'
import { Suspense, useEffect, useRef, useState } from 'react'
import { Icon, Logo } from '@/components/ui'
import { api, ApiError } from '@/lib/api'

type Mail = { id: number; subject: string; html: string; created_at: string }
type TgConfig = { bot_username: string; demo: boolean; auth_url: string; emulator_url: string }

function TelegramButton({ cfg }: { cfg: TgConfig | null }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    // боевой режим: официальный виджет, после подтверждения Telegram сам перенаправит на auth_url
    if (!cfg || cfg.demo || !box.current) return
    const s = document.createElement('script')
    s.src = 'https://telegram.org/js/telegram-widget.js?22'
    s.async = true
    s.setAttribute('data-telegram-login', cfg.bot_username)
    s.setAttribute('data-size', 'large')
    s.setAttribute('data-radius', '12')
    s.setAttribute('data-auth-url', cfg.auth_url)
    s.setAttribute('data-request-access', 'write')
    box.current.appendChild(s)
  }, [cfg])
  if (cfg && !cfg.demo) return <div ref={box} className="flex justify-center" />
  return (
    <a href={cfg?.emulator_url || '/tg-emu/auth'} className="btn w-full bg-[#2aabee] py-3 text-white hover:bg-[#1e96d1]">
      <svg viewBox="0 0 24 24" className="h-5 w-5" fill="currentColor" aria-hidden>
        <path d="M9.8 15.6 9.6 19c.4 0 .6-.2.8-.4l2-1.9 4.1 3c.8.4 1.3.2 1.5-.7l2.7-12.7c.3-1.1-.4-1.6-1.2-1.3L3.6 10.9c-1.1.4-1.1 1-.2 1.3l4.1 1.3 9.6-6c.5-.3.9-.1.5.2" />
      </svg>
      Войти через Telegram
    </a>
  )
}

function LoginForm() {
  const router = useRouter()
  const params = useSearchParams()
  const next = params.get('next') || '/app'
  const [step, setStep] = useState<'email' | 'code'>('email')
  const [email, setEmail] = useState('')
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(params.get('error') || '')
  const [demoInbox, setDemoInbox] = useState(false)
  const [mail, setMail] = useState<Mail | null>(null)
  const [tg, setTg] = useState<TgConfig | null>(null)
  const codeRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    api<TgConfig>('/api/auth/telegram/config').then(setTg).catch(() => {})
    // уже вошли — сразу в кабинет
    api('/api/me').then(() => router.replace(next)).catch(() => {})
  }, [router, next])

  useEffect(() => {
    if (step !== 'code' || !demoInbox) return
    let stop = false
    const tick = async () => {
      try {
        const list = await api<Mail[]>(`/api/demo/inbox?email=${encodeURIComponent(email)}`)
        if (!stop && list[0]) setMail(list[0])
      } catch {}
    }
    tick()
    const t = setInterval(tick, 1500)
    return () => {
      stop = true
      clearInterval(t)
    }
  }, [step, demoInbox, email])

  async function requestCode(e?: React.FormEvent) {
    e?.preventDefault()
    setBusy(true)
    setError('')
    try {
      const r = await api<{ demo_inbox: boolean }>('/api/auth/email/request', { json: { email } })
      setDemoInbox(r.demo_inbox)
      setMail(null)
      setStep('code')
      setTimeout(() => codeRef.current?.focus(), 50)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Не удалось отправить код')
    } finally {
      setBusy(false)
    }
  }

  async function verify(value = code) {
    if (value.length !== 6) return
    setBusy(true)
    setError('')
    try {
      await api('/api/auth/email/verify', { json: { email, code: value } })
      router.replace(next)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Не удалось войти')
      setBusy(false)
    }
  }

  const demoCode = mail?.subject.match(/^(\d{6})/)?.[1]

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="flex flex-col px-6 py-8 sm:px-12">
        <Logo />
        <div className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center py-10">
          <h1 className="text-3xl font-extrabold tracking-tight">{step === 'email' ? 'Вход в CardGen AI' : 'Введите код из письма'}</h1>
          <p className="mt-2 text-ink-2">
            {step === 'email' ? (
              'Новым пользователям — 5 генераций в подарок.'
            ) : (
              <>
                Отправили 6 цифр на <b>{email}</b>.{' '}
                <button className="font-bold text-brand" onClick={() => setStep('email')}>
                  Изменить
                </button>
              </>
            )}
          </p>

          {error && (
            <div className="mt-5 flex gap-2 rounded-xl bg-[#fff0f0] px-4 py-3 text-sm font-bold text-bad">
              <Icon name="alert" className="mt-0.5 h-4 w-4 shrink-0" />
              {error}
            </div>
          )}

          {step === 'email' ? (
            <>
              <form onSubmit={requestCode} className="mt-6 space-y-3">
                <label className="label" htmlFor="email">E-mail</label>
                <input id="email" type="email" required autoComplete="email" className="input py-3" placeholder="you@example.ru" value={email} onChange={(e) => setEmail(e.target.value)} />
                <button className="btn-primary w-full py-3" disabled={busy || !email}>
                  {busy ? 'Отправляем…' : 'Получить код'}
                </button>
              </form>
              <div className="my-6 flex items-center gap-3 text-xs font-bold text-muted">
                <span className="h-px flex-1 bg-line" /> или <span className="h-px flex-1 bg-line" />
              </div>
              <TelegramButton cfg={tg} />
              <div className="mt-8 rounded-xl border border-dashed border-line bg-white p-4 text-[13px] leading-relaxed text-ink-2">
                <b>Демо-доступ.</b> Любой e-mail — код появится прямо на странице. Готовые аккаунты:{' '}
                <button className="font-bold text-brand" onClick={() => setEmail('demo@cardgen.ru')}>demo@cardgen.ru</button> (продавец с историей) и{' '}
                <button className="font-bold text-brand" onClick={() => setEmail('admin@cardgen.ru')}>admin@cardgen.ru</button> (админка).
              </div>
            </>
          ) : (
            <div className="mt-6 space-y-3">
              <input
                ref={codeRef}
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                className="input py-3.5 text-center text-2xl font-extrabold tracking-[.5em]"
                placeholder="••••••"
                value={code}
                onChange={(e) => {
                  const v = e.target.value.replace(/\D/g, '').slice(0, 6)
                  setCode(v)
                  if (v.length === 6) verify(v)
                }}
              />
              <button className="btn-primary w-full py-3" disabled={busy || code.length !== 6} onClick={() => verify()}>
                {busy ? 'Проверяем…' : 'Войти'}
              </button>
              <button className="btn w-full text-muted hover:text-ink" disabled={busy} onClick={() => requestCode()}>
                Отправить код ещё раз
              </button>
              {demoInbox && (
                <div className="rounded-2xl border border-line bg-white p-4">
                  <div className="mb-2 flex items-center gap-2 text-xs font-bold text-muted">
                    <Icon name="mail" className="h-4 w-4" /> Демо-почта · письмо, которое ушло бы через SMTP
                  </div>
                  {mail ? (
                    <>
                      <div className="text-sm font-bold">{mail.subject}</div>
                      <div className="mt-2 flex items-center justify-between rounded-xl bg-brand-soft px-4 py-3">
                        <span className="text-2xl font-extrabold tracking-[.3em] text-brand">{demoCode}</span>
                        <button
                          className="btn-primary px-3 py-1.5 text-xs"
                          onClick={() => {
                            if (!demoCode) return
                            setCode(demoCode)
                            verify(demoCode)
                          }}
                        >
                          Подставить
                        </button>
                      </div>
                    </>
                  ) : (
                    <div className="text-sm text-muted">Ждём письмо…</div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
        <p className="text-xs text-muted">Входя, вы соглашаетесь с условиями сервиса и обработкой персональных данных.</p>
      </div>
      <div className="relative hidden overflow-hidden bg-ink p-12 text-white lg:flex lg:flex-col lg:justify-end">
        <div className="absolute -top-24 -right-24 h-96 w-96 rounded-full bg-brand/60 blur-3xl" />
        <div className="absolute bottom-40 -left-20 h-72 w-72 rounded-full bg-lime/25 blur-3xl" />
        <div className="relative max-w-md">
          <div className="text-sm font-extrabold text-lime">CardGen AI</div>
          <div className="mt-3 text-4xl leading-tight font-extrabold">Описание под правила площадки — пока вы наливаете кофе</div>
          <ul className="mt-8 space-y-3 text-white/80">
            {['Ключевые слова в тексте и SEO-оценка', 'Подсветка стоп-слов и контактов', 'Пакет Excel до 100 товаров'].map((t) => (
              <li key={t} className="flex gap-3">
                <Icon name="check" className="mt-0.5 h-5 w-5 text-lime" />
                {t}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  )
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  )
}
