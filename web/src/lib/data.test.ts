import { describe, expect, it } from 'vitest'
import { gens, plural, PLANS, rub } from './data'

describe('склонения', () => {
  it.each([
    [1, 'генерация'],
    [2, 'генерации'],
    [5, 'генераций'],
    [11, 'генераций'],
    [12, 'генераций'],
    [21, 'генерация'],
    [22, 'генерации'],
    [111, 'генераций'],
    [300, 'генераций'],
  ])('%i → %s', (n, word) => {
    expect(plural(n, 'генерация', 'генерации', 'генераций')).toBe(word)
  })

  it('gens форматирует число с пробелом-разделителем', () => {
    expect(gens(1000).replace(/\s/g, ' ')).toBe('1 000 генераций')
  })
})

describe('тарифы', () => {
  it('цены и объёмы совпадают с оффером на лендинге', () => {
    const byCode = Object.fromEntries(PLANS.map((p) => [p.code, p]))
    expect(byCode.free).toMatchObject({ price: 0, credits: 5 })
    expect(byCode.start).toMatchObject({ price: 299, credits: 50 })
    expect(byCode.pro).toMatchObject({ price: 990, credits: 300 })
  })

  it('rub не показывает лишние копейки', () => {
    expect(rub(990).replace(/\s/g, ' ')).toBe('990 ₽')
    expect(rub(3.3).replace(/\s/g, ' ')).toBe('3,3 ₽')
  })
})

describe('проценты и минус', () => {
  it('pct — запятая и неразрывный пробел', async () => {
    const { pct } = await import('./data')
    expect(pct(96.24)).toBe('96,2\u00a0%')
    expect(pct(null)).toBe('—')
  })
  it('rub — типографский минус', () => {
    expect(rub(-5.2).replace(/\s/g, ' ')).toBe('−5,2 ₽')
  })
})
