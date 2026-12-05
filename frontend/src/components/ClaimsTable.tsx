import type { Claim, ClaimStatus } from '../types/claims.ts'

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
}

export default function ClaimsTable({ claims, loading, error }: ClaimsTableProps) {
  return (
    <section className="card">
      <div className="card-header">
        <h2>Claims {claims.length > 0 && <span className="muted">({claims.length})</span>}</h2>
      </div>

      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      {loading && claims.length === 0 && <p className="muted">Loading…</p>}
      {!loading && !error && claims.length === 0 && (
        <p className="muted">No claims yet. Upload a CSV to get started.</p>
      )}

      {claims.length > 0 && (
        <div className="table-wrap">
          <table className="claims-table">
            <thead>
              <tr>
                <th>Account</th>
                <th>Claim #</th>
                <th>Patient</th>
                <th>Payer</th>
                <th>Service date</th>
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
