import React, { useCallback, useEffect, useState } from "react";
import { Alert, Card, Pagination, Space, Tooltip } from "antd";
import {
  AuditOutlined, CheckCircleOutlined, EditOutlined, EyeOutlined, FileDoneOutlined, FileSyncOutlined, HistoryOutlined, RedoOutlined, ReloadOutlined, SendOutlined, StopOutlined,
} from "@ant-design/icons";
import { Link } from "react-router-dom";
import { errorText } from "./api.js";

const pillFor = {
  ACTIVE: "pill-blue", PENDING_ACTIVATION: "pill-amber", EXPIRED: "pill-red", INACTIVE: "pill-grey", TERMINATED: "pill-grey", LOCKED: "pill-red",
  DRAFT: "pill-amber", INITIATED: "pill-purple", RETURNED: "pill-amber", REJECTED: "pill-red", AUTHORIZED: "pill-green", DISCARDED: "pill-grey",
  PENDING: "pill-amber", APPROVED: "pill-green", CANCELLED: "pill-grey", WAITING: "pill-grey",
  OVERDUE: "pill-red", DUE_SOON: "pill-amber",
  SENT: "pill-green", QUEUED: "pill-blue", SENDING: "pill-blue", RETRY: "pill-amber", FAILED: "pill-red",
  EFFECTIVE: "pill-green", PROPOSED: "pill-purple", HISTORICAL: "pill-grey", SUPPORTING: "pill-blue", SIGNED: "pill-green",
  HIGH: "pill-red", NORMAL: "pill-grey",
};
const LABEL = { PENDING_ACTIVATION: "PENDING ACTIVATION", DUE_SOON: "DUE SOON" };

export const Pill = ({ k, children }) => <span className={`pill ${pillFor[k] || "pill-grey"}`}>{children ?? LABEL[k] ?? k}</span>;
export const fmt = (d) => (d ? String(d).slice(0, 10) : "—");
export const fmtDate = (d) => {
  if (!d) return "—";
  const t = new Date(`${String(d).slice(0, 10)}T00:00:00`);
  return t.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
};
export const fmtTime = (d) => (d ? new Date(d).toLocaleString("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "—");
export const money = (v, cur = "INR") => (v == null ? "—" : `${cur} ${Number(v).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`);
export const can = (user, code) => !!user?.permissions?.includes(code);
export const SCOPE = { ALL_RECORDS: "All records", OWN_RECORDS: "Own records", OWN_ASSIGNED: "Own + assigned" };
export const TYPE = { NEW: "New", CHANGE: "Change", REVISION: "Revision", RENEWAL: "Renewal" };
export const STAGE = { FINANCE: "Finance review", LEGAL: "Legal review", FINAL: "Final decision" };

export function useLoad(fn, deps = []) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const reload = useCallback(() => fn().then((d) => { setData(d); setError(null); }).catch((e) => setError(errorText(e))), deps); // eslint-disable-line
  useEffect(() => { reload(); }, [reload]);
  return [data, reload, error];
}

export const Page = ({ title, sub, extra, children }) => (
  <Card className="customer-details">
    <div className="d-flex justify-content-between align-items-start mb-3">
      <div><h6>{title}</h6><div className="text-muted">{sub}</div></div>{extra}
    </div>
    {children}
  </Card>
);

export const Loading = ({ error, children }) => (error ? <Alert type="error" showIcon message={error} /> : children);

export const Field = ({ label, children }) => (
  <div className="info-item"><div className="info-label">{label}</div><div className="info-value">{children ?? "—"}</div></div>
);

export const Pager = ({ page, size, total, onChange }) => (total > size ? <div className="mt-3 text-end"><Pagination current={page} pageSize={size} total={total} onChange={onChange} showSizeChanger={false} /></div> : null);

/** The "existing vs proposed" table used on every authorize screen. */
export const LABELS = { description: "Description", title: "Title", type: "Type", reference: "Reference", owner_id: "Owner", start_date: "Start date", expiry_date: "Expiry date", value: "Contract value",
  currency: "Currency", renewal_type: "Renewal type", notice_days: "Notice period (days)", agreement_version_id: "Document version" };

/** Row operations are icon buttons: the label is the tooltip and the accessible name, so nothing depends on colour or icon shape alone. */
const OP_ICONS = {
  View: <EyeOutlined />, History: <HistoryOutlined />, Modify: <EditOutlined />, Edit: <EditOutlined />, Renew: <ReloadOutlined />, Revise: <FileSyncOutlined />,
  Initiate: <SendOutlined />, Authorize: <AuditOutlined />, Execute: <FileDoneOutlined />, Retry: <RedoOutlined />, Activate: <CheckCircleOutlined />, Deactivate: <StopOutlined />,
};
export function OpIcon({ label, to, onClick, danger }) {
  const icon = OP_ICONS[label] || <EyeOutlined />;
  const cls = `op-icon${danger ? " op-danger" : ""}`;
  return (
    <Tooltip title={label}>
      {to ? <Link to={to} className={cls} aria-label={label}>{icon}</Link>
        : <button type="button" className={cls} aria-label={label} onClick={onClick}>{icon}</button>}
    </Tooltip>
  );
}
export const OpRow = ({ children }) => <Space size={4} className="op-row">{children}</Space>;
