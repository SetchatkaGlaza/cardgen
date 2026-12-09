'use client'

import { createContext, useContext } from 'react'
import type { Me } from '@/lib/api'

export type Session = {
  me: Me
  setBalance: (n: number) => void
  reload: () => Promise<void>
}

export const SessionContext = createContext<Session | null>(null)

export function useSession(): Session {
  const s = useContext(SessionContext)
  if (!s) throw new Error('useSession вне кабинета')
  return s
}
