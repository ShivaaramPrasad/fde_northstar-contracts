import { useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { api, ApiError } from '../api'
import { REVIEWER_ROLES, useAuth } from '../auth'
import { asApiError, BackLink, ErrorNote, Loading, StatusBadge, useLoad } from '../components/common'
import DecisionPanel from '../components/DecisionPanel'
import RenewalForm from '../components/RenewalForm'
import StatusTrack from '../components/StatusTrack'
import { actionLabel, formatDate, formatDateTime, formatMoney, STAGE_LABEL, TASK_LABEL } from '../format'
import type { Proposal } from '../types'

export default function RenewalPage() {
  const id = Number(useParams().id)
  const { user } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const isReviewer = !!user && REVIEWER_ROLES.includes(user.role)

  const renewal = useLoad(() => api.renewal(id), [id])
  const history = useLoad(() => api.history(id), [id])
  const myTask = useLoad(async () => {
    if (!isReviewer) return null
    const tasks = await api.myReviews('PENDING')
    return tasks.find(t => t.request_id === id) ?? null
  }, [id, isReviewer])

  const [editing, setEditing] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)
  const [flash, setFlash] = useState<string | null>((location.state as { flash?: string } | null)?.flash ?? null)

  const r = renewal.data
  if (renewal.error) return <><BackLink /><ErrorNote error={renewal.error} /></>
  if (!r) return <Loading what="renewal" />

  const isCreator = user?.id === r.created_by.id
  const editable = isCreator && (r.status === 'DRAFT' || r.status === 'RETURNED')
  const rev = r.revision
  const frozen = !!rev?.submitted_at
  const lastReturn = [...(history.data?.events ?? [])].reverse().find(e => e.action.endsWith('_RETURNED'))

  async function refresh() {
    await Promise.all([renewal.reload(), history.reload(), myTask.reload()])
  }

  async function run(work: () => Promise<unknown>, done: string) {
    setBusy(true)
    setError(null)
    setFlash(null)
    try {
      await work()
      setFlash(done)
      setEditing(false)
      await refresh()
    } catch (e) {
      const err = asApiError(e)
      setError(err)
      if (err.code === 'STALE_VERSION' || err.status === 409) await refresh()
    } finally {
      setBusy(false)
    }
  }

  const save = (p: Proposal) => run(() => api.updateRenewal(r.id, p, r.row_version),
    frozen ? 'Changes saved as a new revision. Submit it when you are ready.' : 'Draft saved.')
  const submit = () => run(() => api.submitRenewal(r.id, r.row_version), 'Submitted for review. Finance and Legal have been asked to review it.')

  async function discard() {
    if (!window.confirm(`Discard draft ${r!.request_code}? This cannot be undone.`)) return
    setBusy(true)
    try {
      await api.discardRenewal(r!.id)
      navigate('/renewals', { replace: true })
    } catch (e) {
      setError(asApiError(e))
      setBusy(false)
    }
  }

  return (
    <>
      <BackLink />
      <header className="page-head">
        <h1>{r.request_code} <span className="h1-sub">Renewal of <Link to={`/contracts/${r.contract_id}`}>{r.contract_code}</Link></span></h1>
        <p className="lede">
          <StatusBadge status={r.status} /> Raised by {r.created_by.name}. Revision {r.current_revision}.
        </p>
      </header>

      <StatusTrack renewal={r} />

      {flash && <div className="note note-ok" role="status"><p>{flash}</p></div>}
      <ErrorNote error={error} />

      {r.status === 'RETURNED' && lastReturn && (
        <div className="note note-warn">
          <p><strong>{lastReturn.actor}</strong> returned this request{lastReturn.remarks ? `: "${lastReturn.remarks}"` : '.'}</p>
          {isCreator && frozen && <p className="note-hint">Edit the proposal, then submit it again.</p>}
        </div>
      )}

      <div className="two-col">
        <section aria-labelledby="proposal">
          <div className="section-head">
            <h2 id="proposal">Proposal</h2>
            {editable && !editing && <button className="btn-quiet" onClick={() => setEditing(true)}>Edit proposal</button>}
          </div>
          {editing && rev ? (
            <RenewalForm initial={rev} fieldErrors={error?.fields ?? {}} busy={busy}
                         submitLabel={frozen ? 'Save as new revision' : 'Save draft'} onSave={save}
                         onCancel={() => { setEditing(false); setError(null) }} />
          ) : rev && (
            <dl className="facts">
              <div><dt>New term</dt><dd className="num">{formatDate(rev.proposed_start)} to {formatDate(rev.proposed_end)}</dd></div>
              <div><dt>Value</dt><dd className="num">{formatMoney(rev.proposed_value, rev.currency)}</dd></div>
              <div><dt>Why renew</dt><dd>{rev.reason || <span className="muted">Not given yet</span>}</dd></div>
              <div><dt>Submitted</dt><dd>{rev.submitted_at ? formatDateTime(rev.submitted_at) : <span className="muted">Not yet</span>}</dd></div>
            </dl>
          )}
          {editable && !editing && (
            <div className="actions">
              <button className="btn-primary" onClick={submit} disabled={busy || frozen}
                      title={frozen ? 'Edit the proposal before submitting again' : undefined}>
                {busy ? 'Working…' : r.status === 'RETURNED' ? 'Submit again for review' : 'Submit for review'}
              </button>
              {r.status === 'DRAFT' && <button className="btn-danger-quiet" onClick={discard} disabled={busy}>Discard draft</button>}
            </div>
          )}

          {myTask.data && !editing && (
            <DecisionPanel task={myTask.data} renewal={r} onDecided={() => refresh()} />
          )}
        </section>

        <section aria-labelledby="reviews">
          <h2 id="reviews">Reviews for revision {r.current_revision}</h2>
          {r.tasks.length === 0 ? (
            <p className="muted">Reviewers are assigned when the request is submitted.</p>
          ) : (
            <ul className="task-list">
              {r.tasks.map(t => (
                <li key={t.id} className={`task is-${t.status.toLowerCase()}`}>
                  <span className="task-stage">{STAGE_LABEL[t.stage]}</span>
                  <span>{t.assignee}</span>
                  <span className="task-status">{TASK_LABEL[t.status]}</span>
                  {t.decision_reason && <q>{t.decision_reason}</q>}
                </li>
              ))}
            </ul>
          )}

          <h2>History</h2>
          {history.data && history.data.events.length > 0 ? (
            <ol className="timeline">
              {history.data.events.map((e, i) => (
                <li key={i}>
                  <time dateTime={e.at}>{formatDateTime(e.at)}</time>
                  <p><strong>{actionLabel(e.action)}</strong> by {e.actor}
                    {e.revision_no && <span className="muted"> (revision {e.revision_no})</span>}</p>
                  {e.remarks && <q>{e.remarks}</q>}
                </li>
              ))}
            </ol>
          ) : (
            <p className="muted">Nothing recorded yet. History starts when the request is submitted.</p>
          )}
        </section>
      </div>
    </>
  )
}
