import { useCallback, useEffect, useState } from 'react'
import { api, tokenStore } from '../api/client.js'
import { AuthContext } from './useAuth.js'


export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(tokenStore.get()))

  useEffect(() => {
    if (!tokenStore.get()) return
    api('/auth/me')
      .then(setUser)
      .catch(() => tokenStore.clear())
      .finally(() => setLoading(false))
  }, [])

  const handleToken = useCallback((data) => {
    tokenStore.set(data.access_token)
    setUser(data.user)
    return data.user
  }, [])

  const login = useCallback(
    (email, password) => api('/auth/login', { method: 'POST', body: { email, password } }).then(handleToken),
    [handleToken],
  )

  const signup = useCallback(
    (full_name, email, password) =>
      api('/auth/signup', { method: 'POST', body: { full_name, email, password } }).then(handleToken),
    [handleToken],
  )

  const logout = useCallback(() => {
    tokenStore.clear()
    setUser(null)
  }, [])

  return (
    <AuthContext.Provider value={{ user, loading, login, signup, logout }}>{children}</AuthContext.Provider>
  )
}

