/**
 * Reading values from hospital CSV files, shared by the claims and payments imports.
 * Each parser either returns the one sensible reading of a value or null, so the review form can mark it.
 */
import Papa from 'papaparse'

/** The file can't be read at all (empty, or a required column missing). */
export class CsvFormatError extends Error {}

export type CsvRow = Record<string, string | undefined>

const pad = (n: number): string => String(n).padStart(2, '0')

/** Dates before this are "no value" placeholders some systems write (01/01/1900, 1999-01-01). */
export const PLACEHOLDER_BEFORE = '2000-01-01'

/** 'YYYY-MM-DD' or 'MM/DD/YYYY' -> 'YYYY-MM-DD'. Null if it isn't a real calendar date in either format. */
export function parseDate(raw: string): string | null {
  const s = raw.trim()
  const iso = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s)
  const us = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(s)
  let y: number, m: number, d: number
  if (iso) [y, m, d] = [Number(iso[1]), Number(iso[2]), Number(iso[3])]
  else if (us) [y, m, d] = [Number(us[3]), Number(us[1]), Number(us[2])]
  else return null
  const date = new Date(Date.UTC(y, m - 1, d))
  // Rejects dates that don't exist, e.g. 02/30/2026 (Date would roll it over to March 2).
  if (date.getUTCFullYear() !== y || date.getUTCMonth() !== m - 1 || date.getUTCDate() !== d) return null
  return `${y}-${pad(m)}-${pad(d)}`
}

/**
 * '$27,118.42' / '27118.4' / ' 1,840 ' -> '27118.42' / '27118.40' / '1840.00'.
 * Null if it isn't a non-negative amount with at most 2 decimal places.
 */
export function parseMoney(raw: string): string | null {
  const s = raw.trim().replace(/^\$\s*/, '').replace(/,/g, '')
  const m = /^(\d+)(?:\.(\d{1,2}))?$/.exec(s)
  if (!m) return null
  const whole = m[1]!.replace(/^0+(?=\d)/, '')
  return `${whole}.${(m[2] ?? '').padEnd(2, '0')}`
}

export const cents = (money: string): number => Math.round(Number(money) * 100)

/** 'h01 ' -> 'H01'. */
export const normalizeAccountId = (raw: string): string => raw.trim().toUpperCase()

/** '  001895285' -> '1895285', '437517a' -> '437517A'. */
export function normalizeClaimNumber(raw: string): string {
  const s = raw.replace(/\s+/g, '').toUpperCase()
  return s === '' ? '' : s.replace(/^0+/, '') || '0'
}

export const collapseSpaces = (raw: string): string => raw.trim().replace(/\s+/g, ' ')

/** 'BLUEBONNET EMPLOYEE HEALTH' -> 'Bluebonnet Employee Health'. */
export const titleCase = (s: string): string => s.toLowerCase().replace(/\b[a-z]/g, (c) => c.toUpperCase())

/**
 * Parse CSV text into rows keyed by lower-cased column name, each with the file line it starts on
 * (line 1 is the header, as in a spreadsheet). Throws CsvFormatError if a required column is missing.
 */
export function readCsv(text: string, required: readonly string[]): { line: number; row: CsvRow }[] {
  const parsed = Papa.parse<CsvRow>(text, {
    header: true,
    skipEmptyLines: 'greedy', // also skips lines that are only commas/spaces
    transformHeader: (h) => h.trim().toLowerCase(),
  })
  const headers = parsed.meta.fields ?? []
  if (headers.length === 0) throw new CsvFormatError('The file is empty')
  const missing = required.filter((c) => !headers.includes(c))
  if (missing.length > 0) throw new CsvFormatError(`Missing required column(s): ${missing.join(', ')}`)
  if (parsed.data.length === 0) throw new CsvFormatError('The file has no rows in it')

  const lines = rowLineNumbers(text, parsed.data.length)
  return parsed.data.map((row, i) => ({ line: lines[i] ?? i + 2, row }))
}

/** The file line each data row starts on (accounts for blank lines and quoted values spanning lines). */
function rowLineNumbers(text: string, expected: number): number[] {
  const out: number[] = []
  let line = 1
  let inQuotes = false
  let rowHasContent = false
  let rowStart = 1
  for (let i = 0; i <= text.length; i++) {
    const ch = text[i]
    if (ch === '"') inQuotes = !inQuotes
    const endOfRow = i === text.length || (!inQuotes && ch === '\n')
    if (endOfRow) {
      if (rowHasContent && rowStart > 1) out.push(rowStart)
      if (ch === '\n') line++
      rowStart = line
      rowHasContent = false
    } else {
      if (ch === '\n') line++
      if (ch !== '\r' && ch !== ',' && ch !== ' ' && ch !== '\t') rowHasContent = true
    }
  }
  return out.length === expected ? out : []
}

/**
 * Collects plain-words notes about what was fixed automatically, e.g.
 * 'Billed amount: "$27,118.42" read as 27118.42', so the analyst can check each one.
 */
export class FixLog<F extends string> {
  readonly notes: string[] = []
  private readonly labels: Record<F, string>
  constructor(labels: Record<F, string>) {
    this.labels = labels
  }

  add(field: F, message: string): void {
    this.notes.push(`${this.labels[field]}: ${message}`)
  }

  /** A date column: fixes the format, clears placeholders, blanks what can't be read (with a note). */
  date(field: F, raw: string): string {
    const written = raw.trim()
    if (written === '') return ''
    const parsed = parseDate(written)
    if (parsed === null) {
      this.add(field, `couldn't read "${written}" as a date; please enter it`)
      return ''
    }
    if (parsed < PLACEHOLDER_BEFORE) {
      this.add(field, `"${written}" looks like a placeholder, not a real date; it was cleared`)
      return ''
    }
    if (parsed !== written) this.add(field, `"${written}" read as ${parsed}`)
    return parsed
  }

  /** A money column: removes $ and thousands separators; left as written if it isn't an amount. */
  money(field: F, raw: string): string {
    const written = raw.trim()
    const parsed = parseMoney(written)
    if (parsed === null) return written
    if (parsed !== written) this.add(field, `"${written}" read as ${parsed}`)
    return parsed
  }

  /** Free text: trims and collapses runs of spaces. */
  text(field: F, raw: string): string {
    const cleaned = collapseSpaces(raw)
    if (cleaned !== '' && cleaned !== raw) this.add(field, 'extra spaces removed')
    return cleaned
  }

  /** Any value with a normalizer, e.g. account ids and claim numbers. */
  normalized(field: F, raw: string, normalize: (s: string) => string): string {
    const value = normalize(raw)
    if (value !== raw && value !== raw.trim()) this.add(field, `"${raw}" read as ${value}`)
    else if (value !== raw && value === raw.trim() && value !== '') this.add(field, 'extra spaces removed')
    return value
  }
}
