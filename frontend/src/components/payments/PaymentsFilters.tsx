import type { PaymentFilterOptions } from '../../types/payments.ts'
import { RANGE_LABELS, RANGE_PRESETS, isRangePreset, type RangePreset } from '../../utils/dateRanges.ts'

export interface FilterValues {
  range: RangePreset
  from: string
  to: string
  hospital: string
  payer: string
}

interface PaymentsFiltersProps {
  values: FilterValues
  options: PaymentFilterOptions | null
  rangeError: string
  onChange: (patch: Partial<FilterValues>) => void
  onReset: () => void
  canReset: boolean
}

/** Filters for the payments table; the table and its totals follow them. */
export default function PaymentsFilters({ values, options, rangeError, onChange, onReset, canReset }: PaymentsFiltersProps) {
  return (
    <div className="table-filters" role="search" aria-label="Payment filters">
      <label className="filter">
        Time range
        <select
          value={values.range}
          onChange={(e) => {
            if (isRangePreset(e.target.value)) onChange({ range: e.target.value })
          }}
        >
          {RANGE_PRESETS.map((p) => (
            <option key={p} value={p}>
              {RANGE_LABELS[p]}
            </option>
          ))}
        </select>
      </label>

      {values.range === 'custom' && (
        <>
          <label className="filter">
            From
            <input type="date" value={values.from} max={values.to || undefined} onChange={(e) => onChange({ from: e.target.value })} />
          </label>
          <label className="filter">
            To
            <input type="date" value={values.to} min={values.from || undefined} onChange={(e) => onChange({ to: e.target.value })} />
          </label>
        </>
      )}

      <label className="filter">
        Hospital
        <select value={values.hospital} onChange={(e) => onChange({ hospital: e.target.value })}>
          <option value="">All hospitals</option>
          {options?.hospitals.map((h) => (
            <option key={h.account_id} value={h.account_id}>
              {h.hospital_name ? `${h.hospital_name} (${h.account_id})` : h.account_id}
            </option>
          ))}
        </select>
      </label>

      <label className="filter">
        Payer
        <select value={values.payer} onChange={(e) => onChange({ payer: e.target.value })}>
          <option value="">All payers</option>
          {options?.payers.map((p) => (
            <option key={p} value={p}>
              {p}
            </option>
          ))}
        </select>
      </label>

      {canReset && (
        <button type="button" className="link-button" onClick={onReset}>
          Reset filters
        </button>
      )}

      {rangeError && (
        <span className="filter-error" role="alert">
          {rangeError}
        </span>
      )}
    </div>
  )
}
