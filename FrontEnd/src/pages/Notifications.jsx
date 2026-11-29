import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Button, Input, List, Select, Space, message } from "antd";
import { api, errorInfo } from "../api/client.js";
import { Loading, Page, Pager, Pill } from "../components/common.jsx";
import { useLoad } from "../hooks/useLoad.js";

export const timeAgo = (iso) => {
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
};

const TYPES = { RENEWAL_REMINDER: "Renewal action required", REVIEW_ASSIGNED: "Renewal awaiting your review", NOTICE_OVERDUE: "Notice deadline overdue", REVIEW_DEADLINE_RISK: "Review near deadline",
  REVIEW_OVERDUE: "Review overdue", REQUEST_RETURNED: "Request returned", REQUEST_REJECTED: "Request rejected", REQUEST_AUTHORIZED: "Request authorized", REQUEST_EXECUTED: "Agreement executed" };

export function NotificationCenter() {
  const nav = useNavigate();
  const [unread, setUnread] = useState(false);
  const [type, setType] = useState("");
  const [search, setSearch] = useState("");
  const [applied, setApplied] = useState("");
  const [page, setPage] = useState(1);
  const [data, reload, err] = useLoad(() => api.get("/notifications", { unread: unread || undefined, type: type || undefined, search: applied || undefined, page, size: 10 }), [unread, type, applied, page]);
  const open = async (n) => { try { if (!n.read_at) await api.put(`/notifications/${n.id}/read`); } catch { /* the link below still works */ } if (n.action_url) nav(n.action_url); else reload(); };
  const readAll = async () => { try { const r = await api.put("/notifications/read-all"); message.success(`${r.updated} marked as read`); reload(); } catch (e) { message.error(errorInfo(e).message); } };
  return (
    <Page title="Notification Center" sub="View renewal reminders and workflow events." extra={<Button onClick={readAll}>Mark all as read</Button>}>
      <Loading error={err}>
        <Space wrap align="end" className="mb-3">
          <div><div className="access-label">Show</div><Select style={{ width: 130 }} value={unread ? "unread" : "all"} onChange={(v) => { setUnread(v === "unread"); setPage(1); }} options={[{ value: "all", label: "All" }, { value: "unread", label: "Unread" }]} /></div>
          <div><div className="access-label">Event type</div><Select style={{ width: 240 }} value={type} onChange={(v) => { setType(v); setPage(1); }} options={[{ value: "", label: "All events" }, ...Object.entries(TYPES).map(([v, l]) => ({ value: v, label: l }))]} /></div>
          <div><div className="access-label">Search</div><Input placeholder="Contract ID / supplier" value={search} onChange={(e) => setSearch(e.target.value)} onPressEnter={() => { setApplied(search); setPage(1); }} style={{ width: 220 }} /></div>
          <Button type="primary" onClick={() => { setApplied(search); setPage(1); }}>Search</Button>
        </Space>
        <List loading={!data} dataSource={data?.items || []} locale={{ emptyText: "No notifications" }}
          renderItem={(n) => (
            <List.Item className={`notice-row ${n.read_at ? "" : "unread"}`} actions={[<Pill key="s" k={n.read_at ? "APPROVED" : "PENDING"}>{n.read_at ? "READ" : "UNREAD"}</Pill>, <a key="o" onClick={() => open(n)}>Open</a>]}>
              <List.Item.Meta title={<span>{n.title} {n.priority === "HIGH" && <Pill k="HIGH" />}</span>}
                description={<span>{n.contract_code ? `${n.contract_code} / ${n.supplier}` : ""}<div className="access-note">{n.message}</div><div className="access-note text-muted">{timeAgo(n.created_at)}{n.email_delivery_status ? ` · email ${n.email_delivery_status.toLowerCase()}` : ""}</div></span>} />
            </List.Item>
          )} />
        <Pager page={page} size={10} total={data?.total || 0} onChange={setPage} />
        <div className="access-note text-muted mt-2">In-app notifications are private to the recipient. Revoked contract access hides the notification and blocks the link.</div>
      </Loading>
    </Page>
  );
}
