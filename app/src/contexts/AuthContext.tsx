import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, tokenStorage } from '@/services/api/client'
import { authService } from '@/services/auth'
import type { CurrentUser } from '@/services/auth'

interface AuthContextValue {
  user: CurrentUser | null
  permissions: Set<string>
  loading: boolean
  error: string | null
  hasPermission: (code?: string) => boolean
  refresh: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<CurrentUser | null>(null)
  const [permissions, setPermissions] = useState<Set<string>>(new Set())
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    if (!tokenStorage.get()) {
      setUser(null)
      setPermissions(new Set())
      setError(null)
      setLoading(false)
      return
    }

    setLoading(true)
    setError(null)
    try {
      const me = await authService.getCurrentUser()
      setUser(me)
      setPermissions(new Set(me.permissions))
    } catch (err: unknown) {
      if (
        err instanceof ApiError &&
        (err.code === 401 || err.code === 403 || err.status === 401 || err.status === 403)
      ) {
        tokenStorage.remove()
        localStorage.removeItem('user')
        if (window.location.pathname !== '/login') {
          window.location.href = '/login'
        }
      } else {
        setError('用户信息加载失败')
      }
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const hasPermission = useCallback(
    (code?: string) => {
      if (!code) return true
      if (user?.is_superuser) return true
      return permissions.has(code)
    },
    [user, permissions]
  )

  const value = useMemo(
    () => ({ user, permissions, loading, error, hasPermission, refresh }),
    [user, permissions, loading, error, hasPermission, refresh]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within AuthProvider')
  }
  return ctx
}
