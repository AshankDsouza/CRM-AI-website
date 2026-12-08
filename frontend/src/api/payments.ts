import type {
  Payment,
  PaymentFilterOptions,
  PaymentInput,
  PaymentQuery,
  PaymentRow,
  PaymentsNarrative,
  PaymentsSummary,
} from '../types/payments.ts'
import { api } from './client.ts'

function toParams(q: PaymentQuery): URLSearchParams {
  const params = new URLSearchParams()
  if (q.start) params.set('start', q.start)
  if (q.end) params.set('end', q.end)
  if (q.accountId) params.set('account_id', q.accountId)
  if (q.payer) params.set('payer', q.payer)
  return params
}

export function getPaymentsSummary(q: PaymentQuery, asOf: string): Promise<PaymentsSummary> {
  const params = toParams(q)
  params.set('as_of', asOf)
  return api<PaymentsSummary>(`/payments/summary?${params.toString()}`)
}

export function listPayments(q: PaymentQuery): Promise<PaymentRow[]> {
  const qs = toParams(q).toString()
  return api<PaymentRow[]>(qs ? `/payments?${qs}` : '/payments')
}

export function getPaymentFilterOptions(): Promise<PaymentFilterOptions> {
  return api<PaymentFilterOptions>('/payments/filter-options')
}

/** AI-written narrative of the dashboard for these filters (cached on the server; can take a while). */
export function getPaymentsNarrative(q: PaymentQuery, asOf: string): Promise<PaymentsNarrative> {
  const params = toParams(q)
  params.set('as_of', asOf)
  return api<PaymentsNarrative>(`/payments/ai-narrative?${params.toString()}`)
}

/** Always asks the model for a fresh narrative. */
export function regeneratePaymentsNarrative(q: PaymentQuery, asOf: string): Promise<PaymentsNarrative> {
  const params = toParams(q)
  params.set('as_of', asOf)
  return api<PaymentsNarrative>(`/payments/ai-narrative?${params.toString()}`, { method: 'POST' })
}

/** Create or update one payment, identified by the payer's reference (e.g. PMT-243161). */
export function savePayment(reference: string, input: PaymentInput): Promise<Payment> {
  return api<Payment>(`/payments/${encodeURIComponent(reference)}`, { method: 'PUT', body: input })
}
