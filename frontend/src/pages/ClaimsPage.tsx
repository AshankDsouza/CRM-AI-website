import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import ClaimsTable from '../components/ClaimsTable.tsx'
import DataImport from '../components/DataImport.tsx'
import { useClaims } from '../hooks/useClaims.ts'
import { DEFAULT_STATUS_FILTER, parseStatusFilter, type StatusFilter } from '../types/claims.ts'

export default function ClaimsPage() {
  // The filter lives in the URL (?status=...) so refresh/back/links keep it. Default: New.
  const [searchParams, setSearchParams] = useSearchParams()
  const filter = parseStatusFilter(searchParams.get('status'))
  // Bumped after an import so the table refetches with the new data.
  const [version, setVersion] = useState<number>(0)
  const { claims, loading, error } = useClaims(filter, version)

  function changeFilter(next: StatusFilter): void {
    setSearchParams(next === DEFAULT_STATUS_FILTER ? {} : { status: next }, { replace: true })
  }

  return (
    <>
      <h1>Claim management</h1>
      <DataImport onImported={() => setVersion((v) => v + 1)} />
      <ClaimsTable
        claims={claims}
        loading={loading}
        error={error}
        statusFilter={filter}
        onStatusFilterChange={changeFilter}
      />
    </>
  )
}
