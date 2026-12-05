import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { PaymentRow, PaymentsSummary } from '../../types/payments.ts'
import { formatDateRange } from '../../utils/dateRanges.ts'
import { formatMoney } from '../../utils/format.ts'

interface PaymentsTableProps {
  payments: PaymentRow[]
  summary: PaymentsSummary | null
  rangeText: string
  loading: boolean
  error: string
  /** The filter controls, rendered at the top right of the table header. */
  filters: ReactNode
}

function plural(n: number, word: string): string {
  return `${n} ${word}${n === 1 ? '' : 's'}`
}

/** The one payments table: filters in the header, totals in the summary line and footer. */
export default function PaymentsTable({ payments, summary, rangeText, loading, error, filters }: PaymentsTableProps) {
  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2>
            Payments {summary && <span className="muted">({summary.range.count})</span>}
          </h2>
          <p className="muted">{rangeText} · most recent first.</p>
        </div>
        {filters}
      </div>

      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}

      {summary && (
        <dl className={`summary-strip${loading ? ' is-loading' : ''}`}>
          <div>
            <dt>Recovered in range</dt>
            <dd>
              {formatMoney(summary.range.total)} <span className="muted">· {plural(summary.range.count, 'payment')}</span>
            </dd>
          </div>
          <div>
            <dt>Recovered this month</dt>
            <dd>
              {formatMoney(summary.this_month.total)}{' '}
              <span className="muted">
                · {formatDateRange(summary.this_month.start, summary.this_month.end)} · last month{' '}
                {formatMoney(summary.last_month.total)}
              </span>
            </dd>
          </div>
        </dl>
      )}

      {summary === null && !error && <p className="muted">Loading payments…</p>}
      {summary !== null && payments.length === 0 && !loading && (
        <p className="muted">No payments match these filters.</p>
      )}

      {payments.length > 0 && (
        <div className={`table-wrap${loading ? ' is-loading' : ''}`} aria-busy={loading}>
          <table className="claims-table">
            <thead>
              <tr>
                <th aria-sort="descending">Date ↓</th>
                <th>Hospital</th>
                <th>Claim #</th>
                <th>Payer</th>
                <th className="num">Amount</th>
                <th>Reference</th>
              </tr>
            </thead>
            <tbody>
              {payments.map((p) => (
                <tr key={p.id}>
                  <td>{p.payment_date}</td>
                  <td>
                    {p.hospital_name ?? p.account_id} <span className="muted">({p.account_id})</span>
                  </td>
                  <td className="mono">
                    <Link to={`/claims/${p.claim_id}`}>{p.claim_number}</Link>
                  </td>
                  <td>{p.payer_name ?? <span className="muted">—</span>}</td>
                  <td className="num">{formatMoney(p.amount)}</td>
                  <td className="mono">{p.reference}</td>
                </tr>
              ))}
            </tbody>
            {summary && (
              <tfoot>
                <tr>
                  <td colSpan={4}>Total · {plural(summary.range.count, 'payment')}</td>
                  <td className="num">{formatMoney(summary.range.total)}</td>
                  <td />
                </tr>
              </tfoot>
            )}
          </table>
        </div>
      )}
    </section>
  )
}
