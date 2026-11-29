import React, { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Alert, Button, Form, Input, InputNumber, Modal, Select, Space, Table, Tabs, Upload, message } from "antd";
import { UploadOutlined } from "@ant-design/icons";
import { api, errorInfo } from "../api/client.js";
import { Field, LABELS, Loading, OpIcon, OpRow, Page, Pager, Pill, STAGE, TYPE, can, fmtDate, fmtTime, money } from "../components/common.jsx";
import { useLoad } from "../hooks/useLoad.js";

const ACTION_LABEL = { RENEW: "Renew", MODIFY: "Modify", REVISE: "Revise", INITIATE: "Initiate", EDIT_REQUEST: "Edit", AUTHORIZE: "Authorize", EXECUTE: "Execute" };
const NEW_PATH = { RENEW: "renewal", MODIFY: "change", REVISE: "revision" };
const addDays = (iso, n) => { const d = new Date(`${iso}T00:00:00Z`); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
const uuid = () => (globalThis.crypto?.randomUUID ? globalThis.crypto.randomUUID() : `k-${Date.now()}-${Math.random().toString(16).slice(2)}`);

/** The row buttons from the server's allowed_actions: the browser never decides what a user may do. */
function Operations({ c }) {
  const acts = c.allowed_actions || [];
  const link = (a) => {
    if (NEW_PATH[a]) return `/contracts/${c.id}/new/${NEW_PATH[a]}`;
    if (a === "AUTHORIZE") return `/requests/${c.request_id}/authorize`;
    if (a === "EXECUTE") return `/contracts/${c.id}?tab=overview&execute=1`;
    return `/requests/${c.request_id}`;
  };
  return (
    <OpRow>
      <OpIcon label="View" to={`/contracts/${c.id}`} />
      {c.request_id && <OpIcon label="History" to={`/contracts/${c.id}?tab=history`} />}
      {["MODIFY", "RENEW", "REVISE", "EDIT_REQUEST", "INITIATE", "AUTHORIZE", "EXECUTE"].filter((a) => acts.includes(a)).filter((a) => !(a === "EDIT_REQUEST" && acts.includes("INITIATE"))).map((a) => <OpIcon key={a} label={ACTION_LABEL[a]} to={link(a)} />)}
    </OpRow>
  );
}

export function Contracts({ user }) {
  const nav = useNavigate();
  const [params, setParams] = useSearchParams();
  const mine = params.get("my_reviews") === "true";
  const blank = { search: "", working_status: "", record_status: params.get("record_status") || "", type: "", due: params.get("due") === "true" };
  const [q, setQ] = useState(blank);
  const [applied, setApplied] = useState(blank);
  const [page, setPage] = useState(1);
  const [data, , err] = useLoad(() => api.get("/contracts", { ...applied, due: applied.due || undefined, my_reviews: mine || undefined, page, size: 10 }), [applied, page, mine]);
  const search = () => { setPage(1); setApplied(q); };
  const clear = () => { setQ({ ...blank, record_status: "", due: false }); setApplied({ ...blank, record_status: "", due: false }); setPage(1); };
  const opts = (xs) => [{ value: "", label: "All" }, ...xs.map(([v, l]) => ({ value: v, label: l }))];
  return (
    <Page title="Contract Management" sub="Manage contract details, document revisions, renewals and authorization."
      extra={can(user, "CONTRACTS.CREATE") && <Button type="primary" className="btn-style" onClick={() => nav("/contracts/new")}>+ Add Contract</Button>}>
      <Loading error={err}>
        <Tabs activeKey={mine ? "checker" : "maker"} onChange={(k) => { setPage(1); setParams(k === "checker" ? { my_reviews: "true" } : {}); }}
          items={[{ key: "maker", label: "All accessible contracts" }, { key: "checker", label: `My assigned reviews` }]} />
        <div className="search-section mb-3">
          <Space wrap align="end">
            <div><div className="access-label">Search</div><Input placeholder="ID / supplier / title" value={q.search} onChange={(e) => setQ({ ...q, search: e.target.value })} onPressEnter={search} style={{ width: 220 }} /></div>
            <div><div className="access-label">Working status</div><Select style={{ width: 170 }} value={q.working_status} onChange={(v) => setQ({ ...q, working_status: v })} options={opts([["ACTIVE", "Active"], ["PENDING_ACTIVATION", "Pending activation"], ["EXPIRED", "Expired"], ["INACTIVE", "Inactive"]])} /></div>
            <div><div className="access-label">Record status</div><Select style={{ width: 150 }} value={q.record_status} onChange={(v) => setQ({ ...q, record_status: v })} options={opts([["DRAFT", "Draft"], ["INITIATED", "Initiated"], ["RETURNED", "Returned"], ["AUTHORIZED", "Authorized"], ["REJECTED", "Rejected"]])} /></div>
            <div><div className="access-label">Request type</div><Select style={{ width: 140 }} value={q.type} onChange={(v) => setQ({ ...q, type: v })} options={opts(Object.entries(TYPE).map(([k, v]) => [k, v]))} /></div>
            <div><div className="access-label">Notice</div><Select style={{ width: 150 }} value={q.due ? "due" : ""} onChange={(v) => setQ({ ...q, due: v === "due" })} options={[{ value: "", label: "Any" }, { value: "due", label: "Due or overdue" }]} /></div>
            <Button type="primary" onClick={search}>Search</Button><Button onClick={clear}>Clear</Button>
          </Space>
        </div>
        <Table className="action-table" rowKey="id" dataSource={data?.items || []} pagination={false} size="middle" loading={!data}
          columns={[
            { title: "Contract ID", render: (_, c) => <Link to={`/contracts/${c.id}`}>{c.contract_code}</Link> },
            { title: "Supplier / Title", render: (_, c) => <span>{c.supplier}<div className="access-note text-muted">{c.title}</div>{c.description && <div className="access-note text-muted" title={c.description}>{c.description.length > 70 ? `${c.description.slice(0, 70)}…` : c.description}</div>}</span> },
            { title: "Expiry date", render: (_, c) => <span>{fmtDate(c.expiry_date)}{c.indicator && <div><Pill k={c.indicator} /></div>}</span> },
            { title: "Owner", dataIndex: "owner_name" },
            { title: "Working status", render: (_, c) => <Pill k={c.working_status} /> },
            { title: "Record status", render: (_, c) => <span><Pill k={c.record_status} />{c.request_type && <div className="access-note text-muted">{TYPE[c.request_type].toUpperCase()}</div>}</span> },
            { title: "Operation", render: (_, c) => <Operations c={c} /> },
          ]} />
        <Pager page={page} size={10} total={data?.total || 0} onChange={setPage} />
        <div className="access-note text-muted mt-2">Working status describes the effective contract; record status and request type describe the pending change. No self-approval: Authorize appears only for the assigned reviewer.</div>
      </Loading>
    </Page>
  );
}

// ------------------------------------------------------------------ proposal form (new contract, renewal, revision, change, and editing a draft)

function Terms({ form, lookups, contractId, supplier, pickSupplier }) {
  const [busy, setBusy] = useState(false);
  const expiry = Form.useWatch("expiry_date", form);
  const days = Form.useWatch("notice_days", form);
  const docName = Form.useWatch("document_name", form);
  const deadline = expiry && days != null && days !== "" ? addDays(expiry, -Number(days)) : null;
  const upload = async ({ file, onSuccess, onError }) => {
    setBusy(true);
    try {
      const r = await api.upload(`/contracts/${contractId}/documents`, file, { document_type: "AGREEMENT", title: form.getFieldValue("title") || file.name });
      form.setFieldsValue({ agreement_version_id: r.version_id, document_name: `${r.file_name} (v${r.version_no})` });
      message.success("Document uploaded");
      onSuccess(r);
    } catch (e) { message.error(errorInfo(e).message); onError(e); } finally { setBusy(false); }
  };
  return (
    <>
      <h6>General information</h6>
      <div className="row">
        {pickSupplier ? <Form.Item className="col-md-6" name="supplier_id" label="Supplier" rules={[{ required: true }]}><Select showSearch optionFilterProp="label" options={(lookups?.suppliers || []).map((s) => ({ value: s.id, label: `${s.legal_name} (${s.supplier_code})` }))} /></Form.Item>
          : <Form.Item className="col-md-6" label="Supplier"><Input disabled value={supplier || ""} /></Form.Item>}
        <Form.Item className="col-md-6" name="title" label="Contract title" rules={[{ required: true }]}><Input /></Form.Item>
        <Form.Item className="col-md-6" name="type" label="Type" rules={[{ required: true }]}><Select options={(lookups?.contract_types || []).map((t) => ({ value: t, label: t }))} /></Form.Item>
        <Form.Item className="col-md-6" name="reference" label="Contract reference" rules={[{ required: true }]}><Input /></Form.Item>
        <Form.Item className="col-md-6" name="owner_id" label="Owner" rules={[{ required: true }]}><Select showSearch optionFilterProp="label" options={(lookups?.owners || []).map((o) => ({ value: o.id, label: o.full_name }))} /></Form.Item>
        <Form.Item className="col-12" name="description" label="Description" extra="Optional: what the agreement covers (up to 1000 characters)."><Input.TextArea rows={3} maxLength={1000} showCount placeholder="e.g. 24x7 managed IT support and service desk for head-office systems" /></Form.Item>
      </div>
      <h6 className="mt-2">Dates, commercial and document</h6>
      <div className="row">
        <Form.Item className="col-md-4" name="start_date" label="Start date" rules={[{ required: true }]}><Input type="date" /></Form.Item>
        <Form.Item className="col-md-4" name="expiry_date" label="Expiry date" rules={[{ required: true }]}><Input type="date" /></Form.Item>
        <Form.Item className="col-md-4" name="notice_days" label="Notice period (days)" rules={[{ required: true }]}><InputNumber min={0} precision={0} style={{ width: "100%" }} /></Form.Item>
        <Form.Item className="col-md-4" label="Notice deadline"><Input disabled value={deadline ? `${fmtDate(deadline)} (calculated)` : ""} /></Form.Item>
        <Form.Item className="col-md-4" name="value" label="Contract value" rules={[{ required: true }]}><Input inputMode="decimal" /></Form.Item>
        <Form.Item className="col-md-4" name="currency" label="Currency" rules={[{ required: true }]}><Select options={["INR", "USD", "EUR", "GBP"].map((c) => ({ value: c, label: c }))} /></Form.Item>
        <Form.Item className="col-md-4" name="renewal_type" label="Renewal type" rules={[{ required: true }]}><Select options={(lookups?.renewal_types || []).map((t) => ({ value: t, label: { MANUAL: "Manual", RENEW_REVISED: "Renew with revised terms", RENEW_SAME: "Renew on same terms" }[t] }))} /></Form.Item>
        <Form.Item className="col-md-8" label="Contract document (PDF / DOCX, max 10 MB)">
          {contractId
            ? <Space><Upload showUploadList={false} customRequest={upload} accept=".pdf,.docx"><Button icon={<UploadOutlined />} loading={busy}>Upload new version</Button></Upload><span>{docName || "No document attached yet"}</span></Space>
            : <span className="text-muted">Save the draft first, then upload the agreement document.</span>}
        </Form.Item>
      </div>
      <Form.Item name="agreement_version_id" hidden><Input /></Form.Item>
      <Form.Item name="document_name" hidden><Input /></Form.Item>
    </>
  );
}

const TERM_KEYS = ["description", "title", "type", "reference", "owner_id", "start_date", "expiry_date", "value", "currency", "renewal_type", "notice_days", "agreement_version_id"];
const pick = (o) => Object.fromEntries(TERM_KEYS.filter((k) => o[k] != null && o[k] !== "").map((k) => [k, o[k]]));

export function NewContract({ user }) {
  const nav = useNavigate();
  const [form] = Form.useForm();
  const [lookups] = useLoad(() => api.get("/lookups"));
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { form.setFieldsValue({ currency: "INR", renewal_type: "MANUAL", notice_days: 30, owner_id: user.id }); }, []); // eslint-disable-line
  const save = async () => {
    let v;
    try { v = await form.validateFields(); } catch { return; }
    setBusy(true); setErr(null);
    try {
      const r = await api.post("/contracts", { ...pick(v), supplier_id: v.supplier_id });
      message.success(`${r.contract_code} saved as a draft`);
      nav(`/requests/${r.request.id}`);
    } catch (e) { setErr(errorInfo(e)); } finally { setBusy(false); }
  };
  return (
    <Page title="Add Contract" sub="Register an agreement or draft against an active supplier.">
      {err && <Alert type="error" showIcon className="mb-3" message={err.message} />}
      <Form form={form} layout="vertical"><Terms form={form} lookups={lookups} pickSupplier /></Form>
      <Space><Button type="primary" className="btn-style" loading={busy} onClick={save}>Save Draft</Button><Button onClick={() => nav("/contracts")}>Cancel</Button></Space>
      <div className="access-note text-muted mt-3">New contract authorization does not itself constitute signing or activation; signed evidence and effective-date checks are required.</div>
    </Page>
  );
}

export function NewRequest({ user }) {
  const { id, type } = useParams();
  const nav = useNavigate();
  const [form] = Form.useForm();
  const [c, , loadErr] = useLoad(() => api.get(`/contracts/${id}`), [id]);
  const [lookups] = useLoad(() => api.get("/lookups"));
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const kind = { renewal: "RENEWAL", revision: "REVISION", change: "CHANGE" }[type];
  const e = c?.effective;
  useEffect(() => {
    if (!e) return;
    const base = pick(e);
    if (kind === "RENEWAL") Object.assign(base, { start_date: addDays(e.expiry_date, 1), expiry_date: addDays(e.expiry_date, 366) });
    form.setFieldsValue({ ...base, document_name: e.agreement_version_id ? "Current effective document (replace it by uploading a new version)" : "" });
  }, [e]); // eslint-disable-line
  const save = async (initiate) => {
    let v;
    try { v = await form.validateFields(); } catch { return; }
    setBusy(true); setErr(null);
    try {
      const r = await api.post(`/contracts/${id}/requests`, { type: kind, reason: v.reason, proposal: pick(v) });
      if (initiate) {
        await api.post(`/contract-requests/${r.id}/initiate`, { expected_row_version: r.row_version });
        message.success("Submitted for review");
        nav(`/contracts/${id}?tab=approvals`);
      } else { message.success("Draft saved"); nav(`/requests/${r.id}`); }
    } catch (x) { setErr(errorInfo(x)); } finally { setBusy(false); }
  };
  if (!kind) return <Alert type="error" message="Unknown request type" />;
  const title = { RENEWAL: "Renew Contract", REVISION: "Add Contract Revision", CHANGE: "Modify Contract" }[kind];
  return (
    <Page title={title} sub={kind === "RENEWAL" ? "Initiate a renewal proposal directly from the contract record." : "Record a proposed version without modifying the current agreement."}>
      <Loading error={loadErr}>
        {c && e && (<>
          <h6>Current effective agreement (read only)</h6>
          <div className="info-grid mb-3">
            <Field label="Contract">{c.contract_code}</Field><Field label="Supplier">{c.supplier}</Field><Field label="Expiry date">{fmtDate(e.expiry_date)}</Field>
            <Field label="Start date">{fmtDate(e.start_date)}</Field><Field label="Value">{money(e.value, e.currency)}</Field><Field label="Notice deadline">{fmtDate(e.notice_deadline)}</Field>
          </div>
          {err && <Alert type="error" showIcon className="mb-3" message={err.message} description={err.request_id ? <Link to={`/requests/${err.request_id}`}>Open the existing request</Link> : null} />}
          <Form form={form} layout="vertical">
            <Terms form={form} lookups={lookups} contractId={Number(id)} supplier={c.supplier} />
            <Form.Item name="reason" label={kind === "RENEWAL" ? "Renewal justification" : "Reason for change"} rules={[{ required: true }]}><Input.TextArea rows={2} /></Form.Item>
          </Form>
          <Space>
            <Button type="primary" className="btn-style" loading={busy} onClick={() => save(true)}>Initiate</Button>
            <Button loading={busy} onClick={() => save(false)}>Save Draft</Button>
            <Button onClick={() => nav(`/contracts/${id}`)}>Cancel</Button>
          </Space>
          <div className="access-note text-muted mt-3">The current signed version stays unchanged pending authorization and execution. Initiation needs a document, a reason and an eligible contract; a second open request is blocked.</div>
        </>)}
      </Loading>
    </Page>
  );
}

export function RequestEditor({ user }) {
  const { id } = useParams();
  const nav = useNavigate();
  const [form] = Form.useForm();
  const [req, reload, loadErr] = useLoad(() => api.get(`/contract-requests/${id}`), [id]);
  const [c] = useLoad(() => (req ? api.get(`/contracts/${req.contract_id}`) : Promise.resolve(null)), [req?.contract_id]);
  const [lookups] = useLoad(() => api.get("/lookups"));
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (req) form.setFieldsValue({ ...req.proposal, reason: req.reason, document_name: req.proposal.agreement_version_id ? `Document version #${req.proposal.agreement_version_id}` : "" }); }, [req?.row_version, req?.current_revision]); // eslint-disable-line
  const acts = c?.allowed_actions || [];
  const editable = acts.includes("EDIT_REQUEST");
  const returned = req?.status === "RETURNED" ? req.revisions.flatMap((r) => r.tasks).filter((t) => t.status === "RETURNED") : [];
  const persist = async () => {
    const v = await form.validateFields();
    return api.put(`/contract-requests/${id}`, { expected_row_version: req.row_version, reason: v.reason, proposal: pick(v) });
  };
  const run = async (fn, ok, after) => {
    setBusy(true); setErr(null);
    try { await fn(); message.success(ok); after(); } catch (e) { if (e?.errorFields) setErr({ message: "Complete the required fields" }); else setErr(errorInfo(e)); } finally { setBusy(false); }
  };
  const save = () => run(async () => { await persist(); }, "Draft saved", reload);
  const initiate = () => run(async () => { const r = await persist(); await api.post(`/contract-requests/${id}/initiate`, { expected_row_version: r.row_version }); }, "Submitted for review", () => nav(`/contracts/${req.contract_id}?tab=approvals`));
  const discard = () => Modal.confirm({ title: "Discard this draft?", content: "A never-submitted draft is discarded; nothing else changes.", okText: "Discard", okType: "danger",
    onOk: () => api.del(`/contract-requests/${id}`).then(() => { message.success("Draft discarded"); nav("/contracts"); }).catch((e) => message.error(errorInfo(e).message)) });
  return (
    <Page title={req ? `${req.request_code} · ${TYPE[req.type]} request` : "Request"} sub={c ? `${c.contract_code} · ${c.supplier}` : ""} extra={req && <Pill k={req.status} />}>
      <Loading error={loadErr}>
        {req && (<>
          {returned.map((t) => <Alert key={t.id} type="warning" showIcon className="mb-3" message={`Returned by ${STAGE[t.stage]}`} description={t.remarks} />)}
          {err && <Alert type="error" showIcon className="mb-3" message={err.message} />}
          {!editable && <Alert type="info" showIcon className="mb-3" message={req.status === "INITIATED" ? "This request is submitted and frozen for review." : "You cannot edit this request."} />}
          <Form form={form} layout="vertical" disabled={!editable}>
            <Terms form={form} lookups={lookups} contractId={req.contract_id} supplier={c?.supplier} />
            <Form.Item name="reason" label="Reason / justification" rules={[{ required: true }]}><Input.TextArea rows={2} /></Form.Item>
          </Form>
          <Space>
            {acts.includes("INITIATE") && <Button type="primary" className="btn-style" loading={busy} onClick={initiate}>{req.status === "RETURNED" ? "Re-initiate" : "Initiate"}</Button>}
            {editable && <Button loading={busy} onClick={save}>Save Draft</Button>}
            {acts.includes("DISCARD") && <Button danger onClick={discard}>Discard draft</Button>}
            {acts.includes("AUTHORIZE") && <Button type="primary" onClick={() => nav(`/requests/${id}/authorize`)}>Authorize</Button>}
            <Button onClick={() => nav(`/contracts/${req.contract_id}`)}>Back to contract</Button>
          </Space>
        </>)}
      </Loading>
    </Page>
  );
}

// ------------------------------------------------------------------ authorize

const fmtVal = (k, v, owners) => (v == null ? "—" : k === "value" ? Number(v).toLocaleString("en-IN", { minimumFractionDigits: 2 }) : k === "owner_id" ? owners?.find((o) => o.id === v)?.full_name || v : k.endsWith("_date") ? fmtDate(v) : k === "agreement_version_id" ? `Version #${v}` : String(v));

export function Authorize({ user }) {
  const { id } = useParams();
  const nav = useNavigate();
  const [req, reload, loadErr] = useLoad(() => api.get(`/contract-requests/${id}`), [id]);
  const [c] = useLoad(() => (req ? api.get(`/contracts/${req.contract_id}`) : Promise.resolve(null)), [req?.contract_id]);
  const [lookups] = useLoad(() => api.get("/lookups"));
  const [remarks, setRemarks] = useState("");
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const key = useMemo(uuid, [id]);
  const rev = req?.revisions?.[req.revisions.length - 1];
  const mine = rev?.tasks.find((t) => t.can_decide);
  const decide = async (action) => {
    if (action !== "APPROVE" && !remarks.trim()) { setErr({ message: "Remarks are required to reject or return" }); return; }
    setBusy(true); setErr(null);
    try {
      await api.post(`/approval-tasks/${mine.id}/decision`, { action, remarks, expected_revision: rev.revision_no, expected_row_version: req.row_version, idempotency_key: `${key}-${action}` });
      message.success(action === "APPROVE" ? "Authorized" : action === "RETURN" ? "Returned to the maker" : "Rejected");
      nav("/contracts?my_reviews=true");
    } catch (e) { setErr(errorInfo(e)); reload(); } finally { setBusy(false); }
  };
  const docs = (v) => v && <Button type="link" size="small" onClick={() => api.download(`/documents/versions/${v}/content`, `document-${v}.pdf`).catch((e) => message.error(errorInfo(e).message))}>View #{v}</Button>;
  const stages = ["FINANCE", "LEGAL", "FINAL"].map((s) => rev?.tasks.find((t) => t.stage === s) || { stage: s, status: "WAITING" });
  return (
    <Page title={`Authorize Contract ${req ? TYPE[req.type] : ""}`} sub="Review existing and proposed information before recording the assigned decision.">
      <Loading error={loadErr}>
        {req && (<>
          <h6>{req.request_code} | Existing vs proposed information</h6>
          <Table className="action-table mb-3" rowKey="field" pagination={false} size="middle" dataSource={req.changes.length ? req.changes : []} locale={{ emptyText: "No term changes: the proposal replaces only the document" }}
            columns={[
              { title: "Field", render: (_, r) => LABELS[r.field] || r.field },
              { title: "Existing value", render: (_, r) => <span>{fmtVal(r.field, r.existing, lookups?.owners)} {r.field === "agreement_version_id" && docs(r.existing)}</span> },
              { title: "Proposed value", render: (_, r) => <strong>{fmtVal(r.field, r.proposed, lookups?.owners)} {r.field === "agreement_version_id" && docs(r.proposed)}</strong> },
            ]} />
          <div className="mb-3"><strong>Reason:</strong> {req.reason}</div>
          <h6>Approval progress</h6>
          <div className="stat-strip mb-3">
            {stages.map((t) => <div key={t.stage} className="stat-cell"><div><div className="stat-label">{STAGE[t.stage]}</div><div><Pill k={t.status} /></div><div className="access-note text-muted">{t.assignee_name || ""}</div></div></div>)}
          </div>
          <div className="mb-3 text-muted">Request creator: {req.created_by_username} · Round {rev?.revision_no} {c && <>· <Link to={`/contracts/${c.id}`}>{c.contract_code}</Link></>}</div>
          {err && <Alert type="error" showIcon className="mb-3" message={err.message} />}
          {mine ? (<>
            <h6>Authorization decision · {STAGE[mine.stage]}</h6>
            <Input.TextArea rows={3} placeholder="Remarks (required for Reject / Return). Enter findings and reasons..." value={remarks} onChange={(e) => setRemarks(e.target.value)} className="mb-3" />
            <Space><Button danger loading={busy} onClick={() => decide("REJECT")}>Reject</Button><Button loading={busy} onClick={() => decide("RETURN")}>Return</Button><Button type="primary" loading={busy} onClick={() => decide("APPROVE")}>Authorize</Button></Space>
          </>) : <Alert type="info" showIcon message="You have no open decision on this request." description="Only the assigned reviewer may act on the current round, and nobody can approve their own work." />}
          <div className="access-note text-muted mt-3">Final authorization waits for all required reviews. Authorization is not signing: no automatic execution.</div>
        </>)}
      </Loading>
    </Page>
  );
}

// ------------------------------------------------------------------ contract workspace

function ExecuteModal({ open, c, req, onClose, onDone }) {
  const [signed, setSigned] = useState([]);
  const [vals, setVals] = useState({ executed_on: "", effective_from: "", signed_document_version_id: null });
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = () => api.get(`/contracts/${c.id}/documents`).then((r) => setSigned(r.items.filter((d) => d.document_type === "SIGNED"))).catch(() => {});
  useEffect(() => { if (open) { load(); setErr(null); setVals({ executed_on: req?.executed_on || "", effective_from: req?.effective_from || req?.proposal?.start_date || "", signed_document_version_id: null }); } }, [open]); // eslint-disable-line
  const up = async ({ file, onSuccess }) => {
    try { const r = await api.upload(`/contracts/${c.id}/documents`, file, { document_type: "SIGNED", title: `${c.contract_code} signed agreement` }); await load(); setVals((v) => ({ ...v, signed_document_version_id: r.version_id })); onSuccess(r); } catch (e) { setErr(errorInfo(e)); }
  };
  const go = async () => {
    setBusy(true); setErr(null);
    try { const r = await api.post(`/contract-requests/${req.id}/execution`, { ...vals, expected_row_version: req.row_version }); message.success(r.execution_status === "APPLIED" ? "Executed: the approved terms are now effective" : "Execution scheduled for the effective date"); onDone(); }
    catch (e) { setErr(errorInfo(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open={open} title="Record execution" onCancel={onClose} okText="Record execution" onOk={go} confirmLoading={busy} destroyOnClose>
      <Alert type="info" showIcon className="mb-3" message="Authorization is not signing." description="Attach the signed agreement and the dates. The approved terms become effective on or after the effective date." />
      {err && <Alert type="error" showIcon className="mb-3" message={err.message} />}
      <div className="mb-2"><div className="access-label">Signed document</div>
        <Space><Select style={{ width: 280 }} value={vals.signed_document_version_id} onChange={(v) => setVals({ ...vals, signed_document_version_id: v })} placeholder="Choose an uploaded signed document" options={signed.map((d) => ({ value: d.version_id, label: `${d.file_name} (v${d.version_no})` }))} />
          <Upload showUploadList={false} customRequest={up} accept=".pdf,.docx"><Button icon={<UploadOutlined />}>Upload signed</Button></Upload></Space></div>
      <div className="row"><div className="col-6"><div className="access-label">Executed on</div><Input type="date" value={vals.executed_on} onChange={(e) => setVals({ ...vals, executed_on: e.target.value })} /></div>
        <div className="col-6"><div className="access-label">Effective from</div><Input type="date" value={vals.effective_from} onChange={(e) => setVals({ ...vals, effective_from: e.target.value })} /></div></div>
    </Modal>
  );
}

export function ContractPage({ user }) {
  const { id } = useParams();
  const nav = useNavigate();
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") || "overview";
  const [c, reload, err] = useLoad(() => api.get(`/contracts/${id}`), [id]);
  const [docs, reloadDocs] = useLoad(() => api.get(`/contracts/${id}/documents`), [id]);
  const [history] = useLoad(() => api.get(`/contracts/${id}/history`), [id, tab]);
  const [exec, setExec] = useState(params.get("execute") === "1");
  const acts = c?.allowed_actions || [];
  const open = c?.pending_request;
  const supporting = async ({ file, onSuccess }) => {
    try { await api.upload(`/contracts/${id}/documents`, file, { document_type: "SUPPORTING", title: file.name }); message.success("Document uploaded"); reloadDocs(); onSuccess({}); } catch (e) { message.error(errorInfo(e).message); }
  };
  const reqTable = (rows) => (
    <Table className="action-table" rowKey="id" pagination={false} size="middle" dataSource={rows} locale={{ emptyText: "None yet" }}
      columns={[
        { title: "Request", render: (_, r) => <Link to={`/requests/${r.id}`}>{r.request_code}</Link> },
        { title: "Type", render: (_, r) => TYPE[r.type] },
        { title: "Proposed period", render: (_, r) => `${fmtDate(r.proposal.start_date)} - ${fmtDate(r.proposal.expiry_date)}` },
        { title: "Value", render: (_, r) => money(r.proposal.value, r.proposal.currency) },
        { title: "Reason", dataIndex: "reason" },
        { title: "Record status", render: (_, r) => <Pill k={r.status} /> },
      ]} />
  );
  const items = c && [
    { key: "overview", label: "Overview", children: (<>
      <h6>{c.effective ? c.title : `${c.title} (proposed)`}</h6>
      {(c.description || c.pending_request?.proposal?.description) && <p className="text-muted mb-3" style={{ whiteSpace: "pre-wrap" }}>{c.effective ? c.description : c.pending_request?.proposal?.description}</p>}
      {(() => { const e = c.effective || c.pending_request?.proposal || {}; return (
        <div className="info-grid mb-3">
          <Field label="Supplier"><Link to={`/suppliers/${c.supplier_id}`}>{c.supplier}</Link></Field><Field label="Owner">{c.owner_name}</Field><Field label="Reference">{e.reference}</Field>
          <Field label="Start date">{fmtDate(e.start_date)}</Field><Field label="Expiry date">{fmtDate(e.expiry_date)}</Field><Field label="Notice deadline">{fmtDate(c.notice_deadline || (e.expiry_date && addDays(e.expiry_date, -e.notice_days)))}</Field>
          <Field label="Contract value">{money(e.value, e.currency)}</Field><Field label="Working status"><Pill k={c.working_status} /></Field><Field label="Record status"><Pill k={c.record_status} /></Field>
        </div>); })()}
      <Alert type={c.indicator === "OVERDUE" ? "error" : c.indicator === "DUE_SOON" ? "warning" : "info"} showIcon className="mb-3" message={`Next action: ${c.next_action}`}
        description={c.effective ? `Current effective version: #${c.effective.agreement_version_id}. ${open ? `Pending: ${open.request_code} (${TYPE[open.type]}, ${open.status}).` : "No pending contract request."}` : "There is no effective agreement yet: authorization and signed execution are required."} />
      <div className="access-note text-muted">Latest uploaded, latest authorized and legally effective versions are separate. Only the effective agreement determines current terms.</div>
    </>) },
    { key: "documents", label: "Documents", children: (<>
      <div className="d-flex justify-content-between mb-2"><h6>Document version history</h6>{acts.some((a) => ["MODIFY", "RENEW", "REVISE", "EDIT_REQUEST", "EXECUTE"].includes(a)) && <Upload showUploadList={false} customRequest={supporting} accept=".pdf,.docx"><Button icon={<UploadOutlined />}>Add supporting evidence</Button></Upload>}</div>
      <Table className="action-table" rowKey="version_id" pagination={false} size="middle" dataSource={docs?.items || []} loading={!docs}
        columns={[
          { title: "Document / file", render: (_, d) => <span>{d.file_name}<div className="access-note text-muted">{d.title}</div></span> },
          { title: "Version", render: (_, d) => `V${d.version_no}` }, { title: "Type", dataIndex: "document_type" },
          { title: "Status", render: (_, d) => <Pill k={d.status} /> }, { title: "Uploaded", render: (_, d) => `${d.uploaded_by}, ${fmtTime(d.uploaded_at)}` },
          { title: "Operation", render: (_, d) => acts.includes("DOWNLOAD") ? <a onClick={() => api.download(`/documents/versions/${d.version_id}/content`, d.file_name).catch((e) => message.error(errorInfo(e).message))}>Download</a> : "—" },
        ]} />
      <div className="access-note text-muted mt-2">Private documents: every upload and download is authorized and audited; earlier versions are preserved, never overwritten.</div>
    </>) },
    { key: "revisions", label: "Revisions", children: (<><h6>Revision history</h6>{reqTable(c.requests.filter((r) => r.type === "REVISION" || r.type === "CHANGE" || r.type === "NEW"))}<div className="access-note text-muted mt-2">Pending, rejected or returned changes do not alter the effective contract.</div></>) },
    { key: "renewals", label: "Renewals", children: (<><h6>Renewal history</h6>{reqTable(c.requests.filter((r) => r.type === "RENEWAL"))}<div className="access-note text-muted mt-2">One open contract request at a time. Previous renewal cycles and decisions stay visible.</div></>) },
    { key: "approvals", label: "Approvals", children: (() => {
      const r = c.pending_request || c.requests[0];
      if (!r) return <div className="text-muted">No requests yet.</div>;
      const rev = r.revisions[r.revisions.length - 1];
      return (<>
        <h6>{r.request_code} | {TYPE[r.type]} | Round {rev?.revision_no}</h6>
        <Table className="action-table" rowKey="stage" pagination={false} size="middle" dataSource={["FINANCE", "LEGAL", "FINAL"].map((s) => rev?.tasks.find((t) => t.stage === s) || { stage: s, status: "WAITING" })}
          columns={[
            { title: "Review step", render: (_, t) => STAGE[t.stage] }, { title: "Assigned reviewer", render: (_, t) => t.assignee_name || "—" },
            { title: "Decision", render: (_, t) => <Pill k={t.status} /> }, { title: "Decision date", render: (_, t) => fmtTime(t.decided_at) }, { title: "Remarks", dataIndex: "remarks" },
          ]} />
        <div className="access-note text-muted mt-2">Final decision stays locked until both current-round reviews are authorized. Approval never grants signing or execution authority.</div>
      </>);
    })() },
    { key: "history", label: "Activity History", children: (<>
      <h6>Activity and decision trail</h6>
      <Table className="action-table" rowKey={(r, i) => i} pagination={{ pageSize: 10, hideOnSinglePage: true }} size="middle" dataSource={history?.items || []} loading={!history}
        columns={[{ title: "Timestamp", render: (_, e) => fmtTime(e.at) }, { title: "Actor", dataIndex: "actor" }, { title: "Action", dataIndex: "action" },
          { title: "Details", render: (_, e) => <span className="access-note">{Object.entries(e.details || {}).filter(([k]) => k !== "code").map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : v}`).join(" · ")}</span> }]} />
      <div className="access-note text-muted mt-2">Contract history is read-only and permission-scoped.</div>
    </>) },
  ];
  return (
    <Page title="Contract Information" sub={c ? `${c.contract_code} · ${c.supplier}` : "One workspace for contract details, documents, revisions, renewals and decisions."}
      extra={c && <Space wrap>
        {acts.includes("RENEW") && <Button type="primary" onClick={() => nav(`/contracts/${id}/new/renewal`)}>Renew Contract</Button>}
        {acts.includes("REVISE") && <Button onClick={() => nav(`/contracts/${id}/new/revision`)}>Initiate Revision</Button>}
        {acts.includes("MODIFY") && <Button onClick={() => nav(`/contracts/${id}/new/change`)}>Modify</Button>}
        {(acts.includes("EDIT_REQUEST") || acts.includes("INITIATE")) && open && <Button type="primary" onClick={() => nav(`/requests/${open.id}`)}>{acts.includes("INITIATE") ? "Initiate request" : "Edit request"}</Button>}
        {acts.includes("AUTHORIZE") && open && <Button type="primary" onClick={() => nav(`/requests/${open.id}/authorize`)}>Authorize</Button>}
        {acts.includes("EXECUTE") && <Button type="primary" onClick={() => setExec(true)}>Record execution</Button>}
      </Space>}>
      <Loading error={err}>{c && <Tabs activeKey={tab} onChange={(k) => setParams({ tab: k })} items={items} />}</Loading>
      {c && open && <ExecuteModal open={exec} c={c} req={open} onClose={() => setExec(false)} onDone={() => { setExec(false); reload(); reloadDocs(); }} />}
    </Page>
  );
}
