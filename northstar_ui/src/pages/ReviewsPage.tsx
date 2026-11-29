import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { ErrorNote, Loading, useLoad } from '../components/common'
import { formatDate, formatMoney, STAGE_LABEL } from '../format'
import type { TaskStatus } from '../types'

const TABS: { status: TaskStatus; label: string }[] = [
  { status: 'PENDING', label: 'Waiting for you' },
  { status: 'APPROVED', label: 'Approved' },
  { status: 'RETURNED', label: 'Returned' },
  { status: 'REJECTED', label: 'Rejected' },
]

export default function ReviewsPage() {
  const { user } = useAuth()
  const [tab, setTab] = useState<TaskStatus>('PENDING')
  const { data, error, loading } = useLoad(() => api.myReviews(tab), [tab])

  return (
    <>
      <header className="page-head">
        <h1>My reviews</h1>
        <p className="lede">
          {tab === 'PENDING' && data
            ? data.length === 0 ? 'Nothing is waiting for you.' : `${data.length} renewal${data.length === 1 ? ' needs' : 's need'} your decision, oldest first.`
            : `Renewals you have ${tab.toLowerCase()}.`}
        </p>
      </header>
      <div className="tabs" role="tablist" aria-label="Review status">
        {TABS.map(t => (
          <button key={t.status} role="tab" aria-selected={tab === t.status} onClick={() => setTab(t.status)}>{t.label}</button>
        ))}
      </div>
      <ErrorNote error={error} />
      {loading && !data && <Loading what="reviews" />}
      {data && data.length === 0 && tab === 'PENDING' && (
        <div className="empty"><p>You're up to date.</p>
          <p className="muted">New {user?.role === 'APPROVER' ? 'final decisions appear after Finance and Legal both approve' : 'reviews appear when Procurement submits a renewal'}.</p></div>
      )}
      {data && data.length > 0 && (
        <ul className="review-list">
          {data.map(t => (
            <li key={t.task_id}>
              <Link to={`/renewals/${t.request_id}`} className="review-item">
                <span className="review-main">
                  <strong>{t.request_code}</strong> {t.contract_code}, {t.supplier_name}
                </span>
                <span className="review-meta num">
                  {formatDate(t.proposed_start)} to {formatDate(t.proposed_end)}, {formatMoney(t.proposed_value, t.currency)}
                </span>
                <span className="review-stage">{STAGE_LABEL[t.stage]} review, revision {t.revision_no}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
