import type { RenewalStatus, Stage, TaskStatus } from './types'

const DAY = 86_400_000
const toUtc = (iso: string) => Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10))

/** Whole days from `from` to `to` (both yyyy-mm-dd). Negative when `to` is in the past. */
export function daysBetween(from: string, to: string) {
  return Math.round((toUtc(to) - toUtc(from)) / DAY)
}

export function formatDate(iso: string | null | undefined) {
  if (!iso) return '—'
  return new Date(toUtc(iso.slice(0, 10))).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
}

export function formatDateTime(iso: string) {
  return new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
}

export function formatMoney(value: number | string | null | undefined, currency: string | null | undefined) {
  if (value === null || value === undefined || value === '') return '—'
  try {
    return new Intl.NumberFormat('en-US', { style: 'currency', currency: currency || 'USD', maximumFractionDigits: 2 }).format(Number(value))
  } catch {
    return `${currency ?? ''} ${value}`
  }
}

export function noticeText(days: number) {
  if (days < 0) return `${-days} day${days === -1 ? '' : 's'} past notice`
  if (days === 0) return 'Notice due today'
  return `${days} day${days === 1 ? '' : 's'} to notice`
}

export const STATUS_LABEL: Record<RenewalStatus, string> = {
  DRAFT: 'Draft', IN_REVIEW: 'In review', PENDING_DECISION: 'Awaiting final decision',
  RETURNED: 'Returned for changes', APPROVED: 'Approved', REJECTED: 'Rejected',
}

export const TASK_LABEL: Record<TaskStatus, string> = {
  PENDING: 'Waiting', APPROVED: 'Approved', RETURNED: 'Returned', REJECTED: 'Rejected', CANCELLED: 'Cancelled',
}

export const STAGE_LABEL: Record<Stage, string> = { FINANCE: 'Finance', LEGAL: 'Legal', FINAL: 'Final decision' }

/** Audit action codes → plain words, e.g. FINANCE_APPROVED → "Finance approved". */
export function actionLabel(action: string) {
  const map: Record<string, string> = {
    SUBMITTED: 'Submitted for review', REVISION_CREATED: 'Proposal revised', DRAFT_DISCARDED: 'Draft discarded',
  }
  if (map[action]) return map[action]
  const [stage, result] = action.split('_')
  const s = STAGE_LABEL[stage as Stage] ?? stage
  return `${s} ${(result ?? '').toLowerCase()}`.trim()
}
