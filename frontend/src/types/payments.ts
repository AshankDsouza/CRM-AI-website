import type { IsoDate } from './claims.ts'

export interface PaymentRow {
  id: number
  payment_date: IsoDate
  amount: number
  reference: string
  claim_id: number
  claim_number: string
  account_id: string
  hospital_name: string | null
  payer_name: string | null
}

export interface Total {
  total: number
  count: number
}

export interface PeriodTotal extends Total {
  start: IsoDate
  end: IsoDate
}

export interface HospitalTotal extends Total {
  account_id: string
  hospital_name: string | null
}

export interface PayerTotal extends Total {
  payer_name: string | null
}

export interface PaymentsSummary {
  start: IsoDate | null
  end: IsoDate | null
  range: Total
  this_month: PeriodTotal
  last_month: PeriodTotal
  granularity: 'week' | 'month'
  over_time: PeriodTotal[]
  by_hospital: HospitalTotal[]
  by_payer: PayerTotal[]
}

export interface HospitalOption {
  account_id: string
  hospital_name: string | null
}

export interface PaymentFilterOptions {
  hospitals: HospitalOption[]
  payers: string[]
}

/** Resolved filters sent to the API. Empty string = not filtered. */
export interface PaymentQuery {
  start: IsoDate | null
  end: IsoDate | null
  accountId: string
  payer: string
}

/** AI narrative of the dashboard. `shared_with_ai` is exactly what the model was given (null if not called). */
export interface PaymentsNarrative {
  narrative: string
  model: string | null
  generated_at: string
  cached: boolean
  shared_with_ai: Record<string, unknown> | null
}

/** One payment from an uploaded file, as the review form shows it. Every value is text. */
export interface PaymentDraftValues {
  account_id: string
  claim_number: string
  payment_date: IsoDate | ''
  amount: string
  reference: string
}

export interface PaymentDraft {
  /** Line in the uploaded file. */
  line: number
  values: PaymentDraftValues
  /** What was changed automatically, in plain words. */
  fixes: string[]
}

/** Body of PUT /api/payments/{reference}. */
export interface PaymentInput {
  account_id: string
  claim_number: string
  payment_date: IsoDate
  amount: string
}

/** A saved payment, as PUT /api/payments/{reference} returns it. */
export interface Payment {
  id: number
  claim_id: number
  payment_date: IsoDate
  amount: number
  reference: string
}
