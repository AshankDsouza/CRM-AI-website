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
export const DEFAULT_STATUS_FILTER: StatusFilter = 'New'

export function isClaimStatus(value: string): value is ClaimStatus {
  return (CLAIM_STATUSES as readonly string[]).includes(value)
}

export function parseStatusFilter(value: string | null): StatusFilter {
  if (value === ALL_STATUSES) return ALL_STATUSES
  if (value !== null && isClaimStatus(value)) return value
  return DEFAULT_STATUS_FILTER
}
