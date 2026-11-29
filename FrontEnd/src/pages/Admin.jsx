import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Alert, Button, Checkbox, Form, Input, Radio, Select, Space, Table, message } from "antd";
import { api, errorInfo } from "../api/client.js";
import { Loading, OpIcon, OpRow, Page, Pill, SCOPE, can } from "../components/common.jsx";
import { useLoad } from "../hooks/useLoad.js";

export function Users({ user }) {
  const nav = useNavigate();
  const [q, setQ] = useState({ search: "", working_status: "", record_status: "" });
  const [applied, setApplied] = useState(q);
  const [data, reload, err] = useLoad(() => api.get("/users", applied), [applied]);
  const toggle = async (u) => {
    try { await api.post(`/users/${u.id}/${u.working_status === "ACTIVE" ? "deactivate" : "activate"}`); message.success(u.working_status === "ACTIVE" ? "User deactivated: sign-in is blocked immediately" : "User activated"); reload(); }
    catch (e) { message.error(errorInfo(e).message); }
  };
  return (
    <Page title="User Management" sub="Manage team members and their access." extra={can(user, "USERS.CREATE") && <Button type="primary" className="btn-style" onClick={() => nav("/users/new")}>+ Add User</Button>}>
      <Loading error={err}>
        <div className="search-section mb-3"><Space wrap align="end">
          <div><div className="access-label">Search</div><Input placeholder="Username / name / email" value={q.search} onChange={(e) => setQ({ ...q, search: e.target.value })} onPressEnter={() => setApplied(q)} style={{ width: 240 }} /></div>
          <div><div className="access-label">Working status</div><Select style={{ width: 150 }} value={q.working_status} onChange={(v) => setQ({ ...q, working_status: v })} options={[{ value: "", label: "All statuses" }, { value: "ACTIVE", label: "Active" }, { value: "INACTIVE", label: "Inactive" }]} /></div>
          <Button type="primary" onClick={() => setApplied(q)}>Search</Button>
          <Button onClick={() => { const e = { search: "", working_status: "", record_status: "" }; setQ(e); setApplied(e); }}>Clear</Button>
        </Space></div>
        <Table className="action-table" rowKey="id" dataSource={data?.items || []} loading={!data} pagination={{ pageSize: 10, hideOnSinglePage: true }} size="middle"
          columns={[
            { title: "Username", dataIndex: "username" }, { title: "Full name", dataIndex: "full_name" }, { title: "Role", dataIndex: "role" },
            { title: "Access scope", render: (_, u) => SCOPE[u.access_scope] }, { title: "Working status", render: (_, u) => <Pill k={u.working_status} /> },
            { title: "Credential", render: (_, u) => (u.credential_setup === "DONE" ? "Set" : <Pill k="PENDING" />) },
            { title: "Operation", render: (_, u) => <OpRow><OpIcon label={can(user, "USERS.MODIFY") ? "Modify" : "View"} to={`/users/${u.id}`} />{can(user, "USERS.MODIFY") && u.id !== user.id && <OpIcon label={u.working_status === "ACTIVE" ? "Deactivate" : "Activate"} danger={u.working_status === "ACTIVE"} onClick={() => toggle(u)} />}</OpRow> },
          ]} />
        <div className="access-note text-muted mt-2">Inactive or not-yet-activated accounts cannot access the application. Deactivation blocks the very next request.</div>
      </Loading>
    </Page>
  );
}

export function UserForm({ user }) {
  const { id } = useParams();
  const nav = useNavigate();
  const [form] = Form.useForm();
  const [existing, , loadErr] = useLoad(() => (id ? api.get(`/users/${id}`) : Promise.resolve(null)), [id]);
  const [roles] = useLoad(() => api.get("/roles"));
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (existing) form.setFieldsValue(existing); else form.setFieldsValue({ force_password_change: true }); }, [existing]); // eslint-disable-line
  const roleId = Form.useWatch("role_id", form); // hook must run on every render, not inside the optional chain
  const role = roles?.items.find((r) => r.id === roleId);
  const save = async () => {
    let v;
    try { v = await form.validateFields(); } catch { return; }
    setBusy(true); setErr(null);
    try {
      if (existing) await api.put(`/users/${existing.id}`, { ...v, expected_row_version: existing.row_version });
      else await api.post("/users", v);
      message.success(existing ? "User updated" : "User created (inactive until activated)");
      nav("/users");
    } catch (e) { setErr(errorInfo(e)); } finally { setBusy(false); }
  };
  const readonly = !can(user, existing ? "USERS.MODIFY" : "USERS.CREATE");
  return (
    <Page title={existing ? `User ${existing.username}` : "Add User"} sub="Create an internal account and assign a role.">
      <Loading error={loadErr}>
        {err && <Alert type="error" showIcon className="mb-3" message={err.message} />}
        <Form form={form} layout="vertical" disabled={readonly}>
          <h6>Basic details</h6>
          <div className="row">
            <Form.Item className="col-md-6" name="username" label="Username" rules={[{ required: true }]}><Input disabled={!!existing} /></Form.Item>
            <Form.Item className="col-md-6" name="full_name" label="Full name" rules={[{ required: true }]}><Input /></Form.Item>
            <Form.Item className="col-md-6" name="email" label="Email" rules={[{ required: true, type: "email" }]}><Input /></Form.Item>
            <Form.Item className="col-md-6" name="mobile" label="Mobile"><Input /></Form.Item>
            <Form.Item className="col-md-6" name="employee_id" label="Employee ID"><Input /></Form.Item>
            <Form.Item className="col-md-6" name="department" label="Department (informational)"><Input /></Form.Item>
          </div>
          <h6 className="mt-2">Access and security</h6>
          <div className="row">
            <Form.Item className="col-md-6" name="role_id" label="Role" rules={[{ required: true }]}><Select options={(roles?.items || []).filter((r) => r.working_status === "ACTIVE").map((r) => ({ value: r.id, label: r.role_name }))} /></Form.Item>
            <Form.Item className="col-md-6" label="Effective access scope"><Input disabled value={role ? SCOPE[role.access_scope] : existing ? SCOPE[existing.access_scope] : ""} /></Form.Item>
            {!existing && <Form.Item className="col-md-6" name="temporary_password" label="Temporary password (local demo setup)" extra="Optional. At least 10 characters. Never logged or audited. Leave empty to set credentials later."><Input.Password autoComplete="new-password" /></Form.Item>}
            <Form.Item className="col-md-6" name="force_password_change" label="Force password change"><Radio.Group><Radio value={true}>Yes</Radio><Radio value={false}>No</Radio></Radio.Group></Form.Item>
            {existing && <Form.Item className="col-md-6" label="Working status"><Pill k={existing.working_status} /> <span className="access-note text-muted">credential: {existing.credential_setup === "DONE" ? "set" : "pending"}</span></Form.Item>}
          </div>
        </Form>
        <Space>{!readonly && <Button type="primary" className="btn-style" loading={busy} onClick={save}>{existing ? "Save" : "Create user"}</Button>}<Button onClick={() => nav("/users")}>Cancel</Button></Space>
        <div className="access-note text-muted mt-3">Access scope is inherited from the role; there is no Client or Business Division field. The account stays inactive until a credential exists and an administrator activates it. Never log credentials.</div>
      </Loading>
    </Page>
  );
}

// ------------------------------------------------------------------ roles

export function Roles({ user }) {
  const nav = useNavigate();
  const [q, setQ] = useState({ search: "", access_scope: "" });
  const [applied, setApplied] = useState(q);
  const [data, , err] = useLoad(() => api.get("/roles", applied), [applied]);
  return (
    <Page title="Role Management" sub="Create reusable roles and configure module permissions." extra={can(user, "ROLES.CREATE") && <Button type="primary" className="btn-style" onClick={() => nav("/roles/new")}>+ Add Role</Button>}>
      <Loading error={err}>
        <div className="search-section mb-3"><Space wrap align="end">
          <div><div className="access-label">Role name</div><Input value={q.search} onChange={(e) => setQ({ ...q, search: e.target.value })} onPressEnter={() => setApplied(q)} style={{ width: 220 }} /></div>
          <div><div className="access-label">Access scope</div><Select style={{ width: 180 }} value={q.access_scope} onChange={(v) => setQ({ ...q, access_scope: v })} options={[{ value: "", label: "All" }, ...Object.entries(SCOPE).map(([v, l]) => ({ value: v, label: l }))]} /></div>
          <Button type="primary" onClick={() => setApplied(q)}>Search</Button><Button onClick={() => { const e = { search: "", access_scope: "" }; setQ(e); setApplied(e); }}>Clear</Button>
        </Space></div>
        <Table className="action-table" rowKey="id" dataSource={data?.items || []} loading={!data} pagination={false} size="middle"
          columns={[
            { title: "Role name", dataIndex: "role_name" }, { title: "Description", dataIndex: "description" }, { title: "Access scope", render: (_, r) => SCOPE[r.access_scope] },
            { title: "Review step", render: (_, r) => r.review_stage || "—" }, { title: "Users", dataIndex: "users" }, { title: "Working status", render: (_, r) => <Pill k={r.working_status} /> },
            { title: "Operation", render: (_, r) => <OpRow><OpIcon label={can(user, "ROLES.MODIFY") ? "Modify" : "View"} to={`/roles/${r.id}`} /></OpRow> },
          ]} />
        <div className="access-note text-muted mt-2">Role changes take effect on the very next request of every user holding the role.</div>
      </Loading>
    </Page>
  );
}

const MENUS = [["DASHBOARD", "Dashboard"], ["SUPPLIERS", "Suppliers"], ["CONTRACTS", "Contracts"], ["USERS", "Users"], ["ROLES", "Roles"], ["AUDIT_HISTORY", "Audit History"], ["SETTINGS", "Settings"], ["NOTIFICATION_DELIVERY", "Email delivery"]];
const ACTIONS = ["CREATE", "VIEW", "MODIFY", "INITIATE", "AUTHORIZE", "DELETE", "RENEW", "REVISE", "DOWNLOAD", "EXECUTE", "RETRY"];

export function RoleForm({ user }) {
  const { id } = useParams();
  const nav = useNavigate();
  const [form] = Form.useForm();
  const [role, , loadErr] = useLoad(() => (id ? api.get(`/roles/${id}`) : Promise.resolve(null)), [id]);
  const [catalog] = useLoad(() => api.get("/permissions"));
  const [perms, setPerms] = useState([]);
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (role) { form.setFieldsValue(role); setPerms(role.permissions); } else if (!id) form.setFieldsValue({ access_scope: "OWN_ASSIGNED", working_status: "ACTIVE" }); }, [role]); // eslint-disable-line
  const have = new Set((catalog?.items || []).map((p) => p.code));
  const toggle = (code, on) => setPerms((p) => (on ? [...new Set([...p, code])] : p.filter((x) => x !== code)));
  const all = (on) => setPerms(on ? [...have] : []);
  const save = async () => {
    let v;
    try { v = await form.validateFields(); } catch { return; }
    setBusy(true); setErr(null);
    try {
      if (role) await api.put(`/roles/${role.id}`, { ...v, permissions: perms, expected_row_version: role.row_version });
      else await api.post("/roles", { ...v, permissions: perms });
      message.success("Role saved");
      nav("/roles");
    } catch (e) { setErr(errorInfo(e)); } finally { setBusy(false); }
  };
  const readonly = !can(user, role ? "ROLES.MODIFY" : "ROLES.CREATE");
  return (
    <Page title={role ? `Role: ${role.role_name}` : "Add Role"} sub="Configure module permissions and record access scope.">
      <Loading error={loadErr}>
        {err && <Alert type="error" showIcon className="mb-3" message={err.message} />}
        <Form form={form} layout="vertical" disabled={readonly}>
          <h6>Basic details</h6>
          <div className="row">
            <Form.Item className="col-md-6" name="role_name" label="Role name" rules={[{ required: true }]}><Input /></Form.Item>
            <Form.Item className="col-md-6" name="description" label="Description"><Input /></Form.Item>
            <Form.Item className="col-md-6" name="access_scope" label="Access scope" rules={[{ required: true }]}><Radio.Group>{Object.entries(SCOPE).map(([v, l]) => <Radio key={v} value={v}>{l}</Radio>)}</Radio.Group></Form.Item>
            <Form.Item className="col-md-3" name="review_stage" label="Review step routed to this role" extra="Authorize alone never grants a task."><Select allowClear options={["FINANCE", "LEGAL", "FINAL"].map((v) => ({ value: v, label: v }))} /></Form.Item>
            <Form.Item className="col-md-3" name="working_status" label="Working status"><Select options={[{ value: "ACTIVE", label: "Active" }, { value: "INACTIVE", label: "Inactive" }]} /></Form.Item>
          </div>
        </Form>
        <div className="d-flex justify-content-between align-items-center mb-2"><h6 className="mb-0">Permissions</h6><Space><Button size="small" disabled={readonly} onClick={() => all(true)}>Select All</Button><Button size="small" disabled={readonly} onClick={() => all(false)}>Unselect All</Button></Space></div>
        <Table className="action-table mb-3" rowKey="m" pagination={false} size="small" dataSource={MENUS.map(([m, l]) => ({ m, l }))}
          columns={[{ title: "Menu name", dataIndex: "l" }, ...ACTIONS.map((a) => ({ title: a[0] + a.slice(1).toLowerCase(), align: "center", render: (_, r) => (have.has(`${r.m}.${a}`) ? <Checkbox disabled={readonly} checked={perms.includes(`${r.m}.${a}`)} onChange={(e) => toggle(`${r.m}.${a}`, e.target.checked)} /> : <span className="text-muted">-</span>) }))]} />
        <Space>{!readonly && <Button type="primary" className="btn-style" loading={busy} onClick={save}>{role ? "Save Role" : "Add Role"}</Button>}<Button onClick={() => nav("/roles")}>Cancel</Button></Space>
        <div className="access-note text-muted mt-3">Contract permissions cover renewals, revisions and document access. Authorize also requires an assigned task and segregation of duties. Delete means controlled deactivation, not removal of historical evidence.</div>
      </Loading>
    </Page>
  );
}
