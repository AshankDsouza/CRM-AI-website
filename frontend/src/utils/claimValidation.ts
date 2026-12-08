/**
 * Rules a claim must pass before an analyst can save it from the import review form.
 * Each broken rule is reported against the field the analyst should change, so the form can mark it red.
 */
import { CLAIM_STATUSES, type ClaimDraftValues, type ClaimInput, type ClaimStatus } from '../types/claims.ts'
import { cents, parseMoney } from './importValues.ts'

export type ClaimField = keyof ClaimDraftValues
export type ClaimErrors = Partial<Record<ClaimField, string>>

export const CLAIM_FIELD_LABELS: Record<ClaimField, string> = {
  account_id: 'Hospital account',
  claim_number: 'Claim number',
  patient_ref: 'Patient reference',
  payer_name: 'Payer',
  date_of_service: 'Date of service',
  billed_amount: 'Billed amount',
  expected_amount: 'Expected amount',
  denial_date: 'Denial date',
  denial_received_date: 'Denial received',
  denial_reason: 'Denial reason',
  status: 'Status',
  next_follow_up: 'Next follow-up',
  created_at: 'Created in hospital system',
}

/** Statuses where someone still has to work the claim, so it needs a follow-up date. */
const OPEN_STATUSES: readonly ClaimStatus[] = ['New', 'In Review', 'Appealed']

const isStatus = (s: string): s is ClaimStatus => (CLAIM_STATUSES as readonly string[]).includes(s)

/** `today` is YYYY-MM-DD in the analyst's time zone (see todayIso). */
export function validateClaim(v: ClaimDraftValues, today: string): ClaimErrors {
  const e: ClaimErrors = {}
  const required = (f: ClaimField): void => {
    if (v[f].trim() === '') e[f] ??= `${CLAIM_FIELD_LABELS[f]} is required`
  }

  required('account_id')
  required('claim_number')
  required('patient_ref')
  required('payer_name')

  // Dates. Values are already YYYY-MM-DD (or blank), so they compare correctly as text.
  required('date_of_service')
  required('denial_date')
  if (v.denial_received_date === '') {
    e.denial_received_date = 'Denial received is required: the 180-day appeal deadline counts from it'
  }
  for (const f of ['date_of_service', 'denial_date', 'denial_received_date'] as const) {
    if (v[f] !== '' && v[f] > today) e[f] ??= `${CLAIM_FIELD_LABELS[f]} can't be in the future`
  }
  if (v.date_of_service !== '' && v.denial_date !== '' && v.denial_date < v.date_of_service) {
    e.denial_date ??= `Denial date can't be before the date of service (${v.date_of_service})`
  }
  if (v.denial_date !== '' && v.denial_received_date !== '' && v.denial_received_date < v.denial_date) {
    e.denial_received_date ??= `Denial received can't be before the denial date (${v.denial_date})`
  }

  // Money.
  const billed = parseMoney(v.billed_amount)
  const expected = parseMoney(v.expected_amount)
  required('billed_amount')
  required('expected_amount')
  if (v.billed_amount.trim() !== '' && billed === null) e.billed_amount = 'Enter an amount like 1234.56'
  if (v.expected_amount.trim() !== '' && expected === null) e.expected_amount = 'Enter an amount like 1234.56'
  if (billed !== null && expected !== null && cents(expected) > cents(billed)) {
    e.expected_amount = "Expected amount can't be more than the billed amount"
  }

  // Status and follow-up.
  if (!isStatus(v.status)) e.status = v.status === '' ? 'Status is required' : `"${v.status}" is not a valid status`
  else if (OPEN_STATUSES.includes(v.status) && v.next_follow_up === '') {
    e.next_follow_up = `Next follow-up is required while the claim is ${v.status}`
  }

  return e
}

/** The request body for saving a draft. Only call this once validateDraft returns no errors. */
export function toClaimInput(v: ClaimDraftValues): ClaimInput {
  const orNull = (s: string): string | null => (s.trim() === '' ? null : s.trim())
  if (!isStatus(v.status)) throw new Error(`invalid status ${v.status}`)
  return {
    patient_ref: v.patient_ref.trim(),
    payer_name: v.payer_name.trim(),
    date_of_service: v.date_of_service,
    billed_amount: parseMoney(v.billed_amount) ?? v.billed_amount,
    expected_amount: parseMoney(v.expected_amount) ?? v.expected_amount,
    denial_date: orNull(v.denial_date),
    denial_received_date: orNull(v.denial_received_date),
    denial_reason: orNull(v.denial_reason),
    status: v.status,
    next_follow_up: orNull(v.next_follow_up),
    created_at: orNull(v.created_at),
  }
}
