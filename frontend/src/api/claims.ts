import type {
  Activity,
  ActivityInput,
  Claim,
  ClaimStatus,
  ClaimSummary,
  ClaimInput,
  Payment,
} from '../types/claims.ts'
import { api } from './client.ts'

/** Every claim, in priority order: fewest days left to appeal, then most money still owed. */
export function listClaims(): Promise<Claim[]> {
  return api<Claim[]>('/claims?limit=5000') // the API's maximum
}

/** Create or update one claim (identified by hospital account + claim number). */
export function saveClaim(accountId: string, claimNumber: string, input: ClaimInput): Promise<Claim> {
  const path = `/claims/${encodeURIComponent(accountId)}/${encodeURIComponent(claimNumber)}`
  return api<Claim>(path, { method: 'PUT', body: input })
}

export function getClaim(claimId: number): Promise<Claim> {
  return api<Claim>(`/claims/${claimId}`)
}

/** `reopenReason` is required when moving a Denied - Final claim to New. */
export function updateClaimStatus(claimId: number, status: ClaimStatus, reopenReason?: string): Promise<Claim> {
  const body = reopenReason === undefined ? { status } : { status, reopen_reason: reopenReason }
  return api<Claim>(`/claims/${claimId}/status`, { method: 'PATCH', body })
}

export function listClaimPayments(claimId: number): Promise<Payment[]> {
  return api<Payment[]>(`/claims/${claimId}/payments`)
}

export function listClaimActivities(claimId: number): Promise<Activity[]> {
  return api<Activity[]>(`/claims/${claimId}/activities`)
}

export function logActivity(claimId: number, input: ActivityInput): Promise<Activity> {
  return api<Activity>(`/claims/${claimId}/activities`, { method: 'POST', body: input })
}

export function correctActivity(activityId: number, input: ActivityInput): Promise<Activity> {
  return api<Activity>(`/activities/${activityId}`, { method: 'PATCH', body: input })
}

/** Cached AI summary, generated on the server if missing or out of date (can take a while). */
export function getClaimSummary(claimId: number): Promise<ClaimSummary> {
  return api<ClaimSummary>(`/claims/${claimId}/ai-summary`)
}

/** Always asks the model for a fresh summary. */
export function regenerateClaimSummary(claimId: number): Promise<ClaimSummary> {
  return api<ClaimSummary>(`/claims/${claimId}/ai-summary`, { method: 'POST' })
}
