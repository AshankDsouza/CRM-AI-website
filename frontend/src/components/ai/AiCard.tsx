import type { ReactNode } from 'react'

export type AiCardState =
  | { kind: 'loading' }
  | { kind: 'error'; message: string }
  | {
      kind: 'loaded'
      text: string
      /** null when no model was needed (e.g. nothing to describe) */
      model: string | null
      generatedAt: string
      /** Exactly what was sent to the model; null if nothing was sent. */
      shared: Record<string, unknown> | null
    }

interface AiCardProps {
  title: string
  subtitle: ReactNode
  state: AiCardState
  onRegenerate: () => void
  /** Explains what was (and was not) sent to the model. */
  sharedNote: string
  /** Optional banner above the text, e.g. "data changed since this was written". */
  notice?: ReactNode
  loadingText?: string
}

const NEXT_STEP = /^next step:\s*/i

function formatGeneratedAt(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

/** Shared presentation for AI-written text: loading skeleton, error + retry, text, provenance. */
export default function AiCard({
  title,
  subtitle,
  state,
  onRegenerate,
  sharedNote,
  notice,
  loadingText = 'Writing… with a local model this can take up to a minute.',
}: AiCardProps) {
  const busy = state.kind === 'loading'
  const canRegenerate = !(state.kind === 'loaded' && state.model === null)

  return (
    <section className="card ai-summary" aria-busy={busy}>
      <div className="card-header">
        <div>
          <h2>
            {title} <span className="ai-badge">AI-generated</span>
          </h2>
          <p className="muted">{subtitle}</p>
        </div>
        {canRegenerate && (
          <button type="button" className="secondary" disabled={busy} onClick={onRegenerate}>
            {busy ? 'Writing…' : 'Regenerate'}
          </button>
        )}
      </div>

      {state.kind === 'loading' && (
        <div className="ai-loading" role="status">
          <div className="skeleton-line" />
          <div className="skeleton-line" />
          <div className="skeleton-line short" />
          <p className="muted">{loadingText}</p>
        </div>
      )}

      {state.kind === 'error' && (
        <div className="error ai-error" role="alert">
          <span>{state.message}</span>
          <button type="button" className="secondary" onClick={onRegenerate}>
            Try again
          </button>
        </div>
      )}

      {state.kind === 'loaded' && (
        <>
          {notice}
          <div className="ai-summary-text">
            {state.text.split('\n').map((line, i) =>
              NEXT_STEP.test(line) ? (
                <p key={i} className="ai-next-step">
                  <strong>Next step:</strong> {line.replace(NEXT_STEP, '')}
                </p>
              ) : (
                <p key={i}>{line}</p>
              ),
            )}
          </div>
          {state.model !== null && (
            <p className="muted ai-meta">
              {state.model} · {formatGeneratedAt(state.generatedAt)}
            </p>
          )}
          {state.shared !== null && (
            <details className="ai-shared">
              <summary>What was shared with the AI</summary>
              <p className="muted">{sharedNote}</p>
              <pre>{JSON.stringify(state.shared, null, 2)}</pre>
            </details>
          )}
        </>
      )}
    </section>
  )
}
