import type { ChangeEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import {
  ALL_STATUSES,
  CLAIM_STATUSES,
  parseStatusFilter,
  type Claim,
  type StatusFilter,
} from '../types/claims.ts'
import { formatMoney } from '../utils/format.ts'
import StatusBadge from './StatusBadge.tsx'

interface ClaimsTableProps {
  claims: Claim[]
  loading: boolean
  error: string
  statusFilter: StatusFilter
  onStatusFilterChange: (filter: StatusFilter) => void
}

export default function ClaimsTable({ claims, loading, error, statusFilter, onStatusFilterChange }: ClaimsTableProps) {
  const navigate = useNavigate()
  const location = useLocation()
  // Remember the list's filter so "Back to claims" on the detail page returns to it.
  const linkState = { listSearch: location.search }

  function handleFilterChange(e: ChangeEvent<HTMLSelectElement>): void {
    onStatusFilterChange(parseStatusFilter(e.target.value))
  }

  const emptyMessage =
    statusFilter === ALL_STATUSES
      ? 'No claims yet. Upload a CSV from the Home page to get started.'
      : `No claims with status "${statusFilter}".`

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2>
            Claims {!loading && <span className="muted">({claims.length})</span>}
          </h2>
          <p className="muted">Sorted by denial date: oldest (highest priority) first.</p>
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
      {!loading && !error && claims.length === 0 && <p className="muted">{emptyMessage}</p>}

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
