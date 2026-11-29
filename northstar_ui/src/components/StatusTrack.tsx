import type { Renewal } from '../types'

const STEPS = ['Draft', 'Finance and Legal review', 'Final decision', 'Approved']

/** Where the request is in the approval sequence. */
export default function StatusTrack({ renewal }: { renewal: Renewal }) {
  const s = renewal.status
  const rejectedAt = renewal.tasks.find(t => t.status === 'REJECTED')?.stage === 'FINAL' ? 2 : 1
  const current = { DRAFT: 0, RETURNED: 0, IN_REVIEW: 1, PENDING_DECISION: 2, APPROVED: 3, REJECTED: rejectedAt }[s]

  return (
    <ol className="track" aria-label="Approval progress">
      {STEPS.map((label, i) => {
        let state = i < current ? 'done' : i === current ? 'current' : 'todo'
        let text = label
        if (s === 'APPROVED' && i === 3) state = 'done'
        if (s === 'REJECTED' && i === current) { state = 'stopped'; text = `${label}: rejected` }
        if (s === 'REJECTED' && i > current) state = 'skipped'
        if (s === 'RETURNED' && i === 0) text = 'Returned for changes'
        return (
          <li key={label} className={`track-step is-${state}`} aria-current={state === 'current' ? 'step' : undefined}>
            <span className="track-dot" aria-hidden="true" />
            <span className="track-label">{text}</span>
          </li>
        )
      })}
    </ol>
  )
}
