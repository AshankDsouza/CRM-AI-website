import type { Payment } from '../../types/claims.ts'
import { formatMoney } from '../../utils/format.ts'

export default function PaymentsTable({ payments }: { payments: Payment[] }) {
  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2>
            Payments <span className="muted">({payments.length})</span>
          </h2>
          <p className="muted">Most recent first.</p>
        </div>
      </div>

      {payments.length === 0 ? (
        <p className="muted">No payments recorded for this claim.</p>
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Date</th>
                <th className="num">Amount</th>
                <th>Reference</th>
              </tr>
            </thead>
            <tbody>
              {payments.map((p) => (
                <tr key={p.id}>
                  <td>{p.payment_date}</td>
                  <td className="num">{formatMoney(p.amount)}</td>
                  <td className="mono">{p.reference}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
