import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api, ApiError } from '../api'
import { asApiError, BackLink, ErrorNote, Loading, useLoad } from '../components/common'
import RenewalForm from '../components/RenewalForm'
import { formatDate } from '../format'
import type { Proposal } from '../types'

export default function NewRenewalPage() {
  const contractId = Number(useSearchParams()[0].get('contract'))
  const navigate = useNavigate()
  const { data: c, error: loadError } = useLoad(() => api.contract(contractId), [contractId])
  const [error, setError] = useState<ApiError | null>(null)
  const [busy, setBusy] = useState(false)

  async function save(p: Proposal) {
    setBusy(true)
    setError(null)
    try {
      const r = await api.createRenewal(contractId, p)
      navigate(`/renewals/${r.id}`, { replace: true, state: { flash: `Draft ${r.request_code} saved.` } })
    } catch (e) {
      setError(asApiError(e))
    } finally {
      setBusy(false)
    }
  }

  if (loadError) return <><BackLink /><ErrorNote error={loadError} /></>
  if (!c) return <Loading what="contract" />

  return (
    <>
      <BackLink />
      <header className="page-head">
        <h1>Start renewal <span className="h1-sub">{c.contract_code}, {c.supplier.name}</span></h1>
        <p className="lede">
          Notice deadline {formatDate(c.notice_deadline)}. The current term ends {formatDate(c.expiry_date)}.
          {c.approved_version && <> This renewal will reference approved version {c.approved_version.version_no}.</>}
        </p>
      </header>
      <ErrorNote error={error} />
      {error?.code === 'DUPLICATE_OPEN_REQUEST' && typeof error.extra.existing_request_id === 'number' && (
        <p><Link className="strong-link" to={`/renewals/${error.extra.existing_request_id}`}>Open the existing renewal</Link></p>
      )}
      <RenewalForm
        initial={{ proposed_start: null, proposed_end: null, proposed_value: null, currency: 'USD', reason: null }}
        fieldErrors={error?.fields ?? {}} busy={busy} submitLabel="Save draft" onSave={save}
        contractExpiry={formatDate(c.expiry_date)}
      />
    </>
  )
}
