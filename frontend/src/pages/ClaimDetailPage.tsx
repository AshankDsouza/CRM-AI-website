import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { ApiError } from '../api/client.ts'
import { getClaim, listClaimActivities, listClaimPayments } from '../api/claims.ts'
import ActivitiesPanel from '../components/claim/ActivitiesPanel.tsx'
import AiSummary from '../components/claim/AiSummary.tsx'
import ClaimHeader from '../components/claim/ClaimHeader.tsx'
import PaymentsTable from '../components/claim/PaymentsTable.tsx'
import type { Activity, Claim, Payment } from '../types/claims.ts'
import { errorMessage } from '../utils/format.ts'

interface ClaimData {
  claimId: number
  claim: Claim
  payments: Payment[]
  activities: Activity[]
}

type LoadState =
  | { claimId: number; kind: 'loaded'; data: ClaimData; version: number }
  | { claimId: number; kind: 'error'; message: string; notFound: boolean }

/** Newest first: by activity_date, then by id (most recently logged). */
function sortActivities(list: Activity[]): Activity[] {
  return [...list].sort((a, b) =>
    a.activity_date === b.activity_date ? b.id - a.id : a.activity_date < b.activity_date ? 1 : -1,
  )
}

function backLinkSearch(state: unknown): string {
  if (typeof state === 'object' && state !== null && 'listSearch' in state && typeof state.listSearch === 'string') {
    return state.listSearch
  }
  return ''
}

export default function ClaimDetailPage() {
  const params = useParams()
  const location = useLocation()
  const claimId = Number(params.claimId)
  const validId = Number.isInteger(claimId) && claimId > 0
  const [state, setState] = useState<LoadState | null>(null)

  useEffect(() => {
    if (!validId) return
    let cancelled = false
    Promise.all([getClaim(claimId), listClaimPayments(claimId), listClaimActivities(claimId)])
      .then(([claim, payments, activities]) => {
        if (!cancelled)
          setState({ claimId, kind: 'loaded', data: { claimId, claim, payments, activities }, version: 0 })
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setState({
            claimId,
            kind: 'error',
            message: errorMessage(err, 'Failed to load claim'),
            notFound: err instanceof ApiError && err.status === 404,
          })
        }
      })
    return () => {
      cancelled = true
    }
  }, [claimId, validId])

  const backTo = `/claims${backLinkSearch(location.state)}`
  const back = (
    <Link to={backTo} className="back-link">
      ← Back to claims
    </Link>
  )

  if (!validId || (state?.claimId === claimId && state.kind === 'error' && state.notFound)) {
    return (
      <>
        {back}
        <h1>Claim not found</h1>
        <p className="muted">This claim does not exist or was removed.</p>
      </>
    )
  }
  if (state === null || state.claimId !== claimId) {
    return (
      <>
        {back}
        <p className="muted">Loading claim…</p>
      </>
    )
  }
  if (state.kind === 'error') {
    return (
      <>
        {back}
        <div className="error" role="alert">
          {state.message}
        </div>
      </>
    )
  }

  const { data, version } = state
  const update = (patch: Partial<ClaimData>): void =>
    setState({ claimId, kind: 'loaded', data: { ...data, ...patch }, version: version + 1 })

  function handleActivitySaved(saved: Activity): void {
    const others = data.activities.filter((a) => a.id !== saved.id)
    update({ activities: sortActivities([...others, saved]) })
  }

  return (
    <>
      {back}
      <ClaimHeader
        key={data.claim.id}
        claim={data.claim}
        payments={data.payments}
        onClaimUpdated={(claim) => update({ claim })}
      />
      <AiSummary key={data.claim.id} claimId={data.claim.id} dataVersion={version} />
      <div className="claim-grid">
        <PaymentsTable payments={data.payments} />
        <ActivitiesPanel claimId={claimId} activities={data.activities} onActivitySaved={handleActivitySaved} />
      </div>
    </>
  )
}
