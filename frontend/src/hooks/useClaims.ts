import { useEffect, useState } from 'react'
import { listClaims } from '../api/claims.ts'
import type { Claim } from '../types/claims.ts'
import { errorMessage } from '../utils/format.ts'

interface LoadedClaims {
  key: string
  claims: Claim[]
  error: string
}

export interface ClaimsList {
  claims: Claim[]
  /** True while the claims (re)load. */
  loading: boolean
  error: string
}

/** Loads every claim. Bump `version` to refetch (e.g. after an import). Filtering by status happens in ClaimsTable. */
export function useClaims(version = 0): ClaimsList {
  const [loaded, setLoaded] = useState<LoadedClaims | null>(null)
  const key = String(version)

  useEffect(() => {
    let cancelled = false
    listClaims()
      .then((claims) => {
        if (!cancelled) setLoaded({ key, claims, error: '' })
      })
      .catch((err: unknown) => {
        if (!cancelled) setLoaded({ key, claims: [], error: errorMessage(err, 'Failed to load claims') })
      })
    return () => {
      cancelled = true
    }
  }, [key])

  return {
    claims: loaded?.claims ?? [],
    loading: loaded?.key !== key,
    error: loaded?.key === key ? loaded.error : '',
  }
}
