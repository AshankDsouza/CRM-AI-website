import { listClaims } from '../../api/claims.ts'
import { readClaimsCsv } from '../../utils/claimCsv.ts'
import ClaimReviewForm from './ClaimReviewForm.tsx'
import ImportCard from './ImportCard.tsx'

/** Read the file, and which claims already exist (only used to label each one "new" or "will update"). */
async function prepare(file: File) {
  const drafts = readClaimsCsv(await file.text())
  const existing = await listClaims().catch(() => [])
  return { drafts, existingKeys: new Set(existing.map((c) => `${c.account_id}/${c.claim_number}`)) }
}

export default function ClaimImport({ onImported }: { onImported?: () => void }) {
  return (
    <ImportCard
      title="Import claims"
      description="Choose a claims CSV, then click Review. You will check each claim one at a time; nothing is saved until you save it. Claims that already exist (same account and claim number) are updated."
      noun="claim"
      collapsedKey="crm.dataImport.collapsed"
      prepare={prepare}
      renderReview={(p, fileName, close) => (
        <ClaimReviewForm fileName={fileName} drafts={p.drafts} existingKeys={p.existingKeys} onClose={close} />
      )}
      onImported={onImported}
    />
  )
}
