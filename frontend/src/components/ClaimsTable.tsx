import type { ChangeEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { ALL_STATUSES, CLAIM_STATUSES, parseStatusFilter, type Claim, type StatusFilter } from '../types/claims.ts'
import { appealDaysLeft } from '../utils/appeal.ts'
import { formatMoney } from '../utils/format.ts'
import StatusBadge from './StatusBadge.tsx'

interface ClaimsTableProps {
  claims: Claim[]
  loading: boolean
  error: string
  statusFilter: StatusFilter
  onStatusFilterChange: (filter: StatusFilter) => void
  title?: string
  description?: string
  /** Shown when there are no rows; defaults to a message about the status filter. */
  emptyMessage?: string
  /** "Today" (YYYY-MM-DD). When given, a "Days left" to appeal column is shown. */
  daysLeftAsOf?: string
}

const URGENT_DAYS = 30

export default function ClaimsTable({
  claims,
  loading,
  error,
  statusFilter,
  onStatusFilterChange,
  title = 'Claims',
  description = 'Sorted by denial date: oldest (highest priority) first.',
  emptyMessage,
  daysLeftAsOf,
}: ClaimsTableProps) {
  const navigate = useNavigate()
  const location = useLocation()
  // Remember the list's filter so "Back to claims" on the detail page returns to it.
  const linkState = { listSearch: location.search }

  function handleFilterChange(e: ChangeEvent<HTMLSelectElement>): void {
    onStatusFilterChange(parseStatusFilter(e.target.value))
  }

  const emptyText =
    emptyMessage ??
    (statusFilter === ALL_STATUSES
      ? 'No claims yet. Import a claims CSV above to get started.'
      : `No claims with status "${statusFilter}".`)

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2>
            {title} {!loading && <span className="muted">({claims.length})</span>}
          </h2>
          <p className="muted">{description}</p>
        </div>
        <label className="filter">
          Status
          <select value={statusFilter} onChange={handleFilterChange} disabled={loading && claims.length === 0}>
            {CLAIM_STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
            <option value={ALL_STATUSES}>All statuses</option>
          </select>
        </label>
      </div>

      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      {loading && claims.length === 0 && <p className="muted">Loading…</p>}
      {!loading && !error && claims.length === 0 && <p className="muted">{emptyText}</p>}

      {claims.length > 0 && (
        <div className={`table-wrap${loading ? ' is-loading' : ''}`} aria-busy={loading}>
          <table className="claims-table">
            <thead>
              <tr>
                <th>Account</th>
                <th>Claim #</th>
                <th>Patient</th>
                <th>Payer</th>
                <th>Service date</th>
                <th aria-sort="ascending" title="Sorted: oldest denial first">
                  Denial date ↑
                </th>
                {daysLeftAsOf !== undefined && (
                  <th className="num" title="Days left to file an appeal (180 days from denial date)">
                    Days left
                  </th>
                )}
                <th className="num">Billed</th>
                <th className="num">Expected</th>
                <th>Denial reason</th>
                <th>Status</th>
                <th>Next follow-up</th>
              </tr>
            </thead>
            <tbody>
              {claims.map((c) => (
                <tr
                  key={c.id}
                  className="clickable"
                  onClick={() => void navigate(`/claims/${c.id}`, { state: linkState })}
                >
                  <td>{c.account_id}</td>
                  <td className="mono">
                    <Link to={`/claims/${c.id}`} state={linkState} onClick={(e) => e.stopPropagation()}>
                      {c.claim_number}
                    </Link>
                  </td>
                  <td>{c.patient_ref}</td>
                  <td>{c.payer_name ?? <span className="muted">—</span>}</td>
                  <td>{c.date_of_service}</td>
                  <td className="sorted-col">{c.denial_date ?? <span className="muted">—</span>}</td>
                  {daysLeftAsOf !== undefined && <DaysLeftCell denialDate={c.denial_date} today={daysLeftAsOf} />}
                  <td className="num">{formatMoney(c.billed_amount)}</td>
                  <td className="num">{formatMoney(c.expected_amount)}</td>
                  <td>{c.denial_reason ?? <span className="muted">—</span>}</td>
                  <td>
                    <StatusBadge status={c.status} />
                  </td>
                  <td>{c.next_follow_up ?? <span className="muted">—</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

function DaysLeftCell({ denialDate, today }: { denialDate: string | null; today: string }) {
  if (denialDate === null) {
    return (
      <td className="num">
        <span className="muted">—</span>
      </td>
    )
  }
  const left = appealDaysLeft(denialDate, today)
  return (
    <td className="num">
      <span className={`days-left${left <= URGENT_DAYS ? ' urgent' : ''}`}>{left < 0 ? 'closed' : left}</span>
    </td>
  )
}
