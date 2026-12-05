import type { ChangeEvent } from 'react'
import {
  ALL_STATUSES,
  CLAIM_STATUSES,
  parseStatusFilter,
  type Claim,
  type ClaimStatus,
  type StatusFilter,
} from '../types/claims.ts'

const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })

const STATUS_CLASS: Record<ClaimStatus, string> = {
  New: 'status-new',
  'In Review': 'status-review',
  Appealed: 'status-appealed',
  Paid: 'status-paid',
  'Denied - Final': 'status-denied',
}

interface ClaimsTableProps {
  claims: Claim[]
  loading: boolean
  error: string
  statusFilter: StatusFilter
  onStatusFilterChange: (filter: StatusFilter) => void
}

export default function ClaimsTable({ claims, loading, error, statusFilter, onStatusFilterChange }: ClaimsTableProps) {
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
                <tr key={c.id}>
                  <td>{c.account_id}</td>
                  <td className="mono">{c.claim_number}</td>
                  <td>{c.patient_ref}</td>
                  <td>{c.payer_name ?? <span className="muted">—</span>}</td>
                  <td>{c.date_of_service}</td>
                  <td className="sorted-col">{c.denial_date ?? <span className="muted">—</span>}</td>
                  <td className="num">{money.format(c.billed_amount)}</td>
                  <td className="num">{money.format(c.expected_amount)}</td>
                  <td>{c.denial_reason ?? <span className="muted">—</span>}</td>
                  <td>
                    <span className={`badge ${STATUS_CLASS[c.status]}`}>{c.status}</span>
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
