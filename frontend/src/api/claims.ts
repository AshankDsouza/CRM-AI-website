import type {
  Activity,
  ActivityInput,
  Claim,
  ClaimStatus,
  ClaimSummary,
  ImportResult,
  Payment,
} from '../types/claims.ts'
import { api } from './client.ts'

/** Every claim, in priority order: fewest days left to appeal, then most money still owed. */
export function listClaims(): Promise<Claim[]> {
  return api<Claim[]>('/claims')
}

export function importClaimsCsv(file: File): Promise<ImportResult> {
  return uploadCsv('/claims/import', file)
}

function uploadCsv(path: string, file: File): Promise<ImportResult> {
  const form = new FormData()
  form.append('file', file)
  return api<ImportResult>(path, { method: 'PUT', body: form })
}

export function getClaim(claimId: number): Promise<Claim> {
  return api<Claim>(`/claims/${claimId}`)
}

export function updateClaimStatus(claimId: number, status: ClaimStatus): Promise<Claim> {
  return api<Claim>(`/claims/${claimId}/status`, { method: 'PATCH', body: { status } })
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
