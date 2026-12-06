import { useEffect, useState } from 'react'
import { listClaims } from '../api/claims.ts'
import { ALL_STATUSES, type Claim, type StatusFilter } from '../types/claims.ts'
import { errorMessage } from '../utils/format.ts'

interface LoadedClaims {
  key: string
  claims: Claim[]
  error: string
}

export interface ClaimsList {
  claims: Claim[]
  /** True while the current filter loads; the previous rows stay visible (dimmed) meanwhile. */
  loading: boolean
  error: string
}

/** Loads claims for a status filter. Bump `version` to refetch (e.g. after an import). */
export function useClaims(filter: StatusFilter, version = 0): ClaimsList {
  const [loaded, setLoaded] = useState<LoadedClaims | null>(null)
  const key = `${filter}|${version}`

  useEffect(() => {
    let cancelled = false
    listClaims(filter === ALL_STATUSES ? undefined : filter)
      .then((claims) => {
        if (!cancelled) setLoaded({ key, claims, error: '' })
      })
      .catch((err: unknown) => {
        if (!cancelled) setLoaded({ key, claims: [], error: errorMessage(err, 'Failed to load claims') })
      })
    return () => {
      cancelled = true
    }
  }, [key, filter])

  return {
    claims: loaded?.claims ?? [],
    loading: loaded?.key !== key,
    error: loaded?.key === key ? loaded.error : '',
  }
}
