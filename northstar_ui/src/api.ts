// Thin fetch client. The JWT lives only in memory (design: never in localStorage), so a page refresh signs you out.
import type {
  ContractDetail, ContractList, DashboardSummary, DecisionResult, History, LoginResponse, Proposal,
  Renewal, RenewalListItem, RenewalStatus, ReviewItem, User,
} from './types'

const BASE = '/api/v1'

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string,
              public fields: Record<string, string> = {}, public extra: Record<string, unknown> = {}) {
    super(message)
  }
}

let token: string | null = null
let onUnauthorized: (() => void) | null = null

export function setToken(t: string | null) { token = t }
export function setUnauthorizedHandler(fn: () => void) { onUnauthorized = fn }

async function send(method: string, path: string, body?: unknown): Promise<Response> {
  const headers: Record<string, string> = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`
  let res: Response
  try {
    res = await fetch(BASE + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
  } catch {
    throw new ApiError(0, 'NETWORK', 'Cannot reach the Northstar API. Check that uvicorn is running on port 8000.')
  }
  if (!res.ok) {
    const data = await res.json().catch(() => null)
    const d = data?.detail ?? {}
    const { code, message, errors, ...extra } = typeof d === 'object' ? d : { message: String(d) }
    if (res.status === 401 && path !== '/auth/login') onUnauthorized?.()
    throw new ApiError(res.status, code ?? 'ERROR', message ?? res.statusText, errors ?? {}, extra)
  }
  return res
}

async function json<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await send(method, path, body)
  return res.status === 204 ? (undefined as T) : res.json()
}

function qs(params: Record<string, string | number | boolean | null | undefined>) {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== null && v !== undefined && v !== '') p.set(k, String(v))
  const s = p.toString()
  return s ? `?${s}` : ''
}

export const api = {
  login: (email: string, password: string) => json<LoginResponse>('POST', '/auth/login', { email, password }),
  me: () => json<User>('GET', '/auth/me'),

  dashboard: (windowDays: number) => json<DashboardSummary>('GET', `/dashboard/summary${qs({ window_days: windowDays })}`),
  contracts: (p: { due_within?: number | null; search?: string; page?: number }) =>
    json<ContractList>('GET', `/contracts${qs({ ...p, include_overdue: true })}`),
  contract: (id: number) => json<ContractDetail>('GET', `/contracts/${id}`),

  /** Fetches the PDF with the token and opens it in a new tab (a plain link could not send the header). */
  openDocument: async (versionId: number) => {
    const win = window.open('', '_blank')
    try {
      const blob = await (await send('GET', `/documents/${versionId}/content`)).blob()
      const url = URL.createObjectURL(blob)
      if (win) win.location.href = url
      setTimeout(() => URL.revokeObjectURL(url), 60_000)
    } catch (e) {
      win?.close()
      throw e
    }
  },

  renewals: (p: { status?: RenewalStatus | ''; contract_id?: number }) =>
    json<RenewalListItem[]>('GET', `/renewals${qs(p)}`),
  renewal: (id: number) => json<Renewal>('GET', `/renewals/${id}`),
  createRenewal: (contractId: number, p: Proposal) =>
    json<Renewal>('POST', '/renewals', { contract_id: contractId, ...p }),
  updateRenewal: (id: number, p: Proposal, expectedRowVersion: number) =>
    json<Renewal>('PUT', `/renewals/${id}`, { ...p, expected_row_version: expectedRowVersion }),
  discardRenewal: (id: number) => json<void>('DELETE', `/renewals/${id}`),
  submitRenewal: (id: number, expectedRowVersion: number) =>
    json<Renewal>('POST', `/renewals/${id}/submit`, { expected_row_version: expectedRowVersion }),
  history: (id: number) => json<History>('GET', `/renewals/${id}/history`),

  myReviews: (status: string | null) => json<ReviewItem[]>('GET', `/reviews/my${qs({ status: status ?? undefined })}`),
  decide: (taskId: number, body: { action: 'APPROVE' | 'RETURN' | 'REJECT'; remarks?: string;
                                   expected_revision: number; expected_row_version: number; idempotency_key: string }) =>
    json<DecisionResult>('POST', `/reviews/${taskId}/decision`, body),
}
