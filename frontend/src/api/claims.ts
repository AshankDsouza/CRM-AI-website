import type { Claim, ImportResult } from '../types/claims.ts'
import { api } from './client.ts'

export function listClaims(): Promise<Claim[]> {
  return api<Claim[]>('/claims')
}

export function importClaimsCsv(file: File): Promise<ImportResult> {
  const form = new FormData()
  form.append('file', file)
  return api<ImportResult>('/claims/import', { method: 'PUT', body: form })
}
