import { listClaims } from '../../api/claims.ts'
import { listPayments } from '../../api/payments.ts'
import { readPaymentsCsv } from '../../utils/paymentCsv.ts'
import { ClaimIndex } from '../../utils/paymentValidation.ts'
import ImportCard from './ImportCard.tsx'
import PaymentReviewForm from './PaymentReviewForm.tsx'

/** Read the file, plus the claims payments can attach to and the payments already recorded. */
async function prepare(file: File) {
  const drafts = readPaymentsCsv(await file.text())
  // Claims are needed to check each payment (fails loudly); existing payments only label "new"/"update".
  const [claims, existing] = await Promise.all([
    listClaims(),
    listPayments({ start: null, end: null, accountId: '', payer: '' }).catch(() => []),
  ])
  return { drafts, claims: new ClaimIndex(claims), existingReferences: new Set(existing.map((p) => p.reference)) }
}

export default function PaymentImport({ onImported }: { onImported?: () => void }) {
  return (
    <ImportCard
      title="Import payments"
      description="Choose a payments CSV, then click Review. You will check each payment one at a time; nothing is saved until you save it. Each payment must belong to a claim already in the system. A payment whose reference already exists is updated."
      noun="payment"
      collapsedKey="crm.paymentImport.collapsed"
      prepare={prepare}
      renderReview={(p, fileName, close) => (
        <PaymentReviewForm
          fileName={fileName}
          drafts={p.drafts}
          claims={p.claims}
          existingReferences={p.existingReferences}
          onClose={close}
        />
      )}
      onImported={onImported}
    />
  )
}
