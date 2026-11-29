import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, setToken, setUnauthorizedHandler } from './api'
import type { Role, User } from './types'

interface AuthState {
  user: User | null
  signIn: (email: string, password: string) => Promise<User>
  signOut: (reason?: string) => void
  notice: string | null
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const signOut = useCallback((reason?: string) => {
    setToken(null)
    setUser(null)
    setNotice(reason ?? null)
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(() => signOut('Your session ended. Sign in again to continue.'))
  }, [signOut])

  const signIn = useCallback(async (email: string, password: string) => {
    const res = await api.login(email, password)
    setToken(res.access_token)
    setUser(res.user)
    setNotice(null)
    return res.user
  }, [])

  const value = useMemo(() => ({ user, signIn, signOut, notice }), [user, signIn, signOut, notice])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}

export const REVIEWER_ROLES: Role[] = ['FINANCE', 'LEGAL', 'APPROVER']

export function homeFor(role: Role) {
  if (role === 'PROCUREMENT') return '/due'
  if (REVIEWER_ROLES.includes(role)) return '/reviews'
  return '/renewals'
}

export const ROLE_LABEL: Record<Role, string> = {
  PROCUREMENT: 'Procurement', FINANCE: 'Finance', LEGAL: 'Legal', APPROVER: 'Approver', ADMIN: 'Admin',
}
