import Link from 'next/link'

export function Logo({ href = '/', light = false }: { href?: string; light?: boolean }) {
  return (
    <Link href={href} className={`flex items-center gap-2 text-[17px] font-extrabold ${light ? 'text-white' : 'text-ink'}`}>
      <svg width="30" height="30" viewBox="0 0 64 64" aria-hidden>
        <rect width="64" height="64" rx="16" fill="#6d4aff" />
        <rect x="15" y="14" width="26" height="34" rx="5" fill="#fff" />
        <rect x="20" y="21" width="16" height="3" rx="1.5" fill="#6d4aff" />
        <rect x="20" y="28" width="12" height="3" rx="1.5" fill="#c9bcff" />
        <rect x="20" y="35" width="14" height="3" rx="1.5" fill="#c9bcff" />
        <path d="M46 30l2.6 6.4L55 39l-6.4 2.6L46 48l-2.6-6.4L37 39l6.4-2.6z" fill="#d4f55c" />
      </svg>
      <span>
        CardGen <span className="text-brand">AI</span>
      </span>
    </Link>
  )
}

const paths: Record<string, string> = {
  spark: 'M12 3l2.2 5.6L20 11l-5.8 2.4L12 19l-2.2-5.6L4 11l5.8-2.4z',
  check: 'M5 12.5l4.2 4.2L19 7',
  copy: 'M9 9h10v10H9zM5 15V5h10',
  refresh: 'M4 12a8 8 0 0 1 14-5.3M20 12a8 8 0 0 1-14 5.3M18 3v4h-4M6 21v-4h4',
  scissors: 'M6 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zm0 12a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM8.1 8.1L20 20M8.1 15.9L20 4',
  table: 'M4 5h16v14H4zM4 10h16M4 15h16M10 5v14',
  history: 'M12 8v4l3 2M3.5 12a8.5 8.5 0 1 0 2.5-6M3 4v4h4',
  card: 'M3 6h18v12H3zM3 10h18M7 15h4',
  chart: 'M4 20V4M4 20h16M8 16v-5M12 16V8M16 16v-8',
  logout: 'M15 4h4v16h-4M10 8l-4 4 4 4M6 12h10',
  download: 'M12 4v11M7 10l5 5 5-5M5 20h14',
  upload: 'M12 20V9M7 14l5-5 5 5M5 4h14',
  search: 'M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4',
  shield: 'M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6z',
  bolt: 'M13 3L5 14h6l-1 7 8-11h-6z',
  mail: 'M3 6h18v12H3zM3 7l9 6 9-6',
  receipt: 'M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6',
  user: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c1-4 4.5-6 8-6s7 2 8 6',
  x: 'M6 6l12 12M18 6L6 18',
  arrow: 'M5 12h14M13 6l6 6-6 6',
  menu: 'M4 7h16M4 12h16M4 17h16',
  alert: 'M12 4l9 16H3zM12 10v4M12 17v.5',
  tag: 'M3 12V4h8l10 10-8 8zM7.5 7.5h.01',
}

export function Icon({ name, className = 'h-4 w-4' }: { name: keyof typeof paths | string; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d={paths[name] || paths.spark} />
    </svg>
  )
}

export function MpBadge({ mp }: { mp: 'wb' | 'ozon' | 'ym' }) {
  const s = {
    wb: 'bg-[#f6eaff] text-[#8a2be2]',
    ozon: 'bg-[#e8f0ff] text-[#005bff]',
    ym: 'bg-[#fff6d6] text-[#9a6b00]',
  }[mp]
  const t = { wb: 'WB', ozon: 'Ozon', ym: 'ЯМ' }[mp]
  return <span className={`chip ${s}`}>{t}</span>
}

export function ScoreRing({ score, size = 56 }: { score: number; size?: number }) {
  const r = size / 2 - 5
  const c = 2 * Math.PI * r
  const color = score >= 80 ? '#14a06b' : score >= 50 ? '#d98a00' : '#e0393e'
  return (
    <div className="relative grid place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} stroke="#ececf3" strokeWidth="5" fill="none" />
        <circle cx={size / 2} cy={size / 2} r={r} stroke={color} strokeWidth="5" fill="none" strokeLinecap="round" strokeDasharray={`${(c * score) / 100} ${c}`} />
      </svg>
      <span className="absolute text-[15px] font-extrabold" style={{ color }}>
        {score}
      </span>
    </div>
  )
}
