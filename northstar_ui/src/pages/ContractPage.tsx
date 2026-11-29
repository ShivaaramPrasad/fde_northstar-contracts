import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import { asApiError, BackLink, ErrorNote, Loading, StatusBadge, useLoad } from '../components/common'
import { formatDate } from '../format'

export default function ContractPage() {
  const id = Number(useParams().id)
  const { user } = useAuth()
  const { data: c, error, loading } = useLoad(() => api.contract(id), [id])
  const [docError, setDocError] = useState<ApiError | null>(null)

  async function openDoc(versionId: number) {
    setDocError(null)
    try { await api.openDocument(versionId) } catch (e) { setDocError(asApiError(e)) }
  }

  if (loading && !c) return <Loading what="contract" />
  if (error || !c) return <><BackLink /><ErrorNote error={error} /></>

  return (
    <>
      <BackLink />
      <header className="page-head">
        <h1>{c.contract_code} <span className="h1-sub">{c.title}</span></h1>
        <p className="lede">{c.supplier.name}, owned by {c.owner.name}.</p>
      </header>

      <div className="two-col">
        <section aria-labelledby="terms">
          <h2 id="terms">Current terms</h2>
          <dl className="facts">
            <div><dt>Status</dt><dd>{c.status === 'ACTIVE' ? 'Active' : c.status}</dd></div>
            <div><dt>Category</dt><dd>{c.category}</dd></div>
            <div><dt>Started</dt><dd className="num">{formatDate(c.effective_date)}</dd></div>
            <div><dt>Expires</dt><dd className="num">{formatDate(c.expiry_date)}</dd></div>
            <div><dt>Notice deadline</dt>
              <dd className={`num ${c.alert === 'OVERDUE' ? 'text-overdue' : c.alert === 'DUE' ? 'text-due' : ''}`}>
                {formatDate(c.notice_deadline)}{c.alert === 'OVERDUE' && ' (passed)'}
              </dd></div>
          </dl>

          <h2>Renewal</h2>
          {c.open_renewal ? (
            <p>
              <Link to={`/renewals/${c.open_renewal.id}`} className="strong-link">{c.open_renewal.request_code}</Link>{' '}
              <StatusBadge status={c.open_renewal.status} />
            </p>
          ) : user?.role === 'PROCUREMENT' && c.status === 'ACTIVE' ? (
            <>
              <p className="muted">No renewal is open for this contract.</p>
              <Link to={`/renewals/new?contract=${c.id}`} className="btn-primary">Start renewal</Link>
            </>
          ) : (
            <p className="muted">No renewal is open for this contract.</p>
          )}
          <p className="small"><Link to={`/renewals?contract=${c.id}`}>See past renewals for {c.contract_code}</Link></p>
        </section>

        <section aria-labelledby="docs">
          <h2 id="docs">Documents</h2>
          <ul className="doc-list">
            {c.versions.map(v => (
              <li key={v.id} className={v.status === 'APPROVED' ? 'is-approved' : ''}>
                <span>
                  Version {v.version_no}
                  <small>{v.status === 'APPROVED' ? 'Approved, in force' : 'Archived'}</small>
                </span>
                <button className="btn-quiet" onClick={() => openDoc(v.id)}>Open PDF</button>
              </li>
            ))}
          </ul>
          <ErrorNote error={docError} />
          <p className="muted small">Renewals are always raised against the approved version.</p>
        </section>
      </div>
    </>
  )
}
