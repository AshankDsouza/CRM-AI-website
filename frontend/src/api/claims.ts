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

/** Claims in priority order (oldest denial_date first). Omit `status` for all statuses. */
export function listClaims(status?: ClaimStatus): Promise<Claim[]> {
  const params = new URLSearchParams()
  if (status !== undefined) params.set('status', status)
  const qs = params.toString()
  return api<Claim[]>(qs ? `/claims?${qs}` : '/claims')
}

export function importClaimsCsv(file: File): Promise<ImportResult> {
  return uploadCsv('/claims/import', file)
}

function uploadCsv(path: string, file: File): Promise<ImportResult> {
  const form = new FormData()
  form.append('file', file)
  return api<ImportResult>(path, { method: 'PUT', body: form })
}

export function importPaymentsCsv(file: File): Promise<ImportResult> {
  return uploadCsv('/payments/import', file)
}

export function importActivitiesCsv(file: File): Promise<ImportResult> {
  return uploadCsv('/activities/import', file)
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
