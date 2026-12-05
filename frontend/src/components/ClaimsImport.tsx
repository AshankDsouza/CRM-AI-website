import { useRef, useState, type ChangeEvent } from 'react'
import { importClaimsCsv } from '../api/claims.ts'
import type { ImportResult } from '../types/claims.ts'

const MAX_BYTES = 5 * 1024 * 1024

interface ClaimsImportProps {
  onImported: () => void
}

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
export default function ClaimsImport({ onImported }: ClaimsImportProps) {
  const inputRef = useRef<HTMLInputElement>(null)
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
      const res = await importClaimsCsv(selectedFile)
      setSubmittedName(selectedFile.name)
      setResult(res)
      setSelectedFile(null)
      onImported()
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
          <h2>Import claims</h2>
          <p className="muted">
            Choose a CSV, then click Submit. Each row creates a new claim, or updates it if the account + claim
            number already exists.
          </p>
        </div>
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
            <strong>{submittedName}</strong>: {result.total_rows} rows processed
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
