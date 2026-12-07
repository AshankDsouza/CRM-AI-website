import { useSearchParams } from 'react-router-dom'
import { useAuth } from '../auth/useAuth.ts'
import ClaimsTable from '../components/ClaimsTable.tsx'
import { useClaims } from '../hooks/useClaims.ts'
import { parseStatusFilter } from '../types/claims.ts'
import { appealDaysLeft } from '../utils/appeal.ts'
import { todayIso } from '../utils/format.ts'

const HIGH_PRIORITY_DAYS = 60

export default function HomePage() {
  const { user } = useAuth()
  const [searchParams] = useSearchParams()
  const filter = parseStatusFilter(searchParams.get('status'))
  const { claims, loading, error } = useClaims(filter)
  const today = todayIso()

   // Appeal window still open, with at most 60 days left. The API's order (oldest denial first) is kept.
  const highPriorityClaims = claims.filter((c) => {
    if (c.denial_received_date === null) return false
    const left = appealDaysLeft(c.denial_received_date, today)
    return left >= 0 && left <= HIGH_PRIORITY_DAYS
  })

  if (user === null) return null
  const firstName = user.full_name.split(' ')[0] ?? user.full_name

  return (
    <>
      <h1>Hello, {firstName} 👋</h1>
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      <h1>High priority items with less or equal to 60 days</h1>
      <p>An appeal has to be filed within 180 days of denial_received_date. These are the claims with less or equal to 60 days.</p>
      <ClaimsTable claims={highPriorityClaims} isLoading={loading} emptyMessage="No claims with 60 days or less left to appeal for this status." />
    </>
  )
}
