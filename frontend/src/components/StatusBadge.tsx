import type { ClaimStatus } from '../types/claims.ts'

const STATUS_CLASS: Record<ClaimStatus, string> = {
  New: 'status-new',
  'In Review': 'status-review',
  Appealed: 'status-appealed',
  Paid: 'status-paid',
  'Denied - Final': 'status-denied',
}

export default function StatusBadge({ status }: { status: ClaimStatus }) {
  return <span className={`badge ${STATUS_CLASS[status]}`}>{status}</span>
}
