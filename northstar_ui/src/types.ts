export type Role = 'PROCUREMENT' | 'FINANCE' | 'LEGAL' | 'APPROVER' | 'ADMIN'
export type RenewalStatus = 'DRAFT' | 'IN_REVIEW' | 'PENDING_DECISION' | 'RETURNED' | 'APPROVED' | 'REJECTED'
export type TaskStatus = 'PENDING' | 'APPROVED' | 'RETURNED' | 'REJECTED' | 'CANCELLED'
export type Stage = 'FINANCE' | 'LEGAL' | 'FINAL'

export interface User { id: number; email?: string; full_name: string; role: Role }

export interface LoginResponse { access_token: string; token_type: string; expires_in: number; user: User }

export interface DashboardSummary {
  as_of: string; window_days: number
  due_within_window: number; overdue_notice: number; awaiting_decision: number
}

export interface ContractListItem {
  id: number; contract_code: string; title: string; supplier_name: string; owner_name: string
  notice_deadline: string; expiry_date: string; alert: 'DUE' | 'OVERDUE' | null
  open_renewal_status: RenewalStatus | null
}

export interface ContractList {
  as_of: string; window_days: number | null; total: number; page: number; size: number; items: ContractListItem[]
}

export interface VersionRef { id: number; version_no: number; status: 'APPROVED' | 'ARCHIVED'; file_name?: string }

export interface ContractDetail {
  id: number; contract_code: string; title: string; category: string; status: string
  supplier: { id: number; name: string }; owner: { id: number; name: string }
  effective_date: string; expiry_date: string; notice_deadline: string; alert: 'DUE' | 'OVERDUE' | null
  approved_version: (VersionRef & { file_name: string }) | null
  versions: VersionRef[]
  open_renewal: { id: number; request_code: string; status: RenewalStatus } | null
}

export interface Proposal {
  proposed_start: string | null; proposed_end: string | null; proposed_value: number | null
  currency: string | null; reason: string | null
}

export interface Revision extends Proposal {
  id: number; revision_no: number; contract_version_id: number; submitted_at: string | null
}

export interface Task {
  id: number; stage: Stage; status: TaskStatus; assignee: string
  decision_reason: string | null; decided_at: string | null
}

export interface Renewal {
  id: number; request_code: string; contract_id: number; contract_code: string; cycle_key: string
  status: RenewalStatus; current_revision: number; row_version: number
  created_by: { id: number; name: string }; created_at: string; updated_at: string
  revision: Revision | null; tasks: Task[]
}

export interface RenewalListItem {
  id: number; request_code: string; contract_id: number; contract_code: string; supplier_name: string
  cycle_key: string; status: RenewalStatus; current_revision: number; row_version: number
  created_by: string; updated_at: string
}

export interface AuditEvent {
  at: string; actor: string; action: string; revision_no: number | null
  old_status: string | null; new_status: string | null; remarks: string | null
}

export interface History { request_code: string; status: RenewalStatus; events: AuditEvent[] }

export interface ReviewItem {
  task_id: number; stage: Stage; status: TaskStatus; request_id: number; request_code: string
  request_status: RenewalStatus; contract_code: string; supplier_name: string; revision_no: number
  contract_version: number; proposed_start: string; proposed_end: string; proposed_value: number
  currency: string; row_version: number
}

export interface DecisionResult {
  task_id: number; task_status: TaskStatus; request_status: RenewalStatus; row_version: number
  next_task: { id: number; stage: Stage; assignee: string } | null; replayed?: boolean
}
