import { useState, type ReactNode } from 'react'
import { updateClaimStatus } from '../../api/claims.ts'
import { isClaimStatus, isReopening, selectableStatuses, type Claim, type ClaimStatus, type Payment } from '../../types/claims.ts'
import { errorMessage, formatMoney } from '../../utils/format.ts'
import StatusBadge from '../StatusBadge.tsx'
import ReopenReasonDialog from './ReopenReasonDialog.tsx'

interface ClaimHeaderProps {
  claim: Claim
  payments: Payment[]
  onClaimUpdated: (claim: Claim) => void
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="field">
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  )
}

const dash = <span className="muted">—</span>

export default function ClaimHeader({ claim, payments, onClaimUpdated }: ClaimHeaderProps) {
  const [draftStatus, setDraftStatus] = useState<ClaimStatus>(claim.status)
  const [saving, setSaving] = useState<boolean>(false)
  const [message, setMessage] = useState<{ kind: 'error' | 'success'; text: string } | null>(null)
  const [askingReason, setAskingReason] = useState<boolean>(false)

  const paid = payments.reduce((sum, p) => sum + p.amount, 0)
  const outstanding = claim.expected_amount - paid

  async function saveStatus(): Promise<void> {
    if (isReopening(claim.status, draftStatus)) {
      setAskingReason(true) // the dialog saves the change once a reason is entered
      return
    }
    setSaving(true)
    setMessage(null)
    try {
      const updated = await updateClaimStatus(claim.id, draftStatus)
      onClaimUpdated(updated)
      setMessage({ kind: 'success', text: `Status updated to "${updated.status}"` })
    } catch (err: unknown) {
      setMessage({ kind: 'error', text: errorMessage(err, 'Could not update status') })
    } finally {
      setSaving(false)
    }
  }

  /** Called by the dialog; throwing keeps the dialog open with the error. */
  async function reopen(reason: string): Promise<void> {
    const updated = await updateClaimStatus(claim.id, 'New', reason)
    setAskingReason(false)
    onClaimUpdated(updated)
    setMessage({ kind: 'success', text: 'Claim reopened: status updated to "New"' })
  }

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2 className="claim-title">
            Claim <span className="mono">{claim.claim_number}</span>
            <span className="muted"> · Account {claim.account_id}</span>
          </h2>
          <StatusBadge status={claim.status} />
        </div>

        <div className="status-editor">
          <label className="filter">
            Status
            <select
              value={draftStatus}
              disabled={saving}
              onChange={(e) => {
                if (isClaimStatus(e.target.value)) setDraftStatus(e.target.value)
                setMessage(null)
              }}
            >
              {selectableStatuses(claim.status).map((s) => (
                <option key={s} value={s} disabled={s === 'Paid'}>
                  {s}
                </option>
              ))}
            </select>
          </label>
          <button type="button" disabled={saving || draftStatus === claim.status} onClick={() => void saveStatus()}>
            {saving ? 'Saving…' : 'Update status'}
          </button>
        </div>
      </div>

      <ReopenReasonDialog open={askingReason} onSubmit={reopen} onCancel={() => setAskingReason(false)} />

      {message && (
        <div className={message.kind === 'error' ? 'error' : 'success'} role={message.kind === 'error' ? 'alert' : 'status'}>
          {message.text}
        </div>
      )}

      <dl className="field-grid">
        <Field label="Patient">{claim.patient_ref}</Field>
        <Field label="Payer">{claim.payer_name ?? dash}</Field>
        <Field label="Service date">{claim.date_of_service}</Field>
        <Field label="Denial date">{claim.denial_date ?? dash}</Field>
        <Field label="Denial received">{claim.denial_received_date ?? dash}</Field>
        <Field label="Denial reason">{claim.denial_reason ?? dash}</Field>
        <Field label="Next follow-up">{claim.next_follow_up ?? dash}</Field>
        {claim.reopen_reason && <Field label="Reopen reason">{claim.reopen_reason}</Field>}
        <Field label="Billed">{formatMoney(claim.billed_amount)}</Field>
      </dl>

      <ul className="stats money-stats">
        <li className="stat">
          <span>{formatMoney(claim.expected_amount)}</span>expected
        </li>
        <li className="stat created">
          <span>{formatMoney(paid)}</span>paid ({payments.length} payment{payments.length === 1 ? '' : 's'})
        </li>
        <li className={`stat ${outstanding > 0 ? 'skipped' : 'created'}`}>
          <span>{formatMoney(Math.abs(outstanding))}</span>
          {outstanding >= 0 ? 'outstanding' : 'overpaid'}
        </li>
      </ul>
    </section>
  )
}
