import { useState, type FormEvent } from 'react'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import { errorMessage } from '../../utils/format.ts'

const REASON_MAX = 1000 // matches the API (REOPEN_REASON_MAX)

interface ReopenReasonDialogProps {
  open: boolean
  /** Saves the reopening; a rejected promise keeps the dialog open and shows the error. */
  onSubmit: (reason: string) => Promise<void>
  onCancel: () => void
}

/** Asks why a Denied - Final claim is being reopened (moved to New). The reason must not be blank. */
export default function ReopenReasonDialog({ open, onSubmit, onCancel }: ReopenReasonDialogProps) {
  const [reason, setReason] = useState<string>('')
  const [saving, setSaving] = useState<boolean>(false)
  const [error, setError] = useState<string>('')

  function close(): void {
    if (saving) return
    setReason('')
    setError('')
    onCancel()
  }

  async function handleSubmit(e: FormEvent<HTMLFormElement>): Promise<void> {
    e.preventDefault()
    const trimmed = reason.trim()
    if (!trimmed) {
      setError('Please enter a reason')
      return
    }
    setSaving(true)
    setError('')
    try {
      await onSubmit(trimmed)
      setReason('')
    } catch (err: unknown) {
      setError(errorMessage(err, 'Could not reopen the claim'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Dialog open={open} onClose={close} fullWidth maxWidth="sm" aria-labelledby="reopen-reason-title">
      <form onSubmit={(e) => void handleSubmit(e)}>
        <DialogTitle id="reopen-reason-title">Enter reason for reopening claim case</DialogTitle>
        <DialogContent>
          <div className="activity-form">
            {error && (
              <div className="error" role="alert">
                {error}
              </div>
            )}
            <label>
              Reason
              <textarea
                value={reason}
                rows={4}
                maxLength={REASON_MAX}
                autoFocus
                required
                disabled={saving}
                onChange={(e) => {
                  setReason(e.target.value)
                  setError('')
                }}
              />
            </label>
          </div>
        </DialogContent>
        <DialogActions>
          <button type="button" className="link-button" disabled={saving} onClick={close}>
            Cancel
          </button>
          <button type="submit" disabled={saving || !reason.trim()}>
            {saving ? 'Reopening…' : 'Reopen claim'}
          </button>
        </DialogActions>
      </form>
    </Dialog>
  )
}
