import { useSearchParams } from 'react-router-dom'
import { useAuth } from '../auth/useAuth.ts'
import ClaimsTable from '../components/ClaimsTable.tsx'
import { useClaims } from '../hooks/useClaims.ts'
import { DEFAULT_STATUS_FILTER, parseStatusFilter, type StatusFilter } from '../types/claims.ts'
import { appealDaysLeft } from '../utils/appeal.ts'
import { todayIso } from '../utils/format.ts'

const HIGH_PRIORITY_DAYS = 60

export default function HomePage() {
  const { user } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const filter = parseStatusFilter(searchParams.get('status'))
  const today = todayIso()
  const { claims: all, loading, error } = useClaims(filter)
  // Appeal window still open, with at most 60 days left. The API's order (oldest denial first) is kept.
  const claims = all.filter((c) => {
    if (c.denial_date === null) return false
    const left = appealDaysLeft(c.denial_date, today)
    return left >= 0 && left <= HIGH_PRIORITY_DAYS
  })

  function changeFilter(next: StatusFilter): void {
    setSearchParams(next === DEFAULT_STATUS_FILTER ? {} : { status: next }, { replace: true })
  }

  if (user === null) return null
  const firstName = user.full_name.split(' ')[0] ?? user.full_name

  return (
    <>
      <h1>Hello, {firstName} 👋</h1>
      <ClaimsTable
        claims={claims}
        loading={loading}
        error={error}
        statusFilter={filter}
        onStatusFilterChange={changeFilter}
        title="High priority items with less or equal to 60 days"
        description="An appeal has to be filed within 180 days of denial_date. These are the claims with less or equal to 60 days."
        emptyMessage="No claims with 60 days or less left to appeal for this status."
        daysLeftAsOf={today}
      />
    </>
  )
}
