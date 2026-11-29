import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ApiError } from '../api'
import { STATUS_LABEL } from '../format'
import type { RenewalStatus } from '../types'

/** Loads data on mount and whenever deps change; exposes reload() for after a write. */
export function useLoad<T>(load: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [loading, setLoading] = useState(true)
  const run = useCallback(load, deps)

  const reload = useCallback(async () => {
    setLoading(true)
    try {
      setData(await run())
      setError(null)
    } catch (e) {
      setError(asApiError(e))
    } finally {
      setLoading(false)
    }
  }, [run])

  useEffect(() => { reload() }, [reload])
  return { data, error, loading, reload, setData }
}

export function asApiError(e: unknown): ApiError {
  return e instanceof ApiError ? e : new ApiError(0, 'UNKNOWN', e instanceof Error ? e.message : 'Something went wrong.')
}

export function ErrorNote({ error }: { error: ApiError | null }) {
  if (!error) return null
  const hint = HINTS[error.code]
  return (
    <div className="note note-error" role="alert">
      <p>{error.message}</p>
      {hint && <p className="note-hint">{hint}</p>}
    </div>
  )
}

const HINTS: Record<string, string> = {
  STALE_VERSION: 'Someone changed this request after you opened it. The latest version is shown below.',
  STALE_REVISION: 'A newer proposal was submitted. Review the latest revision instead.',
  CONTRACT_NOT_FOUND: 'It may not exist, or it is outside the contracts you can access.',
  RENEWAL_NOT_FOUND: 'It may have been discarded, or it is outside the contracts you can access.',
  NO_ELIGIBLE_REVIEWER: 'No reviewer has access to this contract. Ask an administrator to grant access.',
  NO_CHANGES: 'Edit the proposal and save it before sending it back for review.',
}

export function StatusBadge({ status }: { status: RenewalStatus }) {
  return <span className={`badge badge-${status.toLowerCase()}`}>{STATUS_LABEL[status]}</span>
}

export function BackLink({ fallback = '/' }: { fallback?: string }) {
  const navigate = useNavigate()
  return (
    <button className="back" onClick={() => (window.history.length > 1 ? navigate(-1) : navigate(fallback))}>
      Back
    </button>
  )
}

export function Loading({ what }: { what: string }) {
  return <p className="muted" aria-live="polite">Loading {what}…</p>
}
