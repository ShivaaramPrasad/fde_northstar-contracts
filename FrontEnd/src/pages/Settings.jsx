import React, { useEffect, useState } from "react";
import { Alert, Button, Checkbox, Descriptions, Form, Input, InputNumber, Modal, Select, Space, Switch, Table, Tabs, message } from "antd";
import { api, errorInfo } from "../api/client.js";
import { Loading, OpIcon, OpRow, Page, Pill, can, fmtTime } from "../components/common.jsx";
import { useLoad } from "../hooks/useLoad.js";

export function Audit({ user }) {
  const [q, setQ] = useState({ search: "", module: "", action: "" });
  const [applied, setApplied] = useState(q);
  const [data, , err] = useLoad(() => api.get("/audit", { ...applied, limit: 200 }), [applied]);
  const [tab, setTab] = useState("audit");
  const [dstatus, setDstatus] = useState("");
  const [dsearch, setDsearch] = useState("");
  const canDeliveries = can(user, "NOTIFICATION_DELIVERY.VIEW");
  const [del, reloadDel, derr] = useLoad(() => (canDeliveries && tab === "email" ? api.get("/notification-deliveries", { status: dstatus, search: dsearch }) : Promise.resolve(null)), [tab, dstatus, canDeliveries]);
  const [detail, setDetail] = useState(null);
  const [pick, setPick] = useState(null);
  const retry = async (d) => { try { await api.post(`/notification-deliveries/${d.id}/retry`); message.success("Queued for another attempt"); reloadDel(); } catch (e) { message.error(errorInfo(e).message); } };
  const modules = ["Suppliers", "Contracts", "Users", "Roles", "Settings", "Access"];
  return (
    <Page title="Audit History" sub="Review authorized business and administrative change records.">
      <Tabs activeKey={tab} onChange={setTab} items={[{ key: "audit", label: "Audit events" }, ...(canDeliveries ? [{ key: "email", label: "Email delivery" }] : [])]} />
      {tab === "audit" && <Loading error={err}>
        <div className="search-section mb-3"><Space wrap align="end">
          <div><div className="access-label">Search</div><Input placeholder="Actor / record ID" value={q.search} onChange={(e) => setQ({ ...q, search: e.target.value })} onPressEnter={() => setApplied(q)} style={{ width: 220 }} /></div>
          <div><div className="access-label">Module</div><Select style={{ width: 160 }} value={q.module} onChange={(v) => setQ({ ...q, module: v })} options={[{ value: "", label: "All modules" }, ...modules.map((m) => ({ value: m, label: m }))]} /></div>
          <div><div className="access-label">Action</div><Input placeholder="e.g. LOGIN" value={q.action} onChange={(e) => setQ({ ...q, action: e.target.value.toUpperCase() })} onPressEnter={() => setApplied(q)} style={{ width: 200 }} /></div>
          <Button type="primary" onClick={() => setApplied(q)}>Search</Button><Button onClick={() => { const e = { search: "", module: "", action: "" }; setQ(e); setApplied(e); }}>Clear</Button>
        </Space></div>
        <Table className="action-table" rowKey="id" dataSource={data?.items || []} loading={!data} size="middle" pagination={{ pageSize: 12, hideOnSinglePage: true }}
          columns={[{ title: "Timestamp", render: (_, e) => fmtTime(e.at) }, { title: "Actor", dataIndex: "actor" }, { title: "Module", dataIndex: "module" }, { title: "Record", render: (_, e) => e.contract || (e.entity_id ? `${e.entity_type} #${e.entity_id}` : "—") },
            { title: "Action", dataIndex: "action" }, { title: "Operation", render: (_, e) => <a onClick={() => setDetail(e)}>View details</a> }]} />
        <div className="access-note text-muted mt-2">Read-only audit captures actor, entity, action, timestamp and before/after values without passwords or other secrets.</div>
        <Modal open={!!detail} onCancel={() => setDetail(null)} footer={null} title={detail?.action} width={640}>
          {detail && <Descriptions column={1} size="small" bordered>
            <Descriptions.Item label="Time">{fmtTime(detail.at)}</Descriptions.Item><Descriptions.Item label="Actor">{detail.actor}</Descriptions.Item><Descriptions.Item label="Correlation ID">{detail.correlation_id}</Descriptions.Item>
            <Descriptions.Item label="Before"><pre className="mb-0">{detail.old_value ? JSON.stringify(detail.old_value, null, 1) : "—"}</pre></Descriptions.Item>
            <Descriptions.Item label="After"><pre className="mb-0">{detail.new_value ? JSON.stringify(detail.new_value, null, 1) : "—"}</pre></Descriptions.Item>
            <Descriptions.Item label="Details"><pre className="mb-0">{JSON.stringify(detail.details, null, 1)}</pre></Descriptions.Item>
          </Descriptions>}
        </Modal>
      </Loading>}
      {tab === "email" && <Loading error={derr}>
        <div className="search-section mb-3"><Space wrap align="end">
          <div><div className="access-label">Search</div><Input placeholder="Contract ID / notification ID" value={dsearch} onChange={(e) => setDsearch(e.target.value)} onPressEnter={reloadDel} style={{ width: 240 }} /></div>
          <div><div className="access-label">Delivery status</div><Select style={{ width: 160 }} value={dstatus} onChange={setDstatus} options={[{ value: "", label: "All statuses" }, ...["QUEUED", "SENDING", "SENT", "RETRY", "FAILED"].map((s) => ({ value: s, label: s }))]} /></div>
          <Button type="primary" onClick={reloadDel}>Search</Button>
        </Space></div>
        <Table className="action-table" rowKey="id" dataSource={del?.items || []} loading={!del} size="middle" pagination={{ pageSize: 10, hideOnSinglePage: true }}
          columns={[{ title: "Delivery ID", render: (_, d) => `EM-${d.id}` }, { title: "Contract / Event", render: (_, d) => `${d.contract_code || "—"} / ${d.event}` }, { title: "Recipient", dataIndex: "recipient" },
            { title: "Status", render: (_, d) => <Pill k={d.status} /> }, { title: "Attempts", dataIndex: "attempts" }, { title: "Last attempt", render: (_, d) => fmtTime(d.last_attempt_at) },
            { title: "Operation", render: (_, d) => <OpRow><OpIcon label="View" onClick={() => setPick(d)} />{d.status === "FAILED" && can(user, "NOTIFICATION_DELIVERY.RETRY") && <OpIcon label="Retry" onClick={() => retry(d)} />}</OpRow> }]} />
        {pick && <Alert className="mt-3" type={pick.status === "FAILED" ? "error" : "info"} showIcon closable onClose={() => setPick(null)} message={`Delivery details: EM-${pick.id}`} description={`${pick.error_code || "No error"} | ${pick.status === "FAILED" ? "Retry eligible" : pick.status} | Message ID ${pick.message_id}`} />}
        <div className="access-note text-muted mt-2">SENT means SMTP accepted the message, not proof of inbox delivery. Retry is an audited admin action; recipient access is rechecked before sending.</div>
      </Loading>}
    </Page>
  );
}

const DAYS = [90, 60, 30, 15, 7, 1, 0];

function NotificationSettings({ user }) {
  const [s, reload, err] = useLoad(() => api.get("/settings/notifications"));
  const [users] = useLoad(() => api.get("/lookups"));
  const [f, setF] = useState(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null);
  useEffect(() => { if (s) setF({ ...s }); }, [s]);
  const edit = can(user, "SETTINGS.MODIFY");
  const save = async () => {
    setBusy(true); setProblem(null);
    try {
      await api.put("/settings/notifications", { expected_row_version: f.row_version, enabled: f.enabled, channels: f.channels, reminder_days: f.reminder_days, time: f.time, timezone: f.timezone, owner_enabled: f.owner_enabled,
        procurement_enabled: f.procurement_enabled, escalation_enabled: f.escalation_enabled, escalation_frequency: f.escalation_frequency, escalation_user_id: f.escalation_user_id });
      message.success("Notification settings saved"); reload();
    } catch (e) { setProblem(errorInfo(e)); } finally { setBusy(false); }
  };
  const test = async () => { try { await api.post("/settings/notifications/test-email"); message.success("Test email queued to your own address"); } catch (e) { message.error(errorInfo(e).message); } };
  const set = (k, v) => setF({ ...f, [k]: v });
  return (
    <Loading error={err}>
      {f && (<>
        {problem && <Alert type="error" showIcon className="mb-3" message={problem.message} />}
        <h6>Renewal notification settings</h6>
        <div className="text-muted mb-3">Manage scheduled renewal intimations and delivery channels.</div>
        <Form layout="vertical" disabled={!edit}>
          <Form.Item label="Automated reminders"><Switch checked={f.enabled} onChange={(v) => set("enabled", v)} /> <span className="ms-2">{f.enabled ? "Enabled" : "Disabled"}</span></Form.Item>
          <Form.Item label="Reminder thresholds (days before notice deadline)"><Checkbox.Group value={f.reminder_days} onChange={(v) => set("reminder_days", [...v].sort((a, b) => b - a))} options={DAYS.map((d) => ({ value: d, label: d === 0 ? "On deadline" : String(d) }))} /></Form.Item>
          <div className="row">
            <Form.Item className="col-md-3" label="Schedule time"><Input type="time" value={f.time} onChange={(e) => set("time", e.target.value)} /></Form.Item>
            <Form.Item className="col-md-3" label="Time zone"><Select showSearch value={f.timezone} onChange={(v) => set("timezone", v)} options={["Asia/Kolkata", "UTC", "Europe/London", "America/New_York", "Asia/Dubai", "Asia/Singapore"].map((z) => ({ value: z, label: z }))} /></Form.Item>
            <Form.Item className="col-md-3" label="Overdue escalation"><Select value={f.escalation_frequency} onChange={(v) => set("escalation_frequency", v)} options={[{ value: "DAILY", label: "Daily" }, { value: "WEEKLY", label: "Weekly" }]} /></Form.Item>
          </div>
          <Form.Item label="Channels and recipients"><Space direction="vertical">
            <Space wrap><Checkbox checked={f.channels.in_app} onChange={(e) => set("channels", { ...f.channels, in_app: e.target.checked })}>In-app notifications</Checkbox><Checkbox checked={f.channels.email} onChange={(e) => set("channels", { ...f.channels, email: e.target.checked })}>Email notifications</Checkbox></Space>
            <Space wrap><Checkbox checked={f.owner_enabled} onChange={(e) => set("owner_enabled", e.target.checked)}>Contract owner</Checkbox><Checkbox checked={f.procurement_enabled} onChange={(e) => set("procurement_enabled", e.target.checked)}>Assigned procurement owner</Checkbox><Checkbox checked={f.escalation_enabled} onChange={(e) => set("escalation_enabled", e.target.checked)}>Escalation enabled</Checkbox></Space>
          </Space></Form.Item>
          <Form.Item label="Escalation recipient"><Select style={{ width: 320 }} allowClear value={f.escalation_user_id} onChange={(v) => set("escalation_user_id", v ?? null)} showSearch optionFilterProp="label" options={(users?.owners || []).map((o) => ({ value: o.id, label: `${o.full_name} (${o.username})` }))} /></Form.Item>
          <h6>Email delivery</h6>
          <Descriptions size="small" column={2} className="mb-3"><Descriptions.Item label="SMTP">{f.smtp_mode} (local Mailpit by default)</Descriptions.Item><Descriptions.Item label="Delivery retries">{f.retries} retries with backoff 1, 5, 30 minutes</Descriptions.Item></Descriptions>
        </Form>
        <Space>{edit && <Button type="primary" className="btn-style" loading={busy} onClick={save}>Save Settings</Button>}{edit && <Button onClick={test}>Send test email</Button>}<Button onClick={reload}>Cancel</Button></Space>
        <div className="access-note text-muted mt-3">Credentials are configured through environment secrets and never displayed here. Email is local SMTP for the demo, not live corporate delivery.</div>
      </>)}
    </Loading>
  );
}

export function Settings({ user }) {
  const [s, reload, err] = useLoad(() => api.get("/settings"));
  const [alertDays, setAlertDays] = useState(null);
  useEffect(() => { if (s) setAlertDays(s.alert_window_days); }, [s]);
  const save = async () => { try { await api.put("/settings", { alert_window_days: alertDays }); message.success("Settings saved"); reload(); } catch (e) { message.error(errorInfo(e).message); } };
  const rows = s ? [["Business time zone", s.business_timezone], ["Default renewal type", s.default_renewal_type], ["Approval routing", s.approval_routing], ["Auto-renew execution", s.auto_renew_execution],
    ["Allowed file types", s.allowed_file_types.join(", ")], ["Max file size (MB)", s.max_file_size_mb], ["Session timeout (minutes)", s.session_timeout_minutes], ["Administrative maker-checker", s.admin_maker_checker], ["Self-approval", s.self_approval]] : [];
  return (
    <Page title="Application Settings" sub="Manage approved business defaults; advanced configuration is optional.">
      <Tabs items={[
        { key: "general", label: "General", children: <Loading error={err}>{s && (<>
          <h6>Renewal policy</h6>
          <Space className="mb-3"><span>Alert window before notice (days)</span><InputNumber min={1} max={365} value={alertDays} onChange={setAlertDays} disabled={!can(user, "SETTINGS.MODIFY")} />{can(user, "SETTINGS.MODIFY") && <Button type="primary" onClick={save}>Save Settings</Button>}</Space>
          <Descriptions bordered size="small" column={2}>{rows.map(([k, v]) => <Descriptions.Item key={k} label={k}>{v}</Descriptions.Item>)}</Descriptions>
          <div className="access-note text-muted mt-2">Advanced settings remain P1; defaults require confirmation. Renewal notification settings are on the next tab.</div>
        </>)}</Loading> },
        { key: "notifications", label: "Notifications", children: <NotificationSettings user={user} /> },
      ]} />
    </Page>
  );
}
