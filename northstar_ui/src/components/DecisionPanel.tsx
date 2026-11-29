import { useState } from 'react'
import { api, ApiError } from '../api'
import { STAGE_LABEL } from '../format'
import type { DecisionResult, Renewal, ReviewItem } from '../types'
import { asApiError, ErrorNote } from './common'

type Action = 'APPROVE' | 'RETURN' | 'REJECT'
const DONE: Record<Action, string> = { APPROVE: 'Approved', RETURN: 'Returned for changes', REJECT: 'Rejected' }

/** Approve / return / reject for the signed-in reviewer's pending task on this request. */
export default function DecisionPanel({ task, renewal, onDecided }: {
  task: ReviewItem; renewal: Renewal; onDecided: (r: DecisionResult) => void
}) {
  const [remarks, setRemarks] = useState('')
  const [busy, setBusy] = useState<Action | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [done, setDone] = useState<string | null>(null)
  // One key per decision attempt: a retry after a network failure cannot record the decision twice.
  const [idempotencyKey, setIdempotencyKey] = useState(() => crypto.randomUUID())

  async function decide(action: Action) {
    if (action !== 'APPROVE' && !remarks.trim()) {
      setError(new ApiError(422, 'VALIDATION_ERROR', 'Add remarks so the requester knows what to change.'))
      return
    }
    setBusy(action)
    setError(null)
    try {
      const result = await api.decide(task.task_id, {
        action, remarks: remarks.trim() || undefined, expected_revision: renewal.current_revision,
        expected_row_version: renewal.row_version, idempotency_key: idempotencyKey,
      })
      setDone(`${DONE[action]}.` + (result.next_task ? ` ${result.next_task.assignee} now has the final decision.` : ''))
      setIdempotencyKey(crypto.randomUUID())
      onDecided(result)
    } catch (e) {
      setError(asApiError(e))
    } finally {
      setBusy(null)
    }
  }

  if (done) return <div className="note note-ok" role="status"><p>{done}</p></div>

  return (
    <section className="decision" aria-labelledby="decision-title">
      <h2 id="decision-title">Your {STAGE_LABEL[task.stage].toLowerCase()} review</h2>
      <p className="muted">You are reviewing revision {renewal.current_revision} of {renewal.request_code}.</p>
      <label>
        <span>Remarks <small className="muted">(needed to return or reject)</small></span>
        <textarea rows={3} value={remarks} onChange={e => setRemarks(e.target.value)} maxLength={2000} />
      </label>
      <ErrorNote error={error} />
      <div className="actions">
        <button className="btn-primary" disabled={!!busy} onClick={() => decide('APPROVE')}>
          {busy === 'APPROVE' ? 'Approving…' : 'Approve'}
        </button>
        <button className="btn-secondary" disabled={!!busy} onClick={() => decide('RETURN')}>
          {busy === 'RETURN' ? 'Returning…' : 'Return for changes'}
        </button>
        <button className="btn-danger" disabled={!!busy} onClick={() => decide('REJECT')}>
          {busy === 'REJECT' ? 'Rejecting…' : 'Reject'}
        </button>
      </div>
    </section>
  )
}
