import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, tokenStore } from '../api/client.ts'
import type { LoginRequest, SignupRequest, TokenResponse, User } from '../types/auth.ts'
import { AuthContext, type AuthContextValue } from './useAuth.ts'

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState<boolean>(() => tokenStore.get() !== null)

  useEffect(() => {
    if (tokenStore.get() === null) return
    api<User>('/auth/me')
      .then(setUser)
      .catch(() => tokenStore.clear())
      .finally(() => setLoading(false))
  }, [])

  const handleToken = useCallback((data: TokenResponse): User => {
    tokenStore.set(data.access_token)
    setUser(data.user)
    return data.user
  }, [])

  const login = useCallback(
    (email: string, password: string): Promise<User> => {
      const body: LoginRequest = { email, password }
      return api<TokenResponse>('/auth/login', { method: 'POST', body }).then(handleToken)
    },
    [handleToken],
  )

  const signup = useCallback(
    (fullName: string, email: string, password: string): Promise<User> => {
      const body: SignupRequest = { full_name: fullName, email, password }
      return api<TokenResponse>('/auth/signup', { method: 'POST', body }).then(handleToken)
    },
    [handleToken],
  )

  const logout = useCallback((): void => {
    tokenStore.clear()
    setUser(null)
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({ user, loading, login, signup, logout }),
    [user, loading, login, signup, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
