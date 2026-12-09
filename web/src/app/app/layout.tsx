'use client'

import Link from 'next/link'
import { usePathname, useRouter } from 'next/navigation'
import { useCallback, useEffect, useState } from 'react'
import { SessionContext } from '@/components/session'
import { Icon, Logo } from '@/components/ui'
import { api, type Me } from '@/lib/api'
import { gens } from '@/lib/data'

const NAV = [
  { href: '/app', icon: 'spark', title: 'Генератор' },
  { href: '/app/history', icon: 'history', title: 'История' },
  { href: '/app/batch', icon: 'table', title: 'Пакет Excel' },
  { href: '/app/billing', icon: 'card', title: 'Тарифы и оплата' },
]

export default function CabinetLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter()
  const path = usePathname()
  const [me, setMe] = useState<Me | null>(null)

  const reload = useCallback(async () => {
    try {
      setMe(await api<Me>('/api/me'))
    } catch {
      router.replace(`/login?next=${encodeURIComponent(path)}`)
    }
  }, [router, path])

  useEffect(() => {
    reload()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function logout() {
    await api('/api/auth/logout', { method: 'POST' }).catch(() => {})
    router.replace('/')
  }

  if (!me) {
    return (
      <div className="grid min-h-screen place-items-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-brand/20 border-t-brand" />
      </div>
    )
  }

  const nav = me.role === 'admin' ? [...NAV, { href: '/app/admin', icon: 'chart', title: 'Админка' }] : NAV
  const demo = me.demo.llm || me.demo.yookassa
  const low = me.balance <= 2

  return (
    <SessionContext.Provider value={{ me, reload, setBalance: (n) => setMe((m) => (m ? { ...m, balance: n } : m)) }}>
      <div className="min-h-screen lg:grid lg:grid-cols-[248px_1fr]">
        <aside className="hidden border-r border-line bg-white lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col">
          <div className="px-5 py-5">
            <Logo href="/app" />
          </div>
          <nav className="flex-1 space-y-1 px-3">
            {nav.map((n) => {
              const active = n.href === '/app' ? path === '/app' : path.startsWith(n.href)
              return (
                <Link key={n.href} href={n.href} className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-[15px] font-bold transition ${active ? 'bg-brand-soft text-brand' : 'text-ink-2 hover:bg-paper hover:text-ink'}`}>
                  <Icon name={n.icon} className="h-[18px] w-[18px]" />
                  {n.title}
                </Link>
              )
            })}
          </nav>
          <div className="m-3 rounded-2xl bg-ink p-4 text-white">
            <div className="text-xs font-bold text-white/60">Тариф «{me.plan_title}»</div>
            <div className="mt-1 text-2xl font-extrabold">{me.balance}</div>
            <div className="text-xs text-white/60">осталось генераций</div>
            <Link href="/app/billing" className="btn mt-3 w-full bg-lime py-2 text-ink hover:bg-[#c7ec3d]">Пополнить</Link>
          </div>
          <div className="flex items-center gap-3 border-t border-line px-4 py-3">
            <div className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-brand-soft font-extrabold text-brand">{(me.name || '?')[0].toUpperCase()}</div>
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm font-bold">{me.name}</div>
              <div className="truncate text-xs text-muted">{me.email || (me.tg_username ? `@${me.tg_username}` : '')}</div>
            </div>
            <button onClick={logout} className="rounded-lg p-2 text-muted hover:bg-paper hover:text-ink" title="Выйти">
              <Icon name="logout" />
            </button>
          </div>
        </aside>

        <div className="min-w-0">
          <header className="sticky top-0 z-20 border-b border-line bg-white/90 backdrop-blur lg:hidden">
            <div className="flex h-14 items-center justify-between px-4">
              <Logo href="/app" />
              <Link href="/app/billing" className={`chip ${low ? 'bg-[#fff0f0] text-bad' : 'bg-brand-soft text-brand'}`}>
                {gens(me.balance)}
              </Link>
            </div>
            <nav className="flex gap-1 overflow-x-auto px-3 pb-2">
              {nav.map((n) => {
                const active = n.href === '/app' ? path === '/app' : path.startsWith(n.href)
                return (
                  <Link key={n.href} href={n.href} className={`shrink-0 rounded-lg px-3 py-1.5 text-sm font-bold ${active ? 'bg-brand-soft text-brand' : 'text-ink-2'}`}>
                    {n.title}
                  </Link>
                )
              })}
            </nav>
          </header>
          {demo && (
            <div className="border-b border-[#f3e2a8] bg-[#fff8e1] px-5 py-2 text-[13px] text-[#7a5600] lg:px-8">
              <b>Демо-режим:</b> {me.demo.llm && 'нейросеть-двойник'}
              {me.demo.llm && me.demo.yookassa && ' · '}
              {me.demo.yookassa && 'эмулятор ЮKassa — деньги не списываются'}. Реальные ключи подключаются в .env без изменения кода.
            </div>
          )}
          <main className="mx-auto max-w-[1180px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">{children}</main>
        </div>
      </div>
    </SessionContext.Provider>
  )
}
