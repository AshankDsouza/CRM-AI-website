import { useCallback } from 'react'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { saveClaim } from '../../api/claims.ts'
import { CLAIM_STATUSES, type ClaimDraft, type ClaimDraftValues } from '../../types/claims.ts'
import { CLAIM_FIELD_LABELS as L, toClaimInput, validateClaim } from '../../utils/claimValidation.ts'
import { todayIso } from '../../utils/format.ts'
import { normalizeAccountId, normalizeClaimNumber } from '../../utils/importValues.ts'
import { DateField, MoneyField } from './Fields.tsx'
import ReviewStepper, { FieldSection, type FieldContext } from './ReviewStepper.tsx'

interface ClaimReviewFormProps {
  fileName: string
  drafts: ClaimDraft[]
  /** "ACCOUNT/CLAIM_NUMBER" of claims already in the system. */
  existingKeys: ReadonlySet<string>
  onClose: (savedCount: number) => void
}

const claimKey = (v: ClaimDraftValues): string =>
  v.account_id.trim() && v.claim_number.trim() ? `${v.account_id.trim()}/${v.claim_number.trim()}` : ''

function ClaimFields({ values: v, setField, fieldProps: p }: FieldContext<ClaimDraftValues>) {
  const statusKnown = (CLAIM_STATUSES as readonly string[]).includes(v.status)
  return (
    <>
      <FieldSection title="Claim">
        <TextField {...p('account_id', L.account_id, true)} onBlur={() => setField('account_id', normalizeAccountId(v.account_id))} />
        <TextField {...p('claim_number', L.claim_number, true)} onBlur={() => setField('claim_number', normalizeClaimNumber(v.claim_number))} />
        <TextField {...p('patient_ref', L.patient_ref, true)} />
        <TextField {...p('payer_name', L.payer_name, true)} />
        <TextField {...p('status', L.status, true)} select>
          {!statusKnown && (
            <MenuItem value={v.status} disabled>
              {v.status || 'Choose a status'}
            </MenuItem>
          )}
          {CLAIM_STATUSES.map((s) => (
            <MenuItem key={s} value={s}>
              {s}
            </MenuItem>
          ))}
        </TextField>
        <TextField {...p('denial_reason', L.denial_reason)} />
      </FieldSection>
      <FieldSection title="Dates">
        <DateField {...p('date_of_service', L.date_of_service, true)} />
        <DateField {...p('denial_date', L.denial_date, true)} />
        <DateField {...p('denial_received_date', L.denial_received_date, true)} />
        <DateField {...p('next_follow_up', L.next_follow_up)} />
      </FieldSection>
      <FieldSection title="Money">
        <MoneyField {...p('billed_amount', L.billed_amount, true)} onTidy={(m) => setField('billed_amount', m)} />
        <MoneyField {...p('expected_amount', L.expected_amount, true)} onTidy={(m) => setField('expected_amount', m)} />
      </FieldSection>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        {L.created_at}: {v.created_at || 'not given (the time of saving will be used)'}
      </Typography>
    </>
  )
}

/** Review an uploaded claims file one claim at a time; each saved claim is created or updated. */
export default function ClaimReviewForm({ fileName, drafts, existingKeys, onClose }: ClaimReviewFormProps) {
  const today = todayIso()
  const validate = useCallback((v: ClaimDraftValues) => validateClaim(v, today), [today])
  return (
    <ReviewStepper
      fileName={fileName}
      noun="claim"
      items={drafts}
      validate={validate}
      save={(v) => saveClaim(v.account_id.trim(), v.claim_number.trim(), toClaimInput(v))}
      recordKey={claimKey}
      existingKeys={existingKeys}
      describe={(v) => `${v.account_id || '?'} / ${v.claim_number || '?'}`}
      renderFields={(ctx) => <ClaimFields {...ctx} />}
      onClose={onClose}
    />
  )
}
