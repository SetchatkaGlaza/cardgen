import Link from 'next/link'
import { Highlighted } from '@/components/Highlighted'
import { Icon, Logo, ScoreRing } from '@/components/ui'
import type { Seo } from '@/lib/api'
import { PLANS } from '@/lib/data'
import sample from '@/lib/sample.json'

const before = sample.before as { text: string; seo: Seo }
const after = sample.after as { text: string; seo: Seo }

const FEATURES = [
  { icon: 'shield', title: 'SEO-проверка и стоп-слова', text: 'Длина под лимит площадки, вхождения каждого ключа, подсветка «лучший», «скидка», контактов и чужих площадок.' },
  { icon: 'table', title: 'Пакет Excel на 100 товаров', text: 'Загрузите таблицу — получите таблицу с описаниями, длиной и SEO-оценкой. Прогресс видно в реальном времени.' },
  { icon: 'refresh', title: 'Перегенерировать и сократить', text: 'Не понравилось — новый вариант в один клик. «Сократить до 1000» оставит главное и все ключи.' },
  { icon: 'tag', title: 'Тон и площадка', text: 'Продающий, нейтральный, премиальный или дружелюбный. Правила WB, Ozon и Яндекс Маркета учитываются автоматически.' },
  { icon: 'history', title: 'История и экспорт', text: 'Все описания сохраняются: поиск по названию и тексту, выгрузка в Excel для контент-менеджера.' },
  { icon: 'receipt', title: 'Оплата картой и чеки', text: 'ЮKassa, чек по 54-ФЗ на почту. Генерации не сгорают, при сбое нейросети кредит возвращается.' },
]

const FAQ = [
  ['Чем это лучше, чем просто спросить нейросеть?', 'Промпт уже настроен под правила маркетплейсов: длина, структура, запрет на контакты и оценочные слова. Плюс SEO-проверка, история и пакетная обработка — без копирования туда-обратно.'],
  ['Описания уникальные?', 'Да, каждый текст пишется заново по вашим характеристикам. Кнопка «Перегенерировать» даёт другой вариант того же товара.'],
  ['Что будет, если нейросеть не ответила?', 'Генерация списывается только после успешного ответа. При сбое кредит возвращается автоматически — это видно в журнале операций.'],
  ['Нужна ли карта для бесплатных генераций?', 'Нет. Войдите по e-mail или через Telegram — на счёт сразу придут 5 генераций.'],
  ['Сгорают ли генерации?', 'Нет, купленные генерации остаются на балансе, пока вы их не используете. Тарифы можно докупать.'],
  ['Можно ли загрузить свой список товаров?', 'Да: скачайте шаблон Excel, заполните название, характеристики и ключевые слова — до 100 строк за раз.'],
]

function Mock() {
  return (
    <div className="relative">
      <div className="absolute -inset-6 -z-10 rounded-[2rem] bg-gradient-to-br from-brand/25 via-brand/5 to-lime/40 blur-2xl" />
      <div className="card overflow-hidden shadow-[0_30px_80px_-30px_rgba(40,20,120,.35)]">
        <div className="flex items-center gap-1.5 border-b border-line bg-paper px-4 py-2.5">
          <span className="h-2.5 w-2.5 rounded-full bg-[#ff5f57]" />
          <span className="h-2.5 w-2.5 rounded-full bg-[#febc2e]" />
          <span className="h-2.5 w-2.5 rounded-full bg-[#28c840]" />
          <span className="ml-3 text-xs font-bold text-muted">cardgen.ru/app</span>
        </div>
        <div className="grid gap-4 p-5 sm:grid-cols-[.9fr_1.1fr]">
          <div className="space-y-3 text-sm">
            <div>
              <div className="label">Название</div>
              <div className="input text-sm">Плед вязаный крупной вязки 150x200</div>
            </div>
            <div>
              <div className="label">Характеристики</div>
              <div className="input text-sm leading-6 text-ink-2">
                Материал: акрил 70%, шерсть 30%
                <br />
                Размер: 150x200 см
                <br />
                Цвет: графит
              </div>
            </div>
            <div>
              <div className="label">Ключевые слова</div>
              <div className="flex flex-wrap gap-1.5">
                {sample.keywords.map((k) => (
                  <span key={k} className="chip bg-brand-soft text-brand">
                    {k}
                  </span>
                ))}
              </div>
            </div>
            <div className="flex gap-2 pt-1">
              <span className="chip bg-[#f6eaff] text-[#8a2be2]">Wildberries</span>
              <span className="chip bg-paper text-ink-2">Продающий</span>
            </div>
          </div>
          <div className="rounded-xl border border-line bg-paper/60 p-4">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-xs font-bold text-muted">Описание · {after.seo.length} знаков</span>
              <span className="chip bg-[#e7f7ef] text-ok">
                <Icon name="check" className="h-3 w-3" /> SEO {after.seo.score}
              </span>
            </div>
            <div className="max-h-[260px] overflow-hidden text-[13px] [mask-image:linear-gradient(#000_70%,transparent)]">
              <Highlighted text={after.text.slice(0, 560)} marks={after.seo.marks.filter((m) => m.end <= 560)} caret />
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

export default function Landing() {
  return (
    <div className="overflow-x-clip">
      <header className="sticky top-0 z-30 border-b border-line/70 bg-white/80 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5">
          <Logo />
          <nav className="hidden items-center gap-7 text-sm font-bold text-ink-2 md:flex">
            <a href="#how" className="hover:text-ink">Как работает</a>
            <a href="#features" className="hover:text-ink">Возможности</a>
            <a href="#pricing" className="hover:text-ink">Тарифы</a>
            <a href="#faq" className="hover:text-ink">Вопросы</a>
          </nav>
          <div className="flex items-center gap-2">
            <Link href="/login" className="btn text-ink-2 hover:text-ink">Войти</Link>
            <Link href="/login" className="btn-primary hidden sm:inline-flex">Попробовать бесплатно</Link>
          </div>
        </div>
      </header>

      <section className="grid-bg">
        <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 pt-14 pb-20 lg:grid-cols-[1fr_1.05fr] lg:pt-20">
          <div>
            <div className="chip mb-5 border border-line bg-white text-ink-2">
              <span className="h-1.5 w-1.5 rounded-full bg-ok" /> Wildberries · Ozon · Яндекс Маркет
            </div>
            <h1 className="text-[40px] leading-[1.05] font-extrabold tracking-tight sm:text-[56px]">
              Описание карточки <span className="text-brand">за&nbsp;10&nbsp;секунд</span> — сразу под правила площадки
            </h1>
            <p className="mt-5 max-w-xl text-lg leading-relaxed text-ink-2">
              Вставьте название, характеристики и ключевые слова. Нейросеть напишет продающий текст, а SEO-проверка подсветит стоп-слова и пропущенные ключи.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link href="/login" className="btn-primary px-6 py-3.5 text-base">
                <Icon name="spark" /> 5 описаний бесплатно
              </Link>
              <a href="#pricing" className="btn-ghost px-6 py-3.5 text-base">Тарифы от 3,30 ₽</a>
            </div>
            <p className="mt-4 text-sm text-muted">Без карты · вход по e-mail или через Telegram</p>
          </div>
          <Mock />
        </div>
      </section>

      <section className="border-y border-line bg-white">
        <div className="mx-auto grid max-w-6xl grid-cols-2 gap-6 px-5 py-8 md:grid-cols-4">
          {[
            ['10 сек', 'на одно описание'],
            ['100', 'товаров в одном Excel'],
            ['3', 'маркетплейса и 4 тона'],
            ['3,30 ₽', 'за описание на «Про»'],
          ].map(([a, b]) => (
            <div key={b}>
              <div className="text-3xl font-extrabold tracking-tight">{a}</div>
              <div className="text-sm text-muted">{b}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-5 py-20" id="example">
        <div className="max-w-2xl">
          <div className="text-sm font-extrabold tracking-wide text-brand uppercase">Было → стало</div>
          <h2 className="mt-2 text-3xl font-extrabold tracking-tight sm:text-4xl">Карточку не заблокируют, а покупатель найдёт её по запросу</h2>
        </div>
        <div className="mt-10 grid gap-5 lg:grid-cols-[.8fr_1.2fr]">
          <div className="card p-6">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <div className="font-extrabold">Было: текст продавца</div>
                <div className="text-sm text-muted">{before.seo.length} знаков</div>
              </div>
              <ScoreRing score={before.seo.score} />
            </div>
            <Highlighted text={before.text} marks={before.seo.marks} />
            <ul className="mt-5 space-y-1.5 text-sm">
              {before.seo.issues.slice(0, 6).map((i) => (
                <li key={i.text} className="flex gap-2 text-ink-2">
                  <span className={i.level === 'error' ? 'text-bad' : 'text-warn'}>●</span>
                  {i.text}
                </li>
              ))}
            </ul>
          </div>
          <div className="card border-brand/30 p-6 ring-4 ring-brand/5">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <div className="font-extrabold">Стало: CardGen AI</div>
                <div className="text-sm text-muted">
                  {after.seo.length} знаков · все ключи на месте · без стоп-слов
                </div>
              </div>
              <ScoreRing score={after.seo.score} />
            </div>
            <Highlighted text={after.text} marks={after.seo.marks} />
          </div>
        </div>
      </section>

      <section id="how" className="bg-ink text-white">
        <div className="mx-auto max-w-6xl px-5 py-20">
          <h2 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Три шага до готовой карточки</h2>
          <div className="mt-10 grid gap-5 md:grid-cols-3">
            {[
              ['01', 'Опишите товар', 'Название, характеристики в свободной форме и 2–5 ключевых запросов, по которым ищут покупатели.'],
              ['02', 'Получите текст', 'Описание печатается в реальном времени. Тон и площадку выбираете вы, длина — по правилам площадки.'],
              ['03', 'Проверьте и вставьте', 'SEO-оценка, вхождения ключей и подсветка запрещённого. Копировать — одна кнопка.'],
            ].map(([n, t, d]) => (
              <div key={n} className="rounded-2xl border border-white/10 bg-white/[.04] p-6">
                <div className="text-sm font-extrabold text-lime">{n}</div>
                <div className="mt-3 text-xl font-extrabold">{t}</div>
                <p className="mt-2 leading-relaxed text-white/70">{d}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="features" className="mx-auto max-w-6xl px-5 py-20">
        <h2 className="max-w-2xl text-3xl font-extrabold tracking-tight sm:text-4xl">Всё, что нужно продавцу для текстов</h2>
        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f) => (
            <div key={f.title} className="card p-6">
              <div className="grid h-11 w-11 place-items-center rounded-xl bg-brand-soft text-brand">
                <Icon name={f.icon} className="h-5 w-5" />
              </div>
              <div className="mt-4 text-lg font-extrabold">{f.title}</div>
              <p className="mt-1.5 leading-relaxed text-ink-2">{f.text}</p>
            </div>
          ))}
        </div>
      </section>

      <section id="pricing" className="border-t border-line bg-white">
        <div className="mx-auto max-w-6xl px-5 py-20">
          <div className="text-center">
            <h2 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Тарифы без подписки</h2>
            <p className="mt-3 text-ink-2">Платите за пакет генераций — они не сгорают</p>
          </div>
          <div className="mx-auto mt-10 grid max-w-5xl gap-5 md:grid-cols-3">
            {PLANS.map((p) => {
              const hot = p.code === 'pro'
              return (
                <div key={p.code} className={`relative rounded-2xl border p-7 ${hot ? 'border-ink bg-ink text-white' : 'border-line bg-white'}`}>
                  {'badge' in p && <span className="chip absolute top-6 right-6 bg-lime text-ink">{p.badge}</span>}
                  <div className="text-lg font-extrabold">{p.title}</div>
                  <div className="mt-4 flex items-end gap-1">
                    <span className="text-5xl font-extrabold tracking-tight">{p.price}</span>
                    <span className={`mb-1.5 font-bold ${hot ? 'text-white/60' : 'text-muted'}`}>₽</span>
                  </div>
                  <div className={`mt-1 text-sm ${hot ? 'text-white/60' : 'text-muted'}`}>
                    {p.credits} генераций{p.price ? ` · ${(p.price / p.credits).toFixed(2).replace('.', ',')} ₽ за описание` : ' · навсегда'}
                  </div>
                  <ul className="mt-6 space-y-2.5 text-[15px]">
                    {p.features.map((f) => (
                      <li key={f} className="flex gap-2.5">
                        <Icon name="check" className={`mt-0.5 h-4 w-4 shrink-0 ${hot ? 'text-lime' : 'text-ok'}`} />
                        {f}
                      </li>
                    ))}
                  </ul>
                  <Link href={p.price ? `/login?next=/app/billing?plan=${p.code}` : '/login'} className={`mt-8 w-full ${hot ? 'btn bg-lime text-ink hover:bg-[#c7ec3d]' : p.price ? 'btn-dark' : 'btn-ghost'}`}>
                    {p.price ? `Купить за ${p.price} ₽` : 'Начать бесплатно'}
                  </Link>
                </div>
              )
            })}
          </div>
          <p className="mt-6 text-center text-sm text-muted">Оплата картой через ЮKassa · чек по 54-ФЗ приходит на e-mail</p>
        </div>
      </section>

      <section id="faq" className="mx-auto max-w-3xl px-5 py-20">
        <h2 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Частые вопросы</h2>
        <div className="mt-8 divide-y divide-line rounded-2xl border border-line bg-white">
          {FAQ.map(([q, a]) => (
            <details key={q} className="group px-6 py-5">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-extrabold">
                {q}
                <span className="text-xl text-muted transition group-open:rotate-45">+</span>
              </summary>
              <p className="mt-3 leading-relaxed text-ink-2">{a}</p>
            </details>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-5 pb-20">
        <div className="relative overflow-hidden rounded-3xl bg-brand px-8 py-14 text-white sm:px-14">
          <div className="absolute -top-20 -right-20 h-72 w-72 rounded-full bg-lime/40 blur-3xl" />
          <h2 className="relative max-w-xl text-3xl font-extrabold tracking-tight sm:text-4xl">Первые 5 описаний — бесплатно</h2>
          <p className="relative mt-3 max-w-lg text-white/80">Проверьте на своих товарах. Без карты и подписки.</p>
          <Link href="/login" className="btn relative mt-7 bg-white px-6 py-3.5 text-base text-ink hover:bg-lime">
            Попробовать <Icon name="arrow" />
          </Link>
        </div>
      </section>

      <footer className="border-t border-line bg-white">
        <div className="mx-auto flex max-w-6xl flex-col gap-4 px-5 py-8 text-sm text-muted sm:flex-row sm:items-center sm:justify-between">
          <Logo />
          <div>© 2026 CardGen AI · Демо-проект: оплата и нейросеть работают в режиме эмуляции</div>
        </div>
      </footer>
    </div>
  )
}
