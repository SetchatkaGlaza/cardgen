import type { Metadata, Viewport } from 'next'
import localFont from 'next/font/local'
import './globals.css'

const manrope = localFont({
  src: [
    { path: './fonts/Manrope-Regular.ttf', weight: '400' },
    { path: './fonts/Manrope-Bold.ttf', weight: '700' },
    { path: './fonts/Manrope-ExtraBold.ttf', weight: '800' },
  ],
  variable: '--font-manrope',
  display: 'swap',
})

export const metadata: Metadata = {
  title: 'CardGen AI — описания карточек для Wildberries и Ozon за 10 секунд',
  description:
    'Нейросеть пишет продающие описания товаров под правила Wildberries, Ozon и Яндекс Маркета: ключевые слова, SEO-проверка, стоп-слова, пакетная обработка Excel.',
  openGraph: {
    title: 'CardGen AI — описания карточек за 10 секунд',
    description: 'Описание под правила маркетплейса, SEO-проверка и пакет из 100 товаров за раз.',
    type: 'website',
    locale: 'ru_RU',
  },
  icons: { icon: '/favicon.svg' },
}

export const viewport: Viewport = { themeColor: '#6d4aff', width: 'device-width', initialScale: 1 }

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru" className={manrope.variable}>
      <body className="font-sans">{children}</body>
    </html>
  )
}
