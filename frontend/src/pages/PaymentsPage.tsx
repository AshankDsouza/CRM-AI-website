import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { getPaymentFilterOptions, getPaymentsSummary, listPayments } from '../api/payments.ts'
import PaymentImport from '../components/import/PaymentImport.tsx'
import AiNarrative from '../components/payments/AiNarrative.tsx'
import PaymentsFilters, { type FilterValues } from '../components/payments/PaymentsFilters.tsx'
import PaymentsTable from '../components/payments/PaymentsTable.tsx'
import type { PaymentFilterOptions, PaymentQuery, PaymentRow, PaymentsSummary } from '../types/payments.ts'
import { DEFAULT_RANGE, RANGE_LABELS, formatDateRange, isRangePreset, resolveRange } from '../utils/dateRanges.ts'
import { errorMessage, todayIso } from '../utils/format.ts'

interface Loaded {
  key: string
  summary: PaymentsSummary
  payments: PaymentRow[]
}

export default function PaymentsPage() {
  // Filters live in the URL so refresh, back/forward and shared links keep them.
  const [params, setParams] = useSearchParams()
  const rangeParam = params.get('range')
  const values: FilterValues = {
    range: isRangePreset(rangeParam) ? rangeParam : DEFAULT_RANGE,
    from: params.get('from') ?? '',
    to: params.get('to') ?? '',
    hospital: params.get('hospital') ?? '',
    payer: params.get('payer') ?? '',
  }

  const today = todayIso()
  const resolved = resolveRange(values.range, values.from, values.to, today)
  const { start, end } = resolved
  const { hospital, payer } = values
  // Bumped after an import so the dashboard reloads with the new payments.
  const [version, setVersion] = useState<number>(0)
  const queryKey = [start ?? '', end ?? '', hospital, payer, today, version].join('|')

  const [options, setOptions] = useState<PaymentFilterOptions | null>(null)
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [loadError, setLoadError] = useState<{ key: string; message: string } | null>(null)

  useEffect(() => {
    let cancelled = false
    getPaymentFilterOptions()
      .then((o) => {
        if (!cancelled) setOptions(o)
      })
      .catch(() => {
        /* filters still work with an empty list; the main load reports errors */
      })
    return () => {
      cancelled = true
    }
  }, [])

  const rangeInvalid = resolved.error !== ''
  useEffect(() => {
    if (rangeInvalid) return
    let cancelled = false
    const q: PaymentQuery = { start, end, accountId: hospital, payer }
    Promise.all([getPaymentsSummary(q, today), listPayments(q)])
      .then(([summary, payments]) => {
        if (!cancelled) {
          setLoaded({ key: queryKey, summary, payments })
          setLoadError(null)
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) setLoadError({ key: queryKey, message: errorMessage(err, 'Failed to load payments') })
      })
    return () => {
      cancelled = true
    }
  }, [queryKey, start, end, hospital, payer, today, rangeInvalid])

  function updateFilters(patch: Partial<FilterValues>): void {
    const next = { ...values, ...patch }
    if (patch.range === 'custom' && !next.from && !next.to && resolved.start && resolved.end) {
      // Seed the custom range with whatever was showing.
      next.from = resolved.start
      next.to = resolved.end
    }
    const out: Record<string, string> = {}
    if (next.range !== DEFAULT_RANGE) out.range = next.range
    if (next.range === 'custom') {
      if (next.from) out.from = next.from
      if (next.to) out.to = next.to
    }
    if (next.hospital) out.hospital = next.hospital
    if (next.payer) out.payer = next.payer
    setParams(out, { replace: true })
  }

  const canReset = values.range !== DEFAULT_RANGE || values.hospital !== '' || values.payer !== ''
  const loading = !rangeInvalid && loaded?.key !== queryKey && loadError?.key !== queryKey
  const summary = loaded?.summary ?? null

  const rangeText =
    resolved.start && resolved.end ? formatDateRange(resolved.start, resolved.end) : RANGE_LABELS[values.range]

  return (
    <>
      <h1>Payments</h1>
      <PaymentImport onImported={() => setVersion((v) => v + 1)} />
      {!rangeInvalid && (
        <AiNarrative start={start} end={end} accountId={hospital} payer={payer} asOf={today} rangeText={rangeText} />
      )}
      <PaymentsTable
        payments={loaded?.payments ?? []}
        summary={summary}
        rangeText={rangeText}
        loading={loading}
        error={loadError?.key === queryKey ? loadError.message : ''}
        filters={
          <PaymentsFilters
            values={values}
            options={options}
            rangeError={resolved.error}
            onChange={updateFilters}
            onReset={() => setParams({}, { replace: true })}
            canReset={canReset}
          />
        }
      />
    </>
  )
}
