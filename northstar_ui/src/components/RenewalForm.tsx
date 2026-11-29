import { useState, type FormEvent } from 'react'
import type { Proposal } from '../types'

interface Props {
  initial: Proposal
  fieldErrors: Record<string, string>
  busy: boolean
  submitLabel: string
  onSave: (p: Proposal) => void
  onCancel?: () => void
  contractExpiry?: string
}

const empty = (v: string) => (v.trim() === '' ? null : v.trim())

/** The renewal proposal form, used to create a draft and to edit a draft or returned request. */
export default function RenewalForm({ initial, fieldErrors, busy, submitLabel, onSave, onCancel, contractExpiry }: Props) {
  const [start, setStart] = useState(initial.proposed_start ?? '')
  const [end, setEnd] = useState(initial.proposed_end ?? '')
  const [value, setValue] = useState(initial.proposed_value?.toString() ?? '')
  const [currency, setCurrency] = useState(initial.currency ?? 'USD')
  const [reason, setReason] = useState(initial.reason ?? '')
  const [local, setLocal] = useState<Record<string, string>>({})

  function handleSubmit(e: FormEvent) {
    e.preventDefault()
    // Quick checks for fast feedback; the server checks everything again.
    const errs: Record<string, string> = {}
    if (start && end && end <= start) errs.proposed_end = 'Must be after start.'
    if (value && Number(value) < 0) errs.proposed_value = 'Cannot be negative.'
    setLocal(errs)
    if (Object.keys(errs).length) return
    onSave({
      proposed_start: empty(start), proposed_end: empty(end),
      proposed_value: value.trim() === '' ? null : Number(value),
      currency: empty(currency)?.toUpperCase() ?? null, reason: empty(reason),
    })
  }

  const err = (f: string) => local[f] ?? fieldErrors[f]
  const field = (f: string) => ({ 'aria-invalid': Boolean(err(f)), 'aria-describedby': err(f) ? `${f}-err` : undefined })
  const msg = (f: string) => err(f) && <span className="field-error" id={`${f}-err`}>{err(f)}</span>

  return (
    <form className="proposal-form" onSubmit={handleSubmit} noValidate>
      <div className="field-row">
        <label>
          <span>New term starts</span>
          <input type="date" value={start} onChange={e => setStart(e.target.value)} {...field('proposed_start')} />
          {contractExpiry && !err('proposed_start') && <small className="muted">Current term ends {contractExpiry}</small>}
          {msg('proposed_start')}
        </label>
        <label>
          <span>New term ends</span>
          <input type="date" value={end} min={start || undefined} onChange={e => setEnd(e.target.value)} {...field('proposed_end')} />
          {msg('proposed_end')}
        </label>
      </div>
      <div className="field-row">
        <label className="grow">
          <span>Proposed contract value</span>
          <input type="number" min="0" step="0.01" inputMode="decimal" value={value}
                 onChange={e => setValue(e.target.value)} {...field('proposed_value')} />
          {msg('proposed_value')}
        </label>
        <label className="narrow">
          <span>Currency</span>
          <input value={currency} maxLength={3} onChange={e => setCurrency(e.target.value.toUpperCase())}
                 {...field('currency')} />
          {msg('currency')}
        </label>
      </div>
      <label>
        <span>Why renew</span>
        <textarea rows={4} value={reason} maxLength={2000} onChange={e => setReason(e.target.value)}
                  placeholder="What the business gets from continuing this contract, and any changes to terms."
                  {...field('reason')} />
        {msg('reason')}
      </label>
      <p className="muted small">You can save an incomplete draft. Every field is needed before you submit for review.</p>
      <div className="actions">
        <button className="btn-primary" type="submit" disabled={busy}>{busy ? 'Saving…' : submitLabel}</button>
        {onCancel && <button type="button" className="btn-quiet" onClick={onCancel} disabled={busy}>Cancel</button>}
      </div>
    </form>
  )
}
