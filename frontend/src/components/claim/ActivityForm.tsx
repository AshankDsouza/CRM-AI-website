import { useState, type FormEvent } from 'react'
import { ACTIVITY_TYPES, isActivityType, type ActivityInput } from '../../types/claims.ts'
import { errorMessage, todayIso } from '../../utils/format.ts'

const NOTE_MAX = 5000

interface ActivityFormProps {
  initial: ActivityInput
  submitLabel: string
  onSubmit: (input: ActivityInput) => Promise<void>
  onCancel?: () => void
  /** Clear the note after a successful submit (for "log new" mode). */
  resetOnSuccess?: boolean
}

export default function ActivityForm({ initial, submitLabel, onSubmit, onCancel, resetOnSuccess = false }: ActivityFormProps) {
  const [form, setForm] = useState<ActivityInput>(initial)
  const [saving, setSaving] = useState<boolean>(false)
  const [error, setError] = useState<string>('')

  async function handleSubmit(e: FormEvent<HTMLFormElement>): Promise<void> {
    e.preventDefault()
    const note = form.note.trim()
    if (!note) {
      setError('Please enter a note')
      return
    }
    if (form.activity_date > todayIso()) {
      setError('Date cannot be in the future')
      return
    }
    setSaving(true)
    setError('')
    try {
      await onSubmit({ ...form, note })
      if (resetOnSuccess) setForm({ ...initial, activity_date: todayIso() })
    } catch (err: unknown) {
      setError(errorMessage(err, 'Could not save'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="activity-form" onSubmit={(e) => void handleSubmit(e)}>
      <div className="activity-form-row">
        <label>
          Type
          <select
            value={form.type}
            disabled={saving}
            onChange={(e) => {
              const value = e.target.value
              if (isActivityType(value)) setForm((f) => ({ ...f, type: value }))
            }}
          >
            {ACTIVITY_TYPES.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </label>
        <label>
          Date
          <input
            type="date"
            value={form.activity_date}
            max={todayIso()}
            required
            disabled={saving}
            onChange={(e) => setForm((f) => ({ ...f, activity_date: e.target.value }))}
          />
        </label>
      </div>
      <label>
        Note
        <textarea
          value={form.note}
          rows={3}
          maxLength={NOTE_MAX}
          placeholder="What happened? e.g. Called payer, rep confirmed appeal received…"
          disabled={saving}
          onChange={(e) => setForm((f) => ({ ...f, note: e.target.value }))}
        />
      </label>
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      <div className="form-actions">
        {onCancel && (
          <button type="button" className="secondary" disabled={saving} onClick={onCancel}>
            Cancel
          </button>
        )}
        <button type="submit" disabled={saving}>
          {saving ? 'Saving…' : submitLabel}
        </button>
      </div>
    </form>
  )
}
