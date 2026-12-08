/**
 * Read a payer payments CSV in the browser and turn each row into a draft for the review form.
 * Format problems with one sensible reading are fixed (and described): MM/DD/YYYY dates, "$3,200.00"
 * amounts, zero-padded claim numbers, references like " pmt-243161". Everything else is for the form to flag.
 */
import type { PaymentDraft, PaymentDraftValues } from '../types/payments.ts'
import { FixLog, normalizeAccountId, normalizeClaimNumber, readCsv, type CsvRow } from './importValues.ts'
import { PAYMENT_FIELD_LABELS } from './paymentValidation.ts'

export const PAYMENT_COLUMNS = ['account_id', 'claim_number', 'payment_date', 'amount', 'reference'] as const satisfies readonly (keyof PaymentDraftValues)[]

/** The payer's payment id: ' pmt-243161' -> 'PMT-243161'. */
export const normalizeReference = (raw: string): string => raw.replace(/\s+/g, '').toUpperCase()

function draftFromRow(line: number, row: CsvRow): PaymentDraft {
  const raw = (col: keyof PaymentDraftValues): string => row[col] ?? ''
  const fix = new FixLog(PAYMENT_FIELD_LABELS)
  const values: PaymentDraftValues = {
    account_id: fix.normalized('account_id', raw('account_id'), normalizeAccountId),
    claim_number: fix.normalized('claim_number', raw('claim_number'), normalizeClaimNumber),
    payment_date: fix.date('payment_date', raw('payment_date')),
    amount: fix.money('amount', raw('amount')),
    reference: fix.normalized('reference', raw('reference'), normalizeReference),
  }
  return { line, values, fixes: fix.notes }
}

/**
 * One draft per row, in file order. A payment that appears twice (same reference) is simply reviewed
 * twice: saving the second updates the payment. Throws CsvFormatError if it isn't a payments file.
 */
export function readPaymentsCsv(text: string): PaymentDraft[] {
  return readCsv(text, PAYMENT_COLUMNS).map(({ line, row }) => draftFromRow(line, row))
}
