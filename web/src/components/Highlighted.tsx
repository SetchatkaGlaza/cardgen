import type { Seo } from '@/lib/api'

/** Текст описания с подсветкой: ключевые слова — зелёным, запрещённое — красным, стиль — жёлтым. */
export function Highlighted({ text, marks, caret = false }: { text: string; marks?: Seo['marks']; caret?: boolean }) {
  const parts: React.ReactNode[] = []
  let pos = 0
  const sorted = [...(marks || [])].sort((a, b) => a.start - b.start || b.end - a.end)
  sorted.forEach((m, i) => {
    if (m.start < pos || m.end > text.length) return
    if (m.start > pos) parts.push(text.slice(pos, m.start))
    parts.push(
      <mark key={i} className={`mark-${m.kind} text-inherit`} title={m.reason}>
        {text.slice(m.start, m.end)}
      </mark>,
    )
    pos = m.end
  })
  if (pos < text.length) parts.push(text.slice(pos))
  return <div className={`whitespace-pre-wrap break-words text-[15px] leading-[1.7] ${caret ? 'caret' : ''}`}>{parts}</div>
}
