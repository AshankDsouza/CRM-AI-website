import { useCallback } from 'react'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { savePayment } from '../../api/payments.ts'
import type { PaymentDraft, PaymentDraftValues } from '../../types/payments.ts'
import { formatMoney, todayIso } from '../../utils/format.ts'
import { normalizeAccountId, normalizeClaimNumber } from '../../utils/importValues.ts'
import { normalizeReference } from '../../utils/paymentCsv.ts'
import { PAYMENT_FIELD_LABELS as L, toPaymentInput, validatePayment, type ClaimIndex } from '../../utils/paymentValidation.ts'
import { DateField, MoneyField } from './Fields.tsx'
import ReviewStepper, { FieldSection, type FieldContext } from './ReviewStepper.tsx'

interface PaymentReviewFormProps {
  fileName: string
  drafts: PaymentDraft[]
  claims: ClaimIndex
  /** References of payments already in the system. */
  existingReferences: ReadonlySet<string>
  onClose: (savedCount: number) => void
}

function PaymentFields({ values: v, setField, fieldProps: p, claims }: FieldContext<PaymentDraftValues> & { claims: ClaimIndex }) {
  const claim = claims.find(v.account_id, v.claim_number)
  return (
    <>
      <FieldSection title="Claim it pays">
        <TextField {...p('account_id', L.account_id, true)} onBlur={() => setField('account_id', normalizeAccountId(v.account_id))} />
        <TextField {...p('claim_number', L.claim_number, true)} onBlur={() => setField('claim_number', normalizeClaimNumber(v.claim_number))} />
      </FieldSection>
      <Typography variant="body2" color="text.secondary" sx={{ mt: -1, mb: 2 }}>
        {claim
          ? `Matches claim ${claim.account_id}/${claim.claim_number} · ${claim.payer_name ?? 'no payer'} · ` +
            `expected ${formatMoney(claim.expected_amount)}, still owed ${formatMoney(claim.outstanding)}`
          : 'No matching claim yet.'}
      </Typography>
      <FieldSection title="Payment">
        <TextField {...p('reference', L.reference, true)} onBlur={() => setField('reference', normalizeReference(v.reference))} />
        <DateField {...p('payment_date', L.payment_date, true)} />
        <MoneyField {...p('amount', L.amount, true)} onTidy={(m) => setField('amount', m)} />
      </FieldSection>
    </>
  )
}

/** Review an uploaded payments file one payment at a time; each saved payment is created or updated by reference. */
export default function PaymentReviewForm({ fileName, drafts, claims, existingReferences, onClose }: PaymentReviewFormProps) {
  const today = todayIso()
  const validate = useCallback((v: PaymentDraftValues) => validatePayment(v, today, claims), [today, claims])
  return (
    <ReviewStepper
      fileName={fileName}
      noun="payment"
      items={drafts}
      validate={validate}
      save={(v) => savePayment(v.reference.trim(), toPaymentInput(v))}
      recordKey={(v) => v.reference.trim()}
      existingKeys={existingReferences}
      describe={(v) => `${v.reference || '?'} for ${v.account_id || '?'} / ${v.claim_number || '?'}`}
      renderFields={(ctx) => <PaymentFields {...ctx} claims={claims} />}
      onClose={onClose}
    />
  )
}
