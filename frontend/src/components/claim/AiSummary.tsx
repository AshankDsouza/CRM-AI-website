import { useEffect, useState } from 'react'
import { getClaimSummary, regenerateClaimSummary } from '../../api/claims.ts'
import type { ClaimSummary } from '../../types/claims.ts'
import { errorMessage } from '../../utils/format.ts'
import AiCard, { type AiCardState } from '../ai/AiCard.tsx'

interface AiSummaryProps {
  claimId: number
  /** Bumped by the page whenever the claim, its payments or activities change. */
  dataVersion: number
}

type SummaryState =
  | { claimId: number; kind: 'loading' }
  | { claimId: number; kind: 'loaded'; summary: ClaimSummary; version: number }
  | { claimId: number; kind: 'error'; message: string }

const SHARED_NOTE =
  'Only this de-identified data was sent: no patient, claim number, hospital, payment references or calendar ' +
  'dates, and no free text (no denial reason or activity notes, just how many activities there are). ' +
  '[PAYER] is filled back in on our server.'

/** AI-written summary of the claim. The server sends the model only de-identified, structured data (no free text). */
export default function AiSummary({ claimId, dataVersion }: AiSummaryProps) {
  const [state, setState] = useState<SummaryState | null>(null)
  // Load once on open. Later data changes show a "regenerate" hint instead of silently calling the model again.
  const [mountVersion] = useState<number>(dataVersion)

  useEffect(() => {
    let cancelled = false
    getClaimSummary(claimId)
      .then((summary) => {
        if (!cancelled) setState({ claimId, kind: 'loaded', summary, version: mountVersion })
      })
      .catch((err: unknown) => {
        if (!cancelled) setState({ claimId, kind: 'error', message: errorMessage(err, 'Could not get a summary') })
      })
    return () => {
      cancelled = true
    }
  }, [claimId, mountVersion])

  async function regenerate(): Promise<void> {
    setState({ claimId, kind: 'loading' })
    try {
      const summary = await regenerateClaimSummary(claimId)
      setState({ claimId, kind: 'loaded', summary, version: dataVersion })
    } catch (err: unknown) {
      setState({ claimId, kind: 'error', message: errorMessage(err, 'Could not get a summary') })
    }
  }

  const current = state !== null && state.claimId === claimId ? state : null
  const cardState: AiCardState =
    current === null || current.kind === 'loading'
      ? { kind: 'loading' }
      : current.kind === 'error'
        ? { kind: 'error', message: current.message }
        : {
            kind: 'loaded',
            text: current.summary.summary,
            model: current.summary.model,
            generatedAt: current.summary.generated_at,
            shared: current.summary.shared_with_ai,
          }
  const stale = current?.kind === 'loaded' && current.version !== dataVersion

  return (
    <AiCard
      title="AI summary"
      subtitle="Written from this claim's status, amounts, deadline and payments. Notes are not shared with the AI. Check before acting."
      state={cardState}
      onRegenerate={() => void regenerate()}
      sharedNote={SHARED_NOTE}
      loadingText="Writing summary… with a local model this can take up to a minute."
      notice={
        stale && (
          <p className="ai-stale" role="status">
            This claim has changed since the summary was written. Regenerate to include the latest updates.
          </p>
        )
      }
    />
  )
}
