import { useRef, useState, type ChangeEvent, type ReactNode } from 'react'
import { CsvFormatError } from '../../utils/importValues.ts'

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

function readCollapsed(key: string): boolean {
  try {
    return localStorage.getItem(key) === 'true'
  } catch {
    return false
  }
}

function saveCollapsed(key: string, collapsed: boolean): void {
  try {
    localStorage.setItem(key, String(collapsed))
  } catch {
    /* storage unavailable (e.g. private mode): the toggle still works for this visit */
  }
}

export interface ImportCardProps<T> {
  /** Card title, e.g. "Import claims". */
  title: string
  /** One line under the title saying what will happen. */
  description: string
  /** 'claim' or 'payment', used in messages. */
  noun: string
  /** localStorage key remembering whether the card is collapsed. */
  collapsedKey: string
  /** Read the chosen file (and anything the review needs). Throw CsvFormatError for problems with the file. */
  prepare: (file: File) => Promise<T>
  /** The review form for a prepared file; it calls `close` with how many rows were saved. */
  renderReview: (prepared: T, fileName: string, close: (savedCount: number) => void) => ReactNode
  /** Called after rows were saved, e.g. to refresh a table. */
  onImported?: (() => void) | undefined
}

/**
 * Import a hospital's CSV file: choose it, then review it one row at a time.
 * The file is read in the browser; nothing is saved until the analyst saves each row in the review form.
 * The card can be collapsed to its title bar; the choice is remembered per browser.
 */
export default function ImportCard<T>({
  title,
  description,
  noun,
  collapsedKey,
  prepare,
  renderReview,
  onImported,
}: ImportCardProps<T>) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [collapsed, setCollapsed] = useState<boolean>(() => readCollapsed(collapsedKey))
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [reading, setReading] = useState<boolean>(false)
  const [review, setReview] = useState<{ fileName: string; prepared: T } | null>(null)
  const [lastResult, setLastResult] = useState<string>('')
  const [error, setError] = useState<string>('')

  function handleSelect(e: ChangeEvent<HTMLInputElement>): void {
    const file = e.target.files?.[0]
    e.target.value = '' // allow re-selecting the same file
    if (!file) return

    setLastResult('')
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
    setReading(true)
    setError('')
    setLastResult('')
    try {
      setReview({ fileName: selectedFile.name, prepared: await prepare(selectedFile) })
      setSelectedFile(null)
    } catch (err: unknown) {
      // Keep the file selected so the user can retry.
      const message = err instanceof CsvFormatError ? err.message : `Could not read the file`
      setError(`${selectedFile.name}: ${message}`)
    } finally {
      setReading(false)
    }
  }

  function handleReviewClosed(savedCount: number): void {
    if (review !== null) {
      setLastResult(`${review.fileName}: ${savedCount} ${noun}${savedCount === 1 ? '' : 's'} saved.`)
    }
    setReview(null)
    if (savedCount > 0) onImported?.()
  }

  function toggleCollapsed(): void {
    setCollapsed((c) => {
      saveCollapsed(collapsedKey, !c)
      return !c
    })
  }

  // While collapsed, only mention pending work so it isn't hidden silently.
  const collapsedHint: string | null = review
    ? `Reviewing ${review.fileName}`
    : reading
      ? 'Reading file…'
      : selectedFile
        ? `${selectedFile.name} selected, not yet submitted`
        : null

  return (
    <section className={`card${collapsed ? ' is-collapsed' : ''}`}>
      <div className="card-header">
        <div>
          <h2>
            <button
              type="button"
              className="disclosure"
              aria-expanded={!collapsed}
              aria-controls={`${collapsedKey}-body`}
              onClick={toggleCollapsed}
            >
              <svg className="disclosure-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
                <path
                  d="M6 3.5 10.5 8 6 12.5"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              {title}
            </button>
          </h2>
          {collapsed ? (
            collapsedHint && <p className="muted">{collapsedHint}</p>
          ) : (
            !review && (
              <p className="muted">{description}</p>
            )
          )}
        </div>
      </div>

      {!collapsed && (
        <div id={`${collapsedKey}-body`}>
          {review ? (
            renderReview(review.prepared, review.fileName, handleReviewClosed)
          ) : (
            <>
              <input ref={inputRef} type="file" accept=".csv,text/csv" hidden onChange={handleSelect} />

              <div className={`file-picker${selectedFile ? ' has-file' : ''}`}>
                {selectedFile ? (
                  <>
                    <div className="file-info">
                      <span className="file-icon" aria-hidden="true">
                        📄
                      </span>
                      <div>
                        <div className="file-name">{selectedFile.name}</div>
                        <div className="muted file-meta">{formatSize(selectedFile.size)} · ready to review</div>
                      </div>
                    </div>
                    <div className="file-actions">
                      <button
                        type="button"
                        className="secondary"
                        disabled={reading}
                        onClick={() => inputRef.current?.click()}
                      >
                        Change file
                      </button>
                      <button type="button" className="secondary" disabled={reading} onClick={clearSelection}>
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
              {lastResult && (
                <div className="success" role="status">
                  {lastResult}
                </div>
              )}

              <div className="card-footer">
                <button type="button" disabled={selectedFile === null || reading} onClick={() => void handleSubmit()}>
                  {reading ? 'Reading…' : 'Review'}
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </section>
  )
}
