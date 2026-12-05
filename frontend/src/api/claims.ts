import type { Claim, ClaimStatus, ImportResult } from '../types/claims.ts'
import { api } from './client.ts'

/** Claims in priority order (oldest denial_date first). Omit `status` for all statuses. */
export function listClaims(status?: ClaimStatus): Promise<Claim[]> {
  const params = new URLSearchParams()
  if (status !== undefined) params.set('status', status)
  const qs = params.toString()
  return api<Claim[]>(qs ? `/claims?${qs}` : '/claims')
}

export function importClaimsCsv(file: File): Promise<ImportResult> {
  const form = new FormData()
  form.append('file', file)
  return api<ImportResult>('/claims/import', { method: 'PUT', body: form })
}
