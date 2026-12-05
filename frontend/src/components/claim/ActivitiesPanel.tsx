import { useState } from 'react'
import { correctActivity, logActivity } from '../../api/claims.ts'
import type { Activity, ActivityInput } from '../../types/claims.ts'
import { todayIso } from '../../utils/format.ts'
import ActivityForm from './ActivityForm.tsx'

interface ActivitiesPanelProps {
  claimId: number
  activities: Activity[]
  onActivitySaved: (activity: Activity) => void
}

export default function ActivitiesPanel({ claimId, activities, onActivitySaved }: ActivitiesPanelProps) {
  const [editingId, setEditingId] = useState<number | null>(null)

  async function handleLog(input: ActivityInput): Promise<void> {
    onActivitySaved(await logActivity(claimId, input))
  }

  async function handleCorrect(activityId: number, input: ActivityInput): Promise<void> {
    onActivitySaved(await correctActivity(activityId, input))
    setEditingId(null)
  }

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2>
            Activities <span className="muted">({activities.length})</span>
          </h2>
          <p className="muted">Log a call, email, chat or note. You can correct entries you logged.</p>
        </div>
      </div>

      <ActivityForm
        initial={{ type: 'Call', activity_date: todayIso(), note: '' }}
        submitLabel="Log activity"
        onSubmit={handleLog}
        resetOnSuccess
      />

      {activities.length === 0 ? (
        <p className="muted">No activity logged yet.</p>
      ) : (
        <div className="table-wrap">
          <table className="data-table activities-table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Type</th>
                <th>Author</th>
                <th>Note</th>
                <th aria-label="Actions" />
              </tr>
            </thead>
            <tbody>
              {activities.map((a) =>
                editingId === a.id ? (
                  <tr key={a.id} className="editing">
                    <td colSpan={5}>
                      <ActivityForm
                        initial={{ type: a.type, activity_date: a.activity_date, note: a.note }}
                        submitLabel="Save correction"
                        onSubmit={(input) => handleCorrect(a.id, input)}
                        onCancel={() => setEditingId(null)}
                      />
                    </td>
                  </tr>
                ) : (
                  <tr key={a.id}>
                    <td>{a.activity_date}</td>
                    <td>
                      <span className={`type-tag type-${a.type.toLowerCase()}`}>{a.type}</span>
                    </td>
                    <td>{a.author}</td>
                    <td className="note-cell">
                      {a.note}
                      {a.edited_at && (
                        <span className="muted edited" title={`Corrected ${new Date(a.edited_at).toLocaleString()}`}>
                          {' '}
                          (edited)
                        </span>
                      )}
                    </td>
                    <td>
                      {a.editable && (
                        <button
                          type="button"
                          className="link-button"
                          disabled={editingId !== null}
                          onClick={() => setEditingId(a.id)}
                        >
                          Edit
                        </button>
                      )}
                    </td>
                  </tr>
                ),
              )}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
