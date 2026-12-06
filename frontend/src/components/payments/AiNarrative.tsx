import { useEffect, useState } from 'react'
import { getPaymentsNarrative, regeneratePaymentsNarrative } from '../../api/payments.ts'
import type { PaymentQuery, PaymentsNarrative } from '../../types/payments.ts'
import { errorMessage } from '../../utils/format.ts'
import AiCard, { type AiCardState } from '../ai/AiCard.tsx'

interface AiNarrativeProps {
  start: string | null
  end: string | null
  accountId: string
  payer: string
  asOf: string
  /** e.g. "Nov 5 – Dec 5, 2026"; shown in the subtitle */
  rangeText: string
}

type NarrativeState =
  | { key: string; kind: 'loading' }
  | { key: string; kind: 'loaded'; narrative: PaymentsNarrative }
  | { key: string; kind: 'error'; message: string }

// Wait for the filters to settle before asking the model, so clicking through options doesn't queue requests.
const DEBOUNCE_MS = 600

const SHARED_NOTE =
  'Only these pseudonymised totals were sent: hospitals and payers appear as "Hospital A" and "Payer B", ' +
  'with no account ids, claim numbers, payment references, individual payments or calendar dates. ' +
  'The real names are filled back in on our server.'

/** AI-written narrative of the payments dashboard for the current filters. */
export default function AiNarrative({ start, end, accountId, payer, asOf, rangeText }: AiNarrativeProps) {
  const key = [start ?? '', end ?? '', accountId, payer, asOf].join('|')
  const [state, setState] = useState<NarrativeState | null>(null)

  useEffect(() => {
    let cancelled = false
    const q: PaymentQuery = { start, end, accountId, payer }
    const timer = setTimeout(() => {
      getPaymentsNarrative(q, asOf)
        .then((narrative) => {
          if (!cancelled) setState({ key, kind: 'loaded', narrative })
        })
        .catch((err: unknown) => {
          if (!cancelled) setState({ key, kind: 'error', message: errorMessage(err, 'Could not get a narrative') })
        })
    }, DEBOUNCE_MS)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [key, start, end, accountId, payer, asOf])

  async function regenerate(): Promise<void> {
    setState({ key, kind: 'loading' })
    try {
      const narrative = await regeneratePaymentsNarrative({ start, end, accountId, payer }, asOf)
      setState((s) => (s?.key === key ? { key, kind: 'loaded', narrative } : s))
    } catch (err: unknown) {
      const message = errorMessage(err, 'Could not get a narrative')
      setState((s) => (s?.key === key ? { key, kind: 'error', message } : s))
    }
  }

  const current = state?.key === key ? state : null
  const cardState: AiCardState =
    current === null || current.kind === 'loading'
      ? { kind: 'loading' }
      : current.kind === 'error'
        ? { kind: 'error', message: current.message }
        : {
            kind: 'loaded',
            text: current.narrative.narrative,
            model: current.narrative.model,
            generatedAt: current.narrative.generated_at,
            shared: current.narrative.shared_with_ai,
          }

  return (
    <AiCard
      title="AI narrative"
      subtitle={`${rangeText}: what the figures below say. Updates when you change the filters.`}
      state={cardState}
      onRegenerate={() => void regenerate()}
      sharedNote={SHARED_NOTE}
      loadingText="Writing the narrative… with a local model this can take up to a minute."
    />
  )
}
