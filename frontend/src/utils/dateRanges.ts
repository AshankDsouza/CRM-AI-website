import { todayIso } from './format.ts'

export const RANGE_PRESETS = ['30d', 'this-month', 'last-month', '90d', 'ytd', 'all', 'custom'] as const
export type RangePreset = (typeof RANGE_PRESETS)[number]
export const DEFAULT_RANGE: RangePreset = '30d'

export const RANGE_LABELS: Record<RangePreset, string> = {
  '30d': 'Past 30 days',
  'this-month': 'This month',
  'last-month': 'Last month',
  '90d': 'Past 90 days',
  ytd: 'Year to date',
  all: 'All time',
  custom: 'Custom range',
}

export function isRangePreset(value: string | null): value is RangePreset {
  return value !== null && (RANGE_PRESETS as readonly string[]).includes(value)
}

/** Parse YYYY-MM-DD as a local calendar date (not UTC midnight). */
export function parseIsoDate(iso: string): Date {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y ?? 1970, (m ?? 1) - 1, d ?? 1)
}

export function toIsoDate(d: Date): string {
  const pad = (n: number): string => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

function addDays(iso: string, days: number): string {
  const d = parseIsoDate(iso)
  d.setDate(d.getDate() + days)
  return toIsoDate(d)
}

export function isValidIsoDate(value: string): boolean {
  return /^\d{4}-\d{2}-\d{2}$/.test(value) && toIsoDate(parseIsoDate(value)) === value
}

export interface ResolvedRange {
  start: string | null
  end: string | null
  error: string
}

/** Turn a preset (or custom from/to) into inclusive start/end dates, relative to the user's today. */
export function resolveRange(preset: RangePreset, from: string, to: string, today: string = todayIso()): ResolvedRange {
  const d = parseIsoDate(today)
  switch (preset) {
    case '30d':
      return { start: addDays(today, -29), end: today, error: '' }
    case '90d':
      return { start: addDays(today, -89), end: today, error: '' }
    case 'this-month':
      return { start: toIsoDate(new Date(d.getFullYear(), d.getMonth(), 1)), end: today, error: '' }
    case 'last-month':
      return {
        start: toIsoDate(new Date(d.getFullYear(), d.getMonth() - 1, 1)),
        end: toIsoDate(new Date(d.getFullYear(), d.getMonth(), 0)),
        error: '',
      }
    case 'ytd':
      return { start: toIsoDate(new Date(d.getFullYear(), 0, 1)), end: today, error: '' }
    case 'all':
      return { start: null, end: null, error: '' }
    case 'custom': {
      if (!isValidIsoDate(from) || !isValidIsoDate(to)) return { start: null, end: null, error: 'Choose both a start and an end date' }
      if (from > to) return { start: null, end: null, error: 'Start date must be on or before end date' }
      return { start: from, end: to, error: '' }
    }
  }
}

const shortDate = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric' })
const fullDate = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric' })

export function formatDateRange(start: string, end: string): string {
  const s = parseIsoDate(start)
  const e = parseIsoDate(end)
  if (start === end) return fullDate.format(s)
  if (s.getFullYear() === e.getFullYear()) return `${shortDate.format(s)} – ${fullDate.format(e)}`
  return `${fullDate.format(s)} – ${fullDate.format(e)}`
}
