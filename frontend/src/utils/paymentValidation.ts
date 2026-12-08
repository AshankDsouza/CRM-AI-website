/**
 * Rules a payment must pass before an analyst can save it from the import review form.
 * A payment can only be recorded against a claim that is already in the system.
 */
import type { Claim } from '../types/claims.ts'
import type { PaymentDraftValues, PaymentInput } from '../types/payments.ts'
import { parseMoney } from './importValues.ts'

export type PaymentField = keyof PaymentDraftValues
export type PaymentErrors = Partial<Record<PaymentField, string>>

export const PAYMENT_FIELD_LABELS: Record<PaymentField, string> = {
  account_id: 'Hospital account',
  claim_number: 'Claim number',
  payment_date: 'Payment date',
  amount: 'Amount',
  reference: 'Payment reference',
}

/** Claims in the system, looked up by "ACCOUNT/CLAIM_NUMBER". */
export class ClaimIndex {
  private readonly byKey = new Map<string, Claim>()

  constructor(claims: Claim[]) {
    for (const c of claims) this.byKey.set(`${c.account_id}/${c.claim_number}`, c)
  }

  find(accountId: string, claimNumber: string): Claim | undefined {
    return this.byKey.get(`${accountId.trim()}/${claimNumber.trim()}`)
  }
}

/** `today` is YYYY-MM-DD in the analyst's time zone (see todayIso). */
export function validatePayment(v: PaymentDraftValues, today: string, claims: ClaimIndex): PaymentErrors {
  const e: PaymentErrors = {}
  const L = PAYMENT_FIELD_LABELS

  if (v.account_id.trim() === '') e.account_id = `${L.account_id} is required`
  if (v.claim_number.trim() === '') e.claim_number = `${L.claim_number} is required`
  if (v.reference.trim() === '') e.reference = `${L.reference} is required`

  // The money must be for a claim we have.
  const claim = claims.find(v.account_id, v.claim_number)
  if (claim === undefined && !e.account_id && !e.claim_number) {
    e.claim_number = `No claim ${v.claim_number.trim()} for ${v.account_id.trim()}. Try some other account or claim number.`
  }

  if (v.payment_date === '') e.payment_date = `${L.payment_date} is required`
  else if (v.payment_date > today) e.payment_date = "Payment date can't be in the future: record money when it arrives"
  else if (claim && v.payment_date < claim.date_of_service) {
    e.payment_date = `Payment date can't be before the claim's date of service (${claim.date_of_service})`
  }

  const amount = parseMoney(v.amount)
  if (v.amount.trim() === '') e.amount = `${L.amount} is required`
  else if (amount === null) e.amount = 'Enter an amount like 1234.56'
  else if (Number(amount) === 0) e.amount = 'Amount must be more than 0'

  return e
}

/** The request body for saving a draft. Only call this once validatePayment returns no errors. */
export function toPaymentInput(v: PaymentDraftValues): PaymentInput {
  return {
    account_id: v.account_id.trim(),
    claim_number: v.claim_number.trim(),
    payment_date: v.payment_date,
    amount: parseMoney(v.amount) ?? v.amount,
  }
}
