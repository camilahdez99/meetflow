import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'

import { api, tokenStore, type User } from './api'

interface AuthState {
  user: User | null
  loading: boolean
  requireAuth: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthState | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [requireAuth, setRequireAuth] = useState(true)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    // Averigua si el login está activo y, en modo interno, entra directo con la
    // identidad por defecto (me() responde sin token cuando require_auth es false).
    const configPromise = api
      .config()
      .then((cfg) => setRequireAuth(cfg.require_auth))
      .catch(() => setRequireAuth(true))
    const mePromise = api
      .me()
      .then(setUser)
      .catch(() => tokenStore.clear())
    Promise.all([configPromise, mePromise]).finally(() => setLoading(false))
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const { access_token } = await api.login(email, password)
    tokenStore.set(access_token)
    setUser(await api.me())
  }, [])

  const logout = useCallback(() => {
    tokenStore.clear()
    setUser(null)
  }, [])

  const value = useMemo(
    () => ({ user, loading, requireAuth, login, logout }),
    [user, loading, requireAuth, login, logout],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth debe usarse dentro de AuthProvider')
  return context
}
