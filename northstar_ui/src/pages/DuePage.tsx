import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { ErrorNote, Loading, StatusBadge, useLoad } from '../components/common'
import Runway from '../components/Runway'
import { daysBetween, formatDate, noticeText } from '../format'

const WINDOWS = [30, 60, 90]

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`

export default function DuePage() {
  const [windowDays, setWindowDays] = useState(30)
  const [search, setSearch] = useState('')
  const summary = useLoad(() => api.dashboard(windowDays), [windowDays])
  const list = useLoad(() => api.contracts({ due_within: windowDays, search: search.trim() }), [windowDays, search])

  const s = summary.data
  return (
    <>
      <header className="page-head">
        <h1>Due for renewal</h1>
        {s && (
          <p className="lede">
            {plural(s.due_within_window, 'contract reaches', 'contracts reach')} its notice deadline in the next {windowDays} days.{' '}
            {s.overdue_notice > 0 && <><span className="text-overdue">{plural(s.overdue_notice, 'contract is', 'contracts are')} already past notice.</span>{' '}</>}
            {plural(s.awaiting_decision, 'renewal is', 'renewals are')} with reviewers.
          </p>
        )}
        <ErrorNote error={summary.error} />
      </header>

      <div className="toolbar">
        <div className="segmented" role="group" aria-label="Look ahead">
          {WINDOWS.map(w => (
            <button key={w} aria-pressed={w === windowDays} onClick={() => setWindowDays(w)}>{w} days</button>
          ))}
        </div>
        <label className="search">
          <span className="visually-hidden">Search contracts</span>
          <input type="search" placeholder="Search code, title or supplier" value={search}
                 onChange={e => setSearch(e.target.value)} />
        </label>
      </div>

      {list.data && list.data.items.length > 0 && (
        <Runway asOf={list.data.as_of} windowDays={windowDays} items={list.data.items} />
      )}

      <ErrorNote error={list.error} />
      {list.loading && !list.data && <Loading what="contracts" />}
      {list.data && list.data.items.length === 0 && (
        <div className="empty">
          <p>{search ? `No contracts match "${search}".` : `No contracts reach their notice deadline in the next ${windowDays} days.`}</p>
          <p className="muted">{search ? 'Clear the search to see everything that is due.' : 'Try a longer look-ahead.'}</p>
        </div>
      )}
      {list.data && list.data.items.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Contract</th><th>Supplier</th><th>Notice deadline</th><th>Expires</th><th>Renewal</th><th><span className="visually-hidden">Action</span></th></tr>
            </thead>
            <tbody>
              {list.data.items.map(c => {
                const days = daysBetween(list.data!.as_of, c.notice_deadline)
                return (
                  <tr key={c.id}>
                    <td><Link to={`/contracts/${c.id}`} className="strong-link">{c.contract_code}</Link><div className="muted small">{c.title}</div></td>
                    <td>{c.supplier_name}</td>
                    <td className="num">
                      {formatDate(c.notice_deadline)}
                      <div className={`small ${days < 0 ? 'text-overdue' : 'text-due'}`}>{noticeText(days)}</div>
                    </td>
                    <td className="num">{formatDate(c.expiry_date)}</td>
                    <td>{c.open_renewal_status ? <StatusBadge status={c.open_renewal_status} /> : <span className="muted">Not started</span>}</td>
                    <td className="cell-action">
                      {c.open_renewal_status
                        ? <Link to={`/contracts/${c.id}`} className="btn-secondary btn-small">Open</Link>
                        : <Link to={`/renewals/new?contract=${c.id}`} className="btn-primary btn-small">Start renewal</Link>}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
