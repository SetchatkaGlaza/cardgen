// Справочники для интерфейса. Источник правды по ценам — backend/app/plans.py (GET /api/plans);
// здесь копия для лендинга, чтобы он собирался статически и открывался без запроса к API.

export const PLANS = [
  { code: 'free', title: 'Free', price: 0, credits: 5, features: ['5 генераций при регистрации', 'SEO-проверка и стоп-слова', 'Без карты и подписки'] },
  {
    code: 'start',
    title: 'Старт',
    price: 299,
    credits: 50,
    features: ['50 генераций', 'SEO-проверка и стоп-слова', 'История и экспорт в Excel', 'Пакетная обработка до 100 товаров'],
  },
  {
    code: 'pro',
    title: 'Про',
    price: 990,
    credits: 300,
    badge: 'Выгодно',
    features: ['300 генераций', 'Всё из «Старт»', 'Цена генерации 3,30 ₽ вместо 5,98 ₽'],
  },
] as const

export const MARKETPLACES = {
  wb: { title: 'Wildberries', short: 'WB', max: 5000, color: '#a73afd' },
  ozon: { title: 'Ozon', short: 'Ozon', max: 6000, color: '#005bff' },
  ym: { title: 'Яндекс Маркет', short: 'ЯМ', max: 6000, color: '#f5b400' },
} as const

export const TONES = {
  selling: 'Продающий',
  neutral: 'Нейтральный',
  premium: 'Премиальный',
  friendly: 'Дружелюбный',
} as const

export type MP = keyof typeof MARKETPLACES

export const rub = (n: number) => new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 }).format(n).replace('-', '−') + ' ₽'
export const num = (n: number) => new Intl.NumberFormat('ru-RU').format(n)
/** 96.2 → «96,2 %» (неразрывный пробел по правилам русской типографики) */
export const pct = (n: number | null | undefined) => (n == null ? '—' : `${new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 1 }).format(n)}\u00a0%`)

export function dt(iso: string | null | undefined, withTime = true) {
  if (!iso) return '—'
  const d = new Date(iso)
  return d.toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: withTime ? undefined : 'numeric',
    hour: withTime ? '2-digit' : undefined,
    minute: withTime ? '2-digit' : undefined,
    timeZone: 'Europe/Moscow',
  })
}

export function plural(n: number, one: string, few: string, many: string) {
  const m10 = n % 10
  const m100 = n % 100
  if (m10 === 1 && m100 !== 11) return one
  if (m10 >= 2 && m10 <= 4 && (m100 < 10 || m100 >= 20)) return few
  return many
}

export const gens = (n: number) => `${num(n)} ${plural(n, 'генерация', 'генерации', 'генераций')}`
