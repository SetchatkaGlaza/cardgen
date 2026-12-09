import type { Seo } from '@/lib/api'
import { Icon, ScoreRing } from './ui'

export function SeoPanel({ seo }: { seo: Seo }) {
  const pct = Math.min(100, (seo.length / seo.max_len) * 100)
  const recFrom = (seo.rec_min / seo.max_len) * 100
  const recTo = (seo.rec_max / seo.max_len) * 100
  const barColor = seo.length_status === 'over' ? 'bg-bad' : seo.length_status === 'ok' ? 'bg-ok' : 'bg-warn'
  return (
    <div className="card p-5">
      <div className="flex items-center gap-4">
        <ScoreRing score={seo.score} size={62} />
        <div>
          <div className="font-extrabold">SEO-проверка</div>
          <div className="text-sm text-muted">{seo.score >= 80 ? 'Можно публиковать' : seo.score >= 50 ? 'Есть что поправить' : 'Карточку могут не пропустить'}</div>
        </div>
      </div>

      <div className="mt-5">
        <div className="mb-1.5 flex justify-between text-xs font-bold text-muted">
          <span>Длина</span>
          <span>
            <span className="text-ink">{seo.length}</span> / {seo.max_len}
          </span>
        </div>
        <div className="relative h-2 rounded-full bg-paper">
          <div className="absolute inset-y-0 rounded-full bg-ok/15" style={{ left: `${recFrom}%`, width: `${recTo - recFrom}%` }} />
          <div className={`absolute inset-y-0 left-0 rounded-full ${barColor}`} style={{ width: `${pct}%` }} />
        </div>
        <div className="mt-1 text-[11px] text-muted">
          Рекомендуется {seo.rec_min}–{seo.rec_max} знаков
        </div>
      </div>

      {seo.keywords.length > 0 && (
        <div className="mt-5">
          <div className="mb-2 text-xs font-bold text-muted">Ключевые слова</div>
          <div className="flex flex-wrap gap-1.5">
            {seo.keywords.map((k) => (
              <span key={k.keyword} className={`chip ${k.count ? 'bg-[#e9f8d8] text-[#3c7a0c]' : 'bg-[#fff0f0] text-bad'}`}>
                {k.keyword} <b className="opacity-70">×{k.count}</b>
              </span>
            ))}
          </div>
        </div>
      )}

      <ul className="mt-5 space-y-2 text-sm">
        {seo.issues.map((i, n) => (
          <li key={n} className="flex gap-2">
            <span
              className={`mt-0.5 grid h-4 w-4 shrink-0 place-items-center rounded-full text-[10px] text-white ${
                { ok: 'bg-ok', info: 'bg-muted/60', warn: 'bg-warn', error: 'bg-bad' }[i.level]
              }`}
            >
              {i.level === 'ok' ? <Icon name="check" className="h-2.5 w-2.5" /> : '!'}
            </span>
            <span className="text-ink-2">{i.text}</span>
          </li>
        ))}
      </ul>
      <div className="mt-5 flex flex-wrap gap-3 border-t border-line pt-3 text-[11px] text-muted">
        <span><mark className="mark-keyword px-1">ключ</mark> вхождение</span>
        <span><mark className="mark-forbidden px-1">слово</mark> запрещено</span>
        <span><mark className="mark-style px-1">СТИЛЬ</mark> замечание</span>
      </div>
    </div>
  )
}
