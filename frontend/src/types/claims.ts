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

export interface ImportIssue {
  line: number
  claim: string | null
  level: 'error' | 'warning'
  message: string
}

export interface ImportResult {
  total_rows: number
  created: number
  updated: number
  unchanged: number
  skipped: number
  duplicates_merged: number
  issues: ImportIssue[]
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
