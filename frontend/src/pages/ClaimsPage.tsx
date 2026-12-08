import { useState } from 'react'
import ClaimsTable from '../components/ClaimsTable.tsx'
import ClaimImport from '../components/import/ClaimImport.tsx'
import { useClaims } from '../hooks/useClaims.ts'

export default function ClaimsPage() {
  // Bumped after an import so the table refetches with the new data.
  const [version, setVersion] = useState<number>(0)
  const { claims, loading, error } = useClaims(version)

  return (
    <>
      <h1>Claim management</h1>
      <ClaimImport onImported={() => setVersion((v) => v + 1)} />
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      <ClaimsTable claims={claims} isLoading={loading} />
    </>
  )
}
