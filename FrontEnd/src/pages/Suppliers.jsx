import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Alert, Button, Form, Input, Modal, Select, Space, Table, message } from "antd";
import { api, errorInfo } from "../api/client.js";
import { Field, Loading, OpIcon, OpRow, Page, Pager, Pill, can, fmtDate } from "../components/common.jsx";
import { useLoad } from "../hooks/useLoad.js";

const COUNTRIES = { IN: "India", GB: "United Kingdom", US: "United States", IE: "Ireland", AE: "United Arab Emirates", SG: "Singapore", DE: "Germany" };

export function Suppliers({ user }) {
  const nav = useNavigate();
  const [q, setQ] = useState({ search: "", category: "", status: "" });
  const [applied, setApplied] = useState(q);
  const [page, setPage] = useState(1);
  const [lookups] = useLoad(() => api.get("/lookups"));
  const [data, , err] = useLoad(() => api.get("/suppliers", { ...applied, page, size: 10 }), [applied, page]);
  const search = () => { setPage(1); setApplied(q); };
  return (
    <Page title="Supplier Management" sub="Register and maintain a unique supplier master."
      extra={can(user, "SUPPLIERS.CREATE") && <Button type="primary" className="btn-style" onClick={() => nav("/suppliers/new")}>+ Add Supplier</Button>}>
      <Loading error={err}>
        <div className="search-section mb-3">
          <Space wrap align="end">
            <div><div className="access-label">Search</div><Input placeholder="Name / ID / registration" value={q.search} onChange={(e) => setQ({ ...q, search: e.target.value })} onPressEnter={search} style={{ width: 240 }} /></div>
            <div><div className="access-label">Category</div><Select style={{ width: 180 }} value={q.category} onChange={(v) => setQ({ ...q, category: v })} options={[{ value: "", label: "All categories" }, ...(lookups?.categories || []).map((c) => ({ value: c, label: c }))]} /></div>
            <div><div className="access-label">Working status</div><Select style={{ width: 160 }} value={q.status} onChange={(v) => setQ({ ...q, status: v })} options={[{ value: "", label: "All statuses" }, { value: "ACTIVE", label: "Active" }, { value: "INACTIVE", label: "Inactive" }]} /></div>
            <Button type="primary" onClick={search}>Search</Button>
            <Button onClick={() => { const e = { search: "", category: "", status: "" }; setQ(e); setApplied(e); setPage(1); }}>Clear</Button>
          </Space>
        </div>
        <Table className="action-table" rowKey="id" dataSource={data?.items || []} pagination={false} size="middle" loading={!data}
          columns={[
            { title: "Supplier ID", dataIndex: "supplier_code" },
            { title: "Legal name", render: (_, s) => <Link to={`/suppliers/${s.id}`}>{s.legal_name}</Link> },
            { title: "Category", dataIndex: "category" },
            { title: "Country", render: (_, s) => COUNTRIES[s.country] || s.country },
            { title: "Contracts", dataIndex: "contract_count" },
            { title: "Status", render: (_, s) => <Pill k={s.working_status} /> },
            { title: "Operation", render: (_, s) => <OpRow><OpIcon label="View" to={`/suppliers/${s.id}`} />{can(user, "SUPPLIERS.MODIFY") && <OpIcon label="Edit" to={`/suppliers/${s.id}/edit`} />}</OpRow> },
          ]} />
        <Pager page={page} size={10} total={data?.total || 0} onChange={setPage} />
        <div className="access-note text-muted mt-2">Duplicate prevention applies on create and update; inactive supplier records remain searchable to authorized users.</div>
      </Loading>
    </Page>
  );
}

export function SupplierForm({ user }) {
  const { id } = useParams();
  const nav = useNavigate();
  const [form] = Form.useForm();
  const [lookups] = useLoad(() => api.get("/lookups"));
  const [existing, , loadErr] = useLoad(() => (id ? api.get(`/suppliers/${id}`) : Promise.resolve(null)), [id]);
  const [check, setCheck] = useState({ duplicates: [], similar: [] });
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (existing) form.setFieldsValue(existing); else if (!id) form.setFieldsValue({ country: "IN", owner_id: user.id }); }, [existing]); // eslint-disable-line

  const live = async () => {
    const v = form.getFieldsValue();
    if (!v.legal_name) return setCheck({ duplicates: [], similar: [] });
    try { setCheck(await api.post("/suppliers/check", { legal_name: v.legal_name, country: v.country, registration_id: v.registration_id, exclude_id: existing?.id })); } catch { /* saving reports it */ }
  };
  const save = async (ack = false) => {
    let v;
    try { v = await form.validateFields(); } catch { return; }
    setBusy(true); setErr(null);
    try {
      const body = { ...v, duplicate_warning_ack: ack };
      if (existing) await api.put(`/suppliers/${existing.id}`, { ...body, expected_row_version: existing.row_version });
      else await api.post("/suppliers", body);
      message.success(existing ? "Supplier updated" : "Supplier registered");
      nav("/suppliers");
    } catch (e) {
      const d = errorInfo(e);
      if (d.code === "POTENTIAL_DUPLICATE") {
        Modal.confirm({ title: "A similar supplier exists", content: `${d.similar.map((s) => s.legal_name).join(", ")}. Confirm you have verified it is a different company.`, okText: "It is different: save", onOk: () => save(true) });
      } else setErr(d);
    } finally { setBusy(false); }
  };
  const readonly = !!id && !can(user, "SUPPLIERS.MODIFY");
  return (
    <Page title={existing ? `Edit ${existing.supplier_code}` : "Add Supplier"} sub="Capture essential identity and contact details.">
      <Loading error={loadErr}>
        {err && <Alert type="error" showIcon className="mb-3" message={err.message} description={err.duplicate_of?.id ? <Link to={`/suppliers/${err.duplicate_of.id}`}>Open the existing record</Link> : null} />}
        {check.duplicates.length > 0 && <Alert type="error" showIcon className="mb-3" message="Duplicate detected" description={check.duplicates.map((d) => `${d.legal_name}${d.supplier_code ? ` (${d.supplier_code})` : ""}: ${d.reasons.join(", ")}`).join("; ") + ". No additional supplier can be created."} />}
        {!check.duplicates.length && check.similar.length > 0 && <Alert type="warning" showIcon className="mb-3" message="A similar supplier name exists" description={`${check.similar.map((s) => s.legal_name).join(", ")}. You will be asked to confirm before saving.`} />}
        <Form form={form} layout="vertical" disabled={readonly} onValuesChange={(c) => { if ("legal_name" in c || "registration_id" in c || "country" in c) live(); }}>
          <h6>Company information</h6>
          <div className="row">
            <Form.Item className="col-md-6" name="legal_name" label="Legal supplier name" rules={[{ required: true }]}><Input /></Form.Item>
            <Form.Item className="col-md-6" name="category" label="Category" rules={[{ required: true }]}><Select options={(lookups?.categories || []).map((c) => ({ value: c, label: c }))} /></Form.Item>
            <Form.Item className="col-md-6" name="country" label="Country" rules={[{ required: true }]}><Select options={Object.entries(COUNTRIES).map(([v, l]) => ({ value: v, label: l }))} /></Form.Item>
            <Form.Item className="col-md-6" name="registration_id" label="Registration ID" rules={[{ required: true }]}><Input /></Form.Item>
            <Form.Item className="col-md-6" name="tax_id" label="Tax registration number"><Input placeholder="GST / VAT / TIN if applicable" /></Form.Item>
            <Form.Item className="col-md-6" label="Supplier code"><Input disabled value={existing?.supplier_code || "System generated"} /></Form.Item>
          </div>
          <h6 className="mt-2">Contact and address</h6>
          <div className="row">
            <Form.Item className="col-md-6" name="contact_name" label="Contact person" rules={[{ required: true }]}><Input /></Form.Item>
            <Form.Item className="col-md-6" name="email" label="Email" rules={[{ required: true, type: "email" }]}><Input /></Form.Item>
            <Form.Item className="col-md-6" name="phone" label="Phone" rules={[{ required: true }]}><Input /></Form.Item>
            <Form.Item className="col-md-6" name="owner_id" label="Supplier owner" rules={[{ required: true }]}><Select showSearch optionFilterProp="label" options={(lookups?.owners || []).map((o) => ({ value: o.id, label: `${o.full_name} (${o.username})` }))} /></Form.Item>
            <Form.Item className="col-12" name="address" label="Registered address" rules={[{ required: true }]}><Input.TextArea rows={2} /></Form.Item>
          </div>
        </Form>
        <Space>
          {!readonly && <Button type="primary" className="btn-style" loading={busy} onClick={() => save(false)}>{existing ? "Save Supplier" : "Register Supplier"}</Button>}
          <Button onClick={() => nav("/suppliers")}>Cancel</Button>
        </Space>
        <div className="access-note text-muted mt-3">Uniqueness: country + normalized registration ID, and the normalized legal name. Similar names trigger a manual verification warning.</div>
      </Loading>
    </Page>
  );
}

export function SupplierProfile({ user }) {
  const { id } = useParams();
  const nav = useNavigate();
  const [s, reload, err] = useLoad(() => api.get(`/suppliers/${id}`), [id]);
  const deactivate = () => Modal.confirm({
    title: "Deactivate this supplier?", content: "It stays searchable and its contracts are kept, but no new contract can be created for it.", okText: "Deactivate",
    onOk: async () => { try { await api.post(`/suppliers/${id}/deactivate`, { expected_row_version: s.row_version }); message.success("Supplier deactivated"); reload(); } catch (e) { message.error(errorInfo(e).message); } },
  });
  return (
    <Page title="Supplier Profile" sub="View the master record and linked agreements."
      extra={s && <Space>{can(user, "SUPPLIERS.MODIFY") && s.working_status === "ACTIVE" && <Button danger onClick={deactivate}>Deactivate</Button>}{can(user, "SUPPLIERS.MODIFY") && <Button type="primary" onClick={() => nav(`/suppliers/${id}/edit`)}>Edit Supplier</Button>}</Space>}>
      <Loading error={err}>
        {s && (<>
          <h6>Supplier information</h6>
          <div className="info-grid mb-3">
            <Field label="Supplier ID">{s.supplier_code}</Field><Field label="Legal name">{s.legal_name}</Field><Field label="Status"><Pill k={s.working_status} /></Field>
            <Field label="Registration ID">{s.registration_id}</Field><Field label="Country">{COUNTRIES[s.country] || s.country}</Field><Field label="Category">{s.category}</Field>
            <Field label="Contact">{s.contact_name}</Field><Field label="Email">{s.email}</Field><Field label="Phone">{s.phone}</Field>
            <Field label="Owner">{s.owner_name}</Field><Field label="Tax ID">{s.tax_id}</Field><Field label="Address">{s.address}</Field>
          </div>
          <h6>Associated contracts</h6>
          <Table className="action-table" rowKey="id" dataSource={s.contracts} pagination={false} size="middle" locale={{ emptyText: "No contracts you can access" }}
            columns={[
              { title: "Contract ID", render: (_, c) => <Link to={`/contracts/${c.id}`}>{c.contract_code}</Link> },
              { title: "Title", dataIndex: "title" },
              { title: "Expiry", render: (_, c) => fmtDate(c.expiry_date) },
              { title: "Notice deadline", render: (_, c) => fmtDate(c.notice_deadline) },
              { title: "Status", render: (_, c) => <Pill k={c.working_status} /> },
            ]} />
          <div className="access-note text-muted mt-2">Supplier changes are audited. Deactivation does not remove the supplier or its existing contracts.</div>
        </>)}
      </Loading>
    </Page>
  );
}
