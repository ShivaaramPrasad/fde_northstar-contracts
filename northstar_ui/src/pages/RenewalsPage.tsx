import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { ErrorNote, Loading, StatusBadge, useLoad } from '../components/common'
import { formatDateTime, STATUS_LABEL } from '../format'
import type { RenewalStatus } from '../types'

const STATUSES = Object.keys(STATUS_LABEL) as RenewalStatus[]

export default function RenewalsPage() {
  const [params, setParams] = useSearchParams()
  const status = (params.get('status') ?? '') as RenewalStatus | ''
  const contractId = Number(params.get('contract')) || undefined
  const { data, error, loading } = useLoad(() => api.renewals({ status, contract_id: contractId }), [status, contractId])

  function setStatus(s: string) {
    const next = new URLSearchParams(params)
    if (s) next.set('status', s); else next.delete('status')
    setParams(next)
  }

  return (
    <>
      <header className="page-head">
        <h1>All renewals</h1>
        <p className="lede">Every renewal request on contracts you can access{contractId ? ', for one contract' : ''}.</p>
      </header>
      <div className="toolbar">
        <label className="select">
          <span>Status</span>
          <select value={status} onChange={e => setStatus(e.target.value)}>
            <option value="">Any status</option>
            {STATUSES.map(s => <option key={s} value={s}>{STATUS_LABEL[s]}</option>)}
          </select>
        </label>
        {contractId && <Link to="/renewals" className="btn-quiet">Show all contracts</Link>}
      </div>
      <ErrorNote error={error} />
      {loading && !data && <Loading what="renewals" />}
      {data && data.length === 0 && (
        <div className="empty">
          <p>No renewals {status ? `with status "${STATUS_LABEL[status]}"` : 'yet'}.</p>
          <p className="muted">Procurement starts a renewal from a contract that is due.</p>
        </div>
      )}
      {data && data.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Request</th><th>Contract</th><th>Status</th><th>Raised by</th><th>Last change</th></tr></thead>
            <tbody>
              {data.map(r => (
                <tr key={r.id}>
                  <td><Link to={`/renewals/${r.id}`} className="strong-link">{r.request_code}</Link>
                    <div className="muted small">Revision {r.current_revision}</div></td>
                  <td>{r.contract_code}<div className="muted small">{r.supplier_name}</div></td>
                  <td><StatusBadge status={r.status} /></td>
                  <td>{r.created_by}</td>
                  <td className="num">{formatDateTime(r.updated_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
