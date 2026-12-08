export const CLAIM_STATUSES = ['New', 'In Review', 'Appealed', 'Paid', 'Denied - Final'] as const
export type ClaimStatus = (typeof CLAIM_STATUSES)[number]

/** ISO date string, YYYY-MM-DD */
export type IsoDate = string
/** ISO datetime string */
export type IsoDateTime = string

export interface Claim {
  id: number
  account_id: string
  claim_number: string
  patient_ref: string
  payer_name: string | null
  date_of_service: IsoDate
  billed_amount: number
  expected_amount: number
  /** expected_amount minus the payments received so far */
  outstanding: number
  denial_date: IsoDate | null
  denial_received_date: IsoDate | null
  denial_reason: string | null
  status: ClaimStatus
  next_follow_up: IsoDate | null
  created_at: IsoDateTime
  updated_at: IsoDateTime
}

/** One claim from an uploaded file, as the review form shows it. Every value is text. */
export interface ClaimDraftValues {
  account_id: string
  claim_number: string
  patient_ref: string
  payer_name: string
  date_of_service: IsoDate | ''
  billed_amount: string
  expected_amount: string
  denial_date: IsoDate | ''
  denial_received_date: IsoDate | ''
  denial_reason: string
  status: string
  next_follow_up: IsoDate | ''
  created_at: string
}

export interface ClaimDraft {
  /** Line in the uploaded file. */
  line: number
  values: ClaimDraftValues
  /** What was changed automatically, in plain words, so the analyst can check it. */
  fixes: string[]
}

/** Body of PUT /api/claims/{account_id}/{claim_number}. */
export interface ClaimInput {
  patient_ref: string
  payer_name: string
  date_of_service: IsoDate
  billed_amount: string
  expected_amount: string
  denial_date: IsoDate | null
  denial_received_date: IsoDate | null
  denial_reason: string | null
  status: ClaimStatus
  next_follow_up: IsoDate | null
  created_at: string | null
}

export const ALL_STATUSES = 'All' as const
export type StatusFilter = ClaimStatus | typeof ALL_STATUSES

export function isClaimStatus(value: string): value is ClaimStatus {
  return (CLAIM_STATUSES as readonly string[]).includes(value)
}

/** Read a status filter from the URL; anything missing or unknown falls back to `fallback`. */
export function parseStatusFilter(value: string | null, fallback: StatusFilter): StatusFilter {
  if (value === ALL_STATUSES) return ALL_STATUSES
  if (value !== null && isClaimStatus(value)) return value
  return fallback
}

export interface Payment {
  id: number
  claim_id: number
  payment_date: IsoDate
  amount: number
  reference: string
}

export const ACTIVITY_TYPES = ['Call', 'Email', 'Chat', 'Note'] as const
export type ActivityType = (typeof ACTIVITY_TYPES)[number]

export function isActivityType(value: string): value is ActivityType {
  return (ACTIVITY_TYPES as readonly string[]).includes(value)
}

export interface Activity {
  id: number
  claim_id: number
  activity_date: IsoDate
  type: ActivityType
  author: string
  note: string
  created_at: IsoDateTime
  edited_at: IsoDateTime | null
  /** True if the current user logged this entry and may correct it. */
  editable: boolean
}

export interface ActivityInput {
  type: ActivityType
  activity_date: IsoDate
  note: string
}

/** AI summary of a claim. `shared_with_ai` is exactly the de-identified data that was sent to the model. */
export interface ClaimSummary {
  claim_id: number
  summary: string
  model: string
  generated_at: IsoDateTime
  cached: boolean
  shared_with_ai: Record<string, unknown>
}
