import { useRef, useState, type ChangeEvent } from 'react'
import { Link } from 'react-router-dom'
import { importActivitiesCsv, importClaimsCsv, importPaymentsCsv } from '../api/claims.ts'
import { importAccountsCsv } from '../api/payments.ts'
import type { ImportResult } from '../types/claims.ts'

type ImportKind = 'accounts' | 'claims' | 'payments' | 'activities'

interface ImportKindConfig {
  label: string
  description: string
  upload: (file: File) => Promise<ImportResult>
}

const IMPORT_KINDS: Record<ImportKind, ImportKindConfig> = {
  accounts: {
    label: 'Hospitals (accounts)',
    description: 'Each row is a hospital (account_id, hospital_name, city, state); existing ones are updated.',
    upload: importAccountsCsv,
  },
  claims: {
    label: 'Claims',
    description: 'Each row creates a new claim, or updates it if the account + claim number already exists.',
    upload: importClaimsCsv,
  },
  payments: {
    label: 'Payments',
    description: 'Each row is a payment against an existing claim, identified by its reference. Import claims first.',
    upload: importPaymentsCsv,
  },
  activities: {
    label: 'Activities',
    description: 'Calls, emails, chats and notes against existing claims. Re-importing the same file adds nothing new.',
    upload: importActivitiesCsv,
  },
}

const KIND_ORDER: readonly ImportKind[] = ['claims', 'payments', 'activities', 'accounts']

function isImportKind(value: string): value is ImportKind {
  return (KIND_ORDER as readonly string[]).includes(value)
}

const MAX_BYTES = 5 * 1024 * 1024

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

/** Validate a chosen file locally; returns an error message or null. */
function validateFile(file: File): string | null {
  if (!file.name.toLowerCase().endsWith('.csv')) return 'Please choose a .csv file'
  if (file.size === 0) return 'The file is empty'
  if (file.size > MAX_BYTES) return 'File is larger than 5 MB'
  return null
}

/**
 * Two-step import: choosing a file only selects it (no network call).
 * The API is called only when the user clicks Submit.
 */
export default function DataImport() {
  const inputRef = useRef<HTMLInputElement>(null)
  const [kind, setKind] = useState<ImportKind>('claims')
  const [submittedKind, setSubmittedKind] = useState<ImportKind>('claims')
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [submitting, setSubmitting] = useState<boolean>(false)
  const [submittedName, setSubmittedName] = useState<string>('')
  const [result, setResult] = useState<ImportResult | null>(null)
  const [error, setError] = useState<string>('')

  function handleSelect(e: ChangeEvent<HTMLInputElement>): void {
    const file = e.target.files?.[0]
    e.target.value = '' // allow re-selecting the same file
    if (!file) return

    setResult(null)
    const problem = validateFile(file)
    if (problem !== null) {
      setSelectedFile(null)
      setError(`${file.name}: ${problem}`)
      return
    }
    setError('')
    setSelectedFile(file)
  }

  function clearSelection(): void {
    setSelectedFile(null)
    setError('')
  }

  async function handleSubmit(): Promise<void> {
    if (selectedFile === null) return
    setSubmitting(true)
    setError('')
    setResult(null)
    try {
      const res = await IMPORT_KINDS[kind].upload(selectedFile)
      setSubmittedName(selectedFile.name)
      setSubmittedKind(kind)
      setResult(res)
      setSelectedFile(null)
    } catch (err: unknown) {
      // Keep the file selected so the user can retry.
      setError(`${selectedFile.name}: ${err instanceof Error ? err.message : 'Upload failed'}`)
    } finally {
      setSubmitting(false)
    }
  }

  const errors = result?.issues.filter((i) => i.level === 'error') ?? []
  const warnings = result?.issues.filter((i) => i.level === 'warning') ?? []

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2>Import data</h2>
          <p className="muted">Choose a file type and a CSV, then click Submit. {IMPORT_KINDS[kind].description}</p>
        </div>
        <label className="filter">
          File type
          <select
            value={kind}
            disabled={submitting}
            onChange={(e) => {
              if (isImportKind(e.target.value)) setKind(e.target.value)
              setResult(null)
            }}
          >
            {KIND_ORDER.map((k) => (
              <option key={k} value={k}>
                {IMPORT_KINDS[k].label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <input ref={inputRef} type="file" accept=".csv,text/csv" hidden onChange={handleSelect} />

      <div className={`file-picker${selectedFile ? ' has-file' : ''}`}>
        {selectedFile ? (
          <>
            <div className="file-info">
              <span className="file-icon" aria-hidden="true">📄</span>
              <div>
                <div className="file-name">{selectedFile.name}</div>
                <div className="muted file-meta">{formatSize(selectedFile.size)} · ready to submit</div>
              </div>
            </div>
            <div className="file-actions">
              <button
                type="button"
                className="secondary"
                disabled={submitting}
                onClick={() => inputRef.current?.click()}
              >
                Change file
              </button>
              <button type="button" className="secondary" disabled={submitting} onClick={clearSelection}>
                Remove
              </button>
            </div>
          </>
        ) : (
          <>
            <span className="muted">No file selected</span>
            <button type="button" className="secondary" onClick={() => inputRef.current?.click()}>
              Choose CSV file
            </button>
          </>
        )}
      </div>

      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}

      <div className="card-footer">
        <button type="button" disabled={selectedFile === null || submitting} onClick={() => void handleSubmit()}>
          {submitting ? 'Submitting…' : 'Submit'}
        </button>
      </div>

      {result && (
        <div className="import-result" aria-live="polite">
          <p>
            <strong>{submittedName}</strong> ({IMPORT_KINDS[submittedKind].label.toLowerCase()}):{' '}
            {result.total_rows} rows processed.{' '}
            <Link to="/claims">View claims →</Link>
          </p>
          <ul className="stats">
            <li className="stat created">
              <span>{result.created}</span>created
            </li>
            <li className="stat updated">
              <span>{result.updated}</span>updated
            </li>
            <li className="stat">
              <span>{result.unchanged}</span>unchanged
            </li>
            <li className="stat skipped">
              <span>{result.skipped}</span>skipped
            </li>
            <li className="stat">
              <span>{result.duplicates_merged}</span>duplicates merged
            </li>
          </ul>

          {errors.length > 0 && <IssueList title={`Errors: rows not imported (${errors.length})`} issues={errors} />}
          {warnings.length > 0 && (
            <IssueList title={`Warnings: imported, please review (${warnings.length})`} issues={warnings} />
          )}
        </div>
      )}
    </section>
  )
}

interface IssueListProps {
  title: string
  issues: ImportResult['issues']
}

function IssueList({ title, issues }: IssueListProps) {
  return (
    <details className="issues" open>
      <summary>{title}</summary>
      <table>
        <thead>
          <tr>
            <th>Line</th>
            <th>Claim</th>
            <th>Message</th>
          </tr>
        </thead>
        <tbody>
          {issues.map((i, idx) => (
            <tr key={`${i.line}-${idx}`} className={i.level}>
              <td>{i.line}</td>
              <td>{i.claim ?? '—'}</td>
              <td>{i.message}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  )
}
