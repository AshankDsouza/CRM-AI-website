import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { listClaims } from '../api/claims.ts'
import ClaimsTable from '../components/ClaimsTable.tsx'
import DataImport from '../components/DataImport.tsx'
import {
  ALL_STATUSES,
  DEFAULT_STATUS_FILTER,
  parseStatusFilter,
  type Claim,
  type StatusFilter,
} from '../types/claims.ts'

interface LoadedClaims {
  key: string
  claims: Claim[]
  error: string
}

export default function ClaimsPage() {
  // The filter lives in the URL (?status=...) so refresh/back/links keep it. Default: New.
  const [searchParams, setSearchParams] = useSearchParams()
  const filter = parseStatusFilter(searchParams.get('status'))
  const [loaded, setLoaded] = useState<LoadedClaims | null>(null)
  // Bumped after an import so the table refetches with the new data.
  const [version, setVersion] = useState<number>(0)
  const key = `${filter}|${version}`

  useEffect(() => {
    let cancelled = false
    listClaims(filter === ALL_STATUSES ? undefined : filter)
      .then((claims) => {
        if (!cancelled) setLoaded({ key, claims, error: '' })
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setLoaded({ key, claims: [], error: err instanceof Error ? err.message : 'Failed to load claims' })
        }
      })
    return () => {
      cancelled = true
    }
  }, [filter, key])

  function changeFilter(next: StatusFilter): void {
    setSearchParams(next === DEFAULT_STATUS_FILTER ? {} : { status: next }, { replace: true })
  }

  // While a new filter loads, keep showing the previous rows (dimmed) instead of flashing empty.
  const loading = loaded?.key !== key
  return (
    <>
      <h1>Claim management</h1>
      <DataImport onImported={() => setVersion((v) => v + 1)} />
      <ClaimsTable
        claims={loaded?.claims ?? []}
        loading={loading}
        error={loaded?.key === key ? loaded.error : ''}
        statusFilter={filter}
        onStatusFilterChange={changeFilter}
      />
    </>
  )
}
