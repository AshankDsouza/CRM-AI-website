/**
 * Read a hospital's claims CSV in the browser and turn each row into a draft for the review form.
 *
 * Formatting problems that have only one sensible reading are fixed here, and each fix is described in
 * plain words so the analyst can check it: MM/DD/YYYY dates, "$27,118.42" amounts, extra spaces, ALL-CAPS
 * payer names, zero-padded claim numbers, status letter case. Anything that needs a person's judgement
 * (a blank payer, a denial dated before the service) is left alone for the form to flag.
 */
import { CLAIM_STATUSES, type ClaimDraft, type ClaimDraftValues } from '../types/claims.ts'
import { CLAIM_FIELD_LABELS } from './claimValidation.ts'
import {
  FixLog,
  collapseSpaces,
  normalizeAccountId,
  normalizeClaimNumber,
  readCsv,
  titleCase,
  type CsvRow,
} from './importValues.ts'

export const CLAIM_COLUMNS = [
  'account_id',
  'claim_number',
  'patient_ref',
  'payer_name',
  'date_of_service',
  'billed_amount',
  'expected_amount',
  'denial_date',
  'denial_received_date',
  'denial_reason',
  'status',
  'next_follow_up',
  'created_at',
] as const satisfies readonly (keyof ClaimDraftValues)[]

function matchStatus(raw: string): string {
  const wanted = collapseSpaces(raw).toLowerCase()
  return CLAIM_STATUSES.find((s) => s.toLowerCase() === wanted) ?? collapseSpaces(raw)
}

/** created_at from the hospital system, e.g. '2026-09-18T12:43'. Null if unreadable. */
function parseTimestamp(raw: string): string | null {
  const m = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}(?::\d{2})?)$/.exec(raw.trim())
  return m ? `${m[1]}T${m[2]}` : null
}

function draftFromRow(line: number, row: CsvRow): ClaimDraft {
  const raw = (col: keyof ClaimDraftValues): string => row[col] ?? ''
  const fix = new FixLog(CLAIM_FIELD_LABELS)

  let payer = fix.text('payer_name', raw('payer_name'))
  if (payer !== '' && payer === payer.toUpperCase() && /[A-Z]/.test(payer)) {
    fix.add('payer_name', `"${payer}" changed to ${titleCase(payer)}`)
    payer = titleCase(payer)
  }

  const status = matchStatus(raw('status'))
  if (status !== raw('status')) fix.add('status', `"${raw('status')}" read as ${status}`)

  const createdWritten = raw('created_at').trim()
  const createdAt = parseTimestamp(createdWritten)
  if (createdWritten !== '' && createdAt === null) {
    fix.add('created_at', `couldn't read "${createdWritten}"; the time of saving will be used`)
  }

  const values: ClaimDraftValues = {
    account_id: fix.normalized('account_id', raw('account_id'), normalizeAccountId),
    claim_number: fix.normalized('claim_number', raw('claim_number'), normalizeClaimNumber),
    patient_ref: fix.text('patient_ref', raw('patient_ref')),
    payer_name: payer,
    date_of_service: fix.date('date_of_service', raw('date_of_service')),
    billed_amount: fix.money('billed_amount', raw('billed_amount')),
    expected_amount: fix.money('expected_amount', raw('expected_amount')),
    denial_date: fix.date('denial_date', raw('denial_date')),
    denial_received_date: fix.date('denial_received_date', raw('denial_received_date')),
    denial_reason: fix.text('denial_reason', raw('denial_reason')),
    status,
    next_follow_up: fix.date('next_follow_up', raw('next_follow_up')),
    created_at: createdAt ?? '',
  }
  return { line, values, fixes: fix.notes }
}

/**
 * One draft per row, in file order. A claim that appears twice is simply reviewed twice: saving the second
 * updates the claim, like any other update. Throws CsvFormatError if it isn't a claims file.
 */
export function readClaimsCsv(text: string): ClaimDraft[] {
  return readCsv(text, CLAIM_COLUMNS).map(({ line, row }) => draftFromRow(line, row))
}
