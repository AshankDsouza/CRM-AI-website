import { useCallback, useEffect, useState } from 'react'
import { listClaims } from '../api/claims.ts'
import { useAuth } from '../auth/useAuth.ts'
import ClaimsImport from '../components/ClaimsImport.tsx'
import ClaimsTable from '../components/ClaimsTable.tsx'
import type { Claim } from '../types/claims.ts'

export default function Dashboard() {
  const { user, logout } = useAuth()
  const [claims, setClaims] = useState<Claim[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string>('')

  // State is only set in promise callbacks, so this is safe to call from an effect.
  const fetchClaims = useCallback((): void => {
    listClaims()
      .then((data) => {
        setClaims(data)
        setError('')
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : 'Failed to load claims'))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    fetchClaims()
  }, [fetchClaims])

  const reloadClaims = useCallback((): void => {
    setLoading(true)
    fetchClaims()
  }, [fetchClaims])

  if (user === null) return null
  const firstName = user.full_name.split(' ')[0] ?? user.full_name

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">CRM</div>
        <div className="topbar-right">
          <span className="muted">{user.email}</span>
          <button type="button" className="secondary" onClick={logout}>
            Sign out
          </button>
        </div>
      </header>
      <main className="content">
        <h1>Hello, {firstName} 👋</h1>
        <ClaimsImport onImported={reloadClaims} />
        <ClaimsTable claims={claims} loading={loading} error={error} />
      </main>
    </div>
  )
}
