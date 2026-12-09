import Link from 'next/link'
import { Logo } from '@/components/ui'

export default function NotFound() {
  return (
    <div className="grid min-h-screen place-items-center px-6 text-center">
      <div>
        <div className="flex justify-center">
          <Logo />
        </div>
        <div className="mt-8 text-7xl font-extrabold tracking-tight text-brand">404</div>
        <p className="mt-3 text-ink-2">Такой страницы нет. Возможно, её перенесли.</p>
        <Link href="/" className="btn-primary mt-6">
          На главную
        </Link>
      </div>
    </div>
  )
}
