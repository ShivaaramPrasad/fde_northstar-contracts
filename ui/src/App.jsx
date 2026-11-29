import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { Alert, Badge, Button, Card, Dropdown, Form, Input, Menu, Space, Table } from "antd";
import {
  AuditOutlined, BellOutlined, DashboardOutlined, FileTextOutlined, MenuFoldOutlined, MenuUnfoldOutlined, SafetyCertificateOutlined, SettingOutlined,
  ShopOutlined, TeamOutlined, UserOutlined,
} from "@ant-design/icons";
import { api, errorText, session } from "./api.js";
import { Pill, can, fmtDate, useLoad, SCOPE } from "./common.jsx";
import { SupplierForm, SupplierProfile, Suppliers } from "./Suppliers.jsx";
import { ContractPage, Contracts, NewContract, RequestEditor, NewRequest, Authorize } from "./Contracts.jsx";
import { Roles, RoleForm, Users, UserForm } from "./Admin.jsx";
import { Audit, Settings } from "./Settings.jsx";
import { NotificationCenter, timeAgo } from "./Notifications.jsx";

function Login({ onLogin }) {
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (v) => {
    setBusy(true); setErr("");
    try { const r = await api.post("/auth/login", v); session.set(r); onLogin(r.user); } catch (e) { setErr(errorText(e)); } finally { setBusy(false); }
  };
  return (
    <div className="login-wrap"><div className="login-card">
      <div className="login-brand"><span className="brand-mark brand-mark-lg">N</span>Northstar CLM</div>
      <div className="login-hello">Supplier &amp; Contract Lifecycle Management<br /><span className="text-muted">One supplier master. One trusted contract record. Controlled renewals. Accountable decisions.</span></div>
      <h6 className="mt-3">Sign in</h6>
      <div className="access-note text-muted mb-2">Use your authorized Northstar account.</div>
      {err && <div className="login-error" role="alert">{err}</div>}
      <Form layout="vertical" onFinish={submit} initialValues={{ username: "procurement01" }}>
        <Form.Item name="username" label="Username" rules={[{ required: true }]}><Input autoFocus autoComplete="username" /></Form.Item>
        <Form.Item name="password" label="Password" rules={[{ required: true }]}><Input.Password autoComplete="current-password" /></Form.Item>
        <Button type="primary" htmlType="submit" block loading={busy} className="btn-style">Sign in</Button>
      </Form>
      <div className="access-note mt-3 text-muted">Forgot password? Contact your administrator. Only authorized, active accounts can sign in.</div>
      <div className="access-note mt-2 text-muted">Demo users (password Northstar#2026): procurement01, procurement02, finance01, finance02, legal01, business01, contracts01, manager01, auditor01, admin.maker</div>
    </div></div>
  );
}

function Dashboard({ user }) {
  const nav = useNavigate();
  const [d, , err] = useLoad(() => api.get("/dashboard/summary", { window_days: 30 }));
  if (err) return <Alert type="error" message={err} showIcon />;
  if (!d) return null;
  const cell = (label, value, sub, to) => (
    <div className="stat-cell" onClick={() => to && nav(to)}>
      <div><div className="stat-label">{label}</div><div className="stat-value">{value}</div><div className="access-note text-muted">{sub}</div></div>
    </div>
  );
  return (
    <>
      <Card className="customer-details mb-3"><div className="stat-strip">
        {cell("Active suppliers", d.active_suppliers, "Supplier directory", "/suppliers")}
        {cell("Active contracts", d.active_contracts, "Effective agreements", "/contracts")}
        {cell("Due renewals", d.due_renewals, `Notice within ${d.window_days} days`, "/contracts?due=true")}
        {cell("Overdue notices", d.overdue_notices, "Action required", "/contracts?due=true")}
      </div></Card>
      <Card className="customer-details mb-3">
        <h6>Upcoming notice deadlines</h6>
        <Table className="action-table" rowKey="id" dataSource={d.upcoming} pagination={false} size="middle" locale={{ emptyText: "No notice deadlines in the window" }}
          columns={[
            { title: "Contract / supplier", render: (_, c) => <Link to={`/contracts/${c.id}`}>{c.contract_code} / {c.supplier}</Link> },
            { title: "Notice deadline", render: (_, c) => fmtDate(c.notice_deadline) },
            { title: "Owner", dataIndex: "owner_name" },
            { title: "Indicator", render: (_, c) => <Pill k={c.indicator} /> },
          ]} />
      </Card>
      <Card className="customer-details">
        <h6>My work queue</h6><div className="text-muted mb-2">Hello {user.full_name.split(" ")[0]}. Counts follow your permissions and record access.</div>
        <div className="stat-strip">
          {cell("Open requests", d.my_open_requests, "Draft, initiated or returned", "/contracts")}
          {cell("Assigned reviews", d.my_pending_reviews, "Open Contracts: my reviews", "/contracts?my_reviews=true")}
          {cell("Returned requests", d.my_returned_requests, "Correct and re-initiate", "/contracts?record_status=RETURNED")}
        </div>
      </Card>
    </>
  );
}

const TITLES = { "/": "Dashboard", "/suppliers": "Suppliers", "/contracts": "Contracts", "/requests": "Contracts", "/users": "Users", "/roles": "Roles", "/audit": "Audit History", "/settings": "Settings", "/notifications": "Notifications" };

function Bell({ user }) {
  const nav = useNavigate();
  const [count, setCount] = useState(0);
  const [items, setItems] = useState([]);
  const [open, setOpen] = useState(false);
  const refresh = useCallback(() => api.get("/notifications/unread-count").then((r) => setCount(r.count)).catch(() => {}), []);
  useEffect(() => { refresh(); const t = setInterval(refresh, 30000); return () => clearInterval(t); }, [refresh]);
  const load = async (o) => {
    setOpen(o);
    if (o) { try { setItems((await api.get("/notifications", { size: 4 })).items); } catch { /* the page still works */ } }
  };
  const openOne = async (n) => {
    setOpen(false);
    try { await api.put(`/notifications/${n.id}/read`); } catch { /* ignore */ }
    refresh();
    if (n.action_url) nav(n.action_url);
  };
  const readAll = async () => { await api.put("/notifications/read-all"); refresh(); setItems(items.map((n) => ({ ...n, read_at: n.read_at || "now" }))); };
  const panel = (
    <div className="bell-panel">
      <div className="d-flex justify-content-between align-items-center bell-head"><strong>Notifications</strong><Button type="link" size="small" onClick={readAll}>Mark all as read</Button></div>
      {items.length === 0 && <div className="bell-empty text-muted">No notifications</div>}
      {items.map((n) => (
        <div key={n.id} role="button" tabIndex={0} className={`bell-item ${n.read_at ? "" : "unread"}`} onClick={() => openOne(n)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openOne(n); } }}>
          <div className="bell-title">{n.title}</div>
          <div className="access-note text-muted">{n.contract_code ? `${n.contract_code} / ${n.supplier}` : ""}</div>
          <div className="access-note text-muted">{timeAgo(n.created_at)}</div>
        </div>
      ))}
      <div className="bell-foot"><Link to="/notifications" onClick={() => setOpen(false)}>View all notifications</Link></div>
    </div>
  );
  return (
    <Dropdown overlay={panel} trigger={["click"]} open={open} onOpenChange={load} placement="bottomRight">
      <span className="bell-btn" role="button" tabIndex={0} aria-haspopup="true" aria-label={count ? `Notifications, ${count} unread` : "Notifications"} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); load(!open); } }}><Badge count={count} size="small" overflowCount={99}><BellOutlined style={{ fontSize: 20 }} /></Badge></span>
    </Dropdown>
  );
}

function Shell({ user, onLogout }) {
  const [collapsed, setCollapsed] = useState(() => window.innerWidth < 1024);
  const nav = useNavigate();
  const loc = useLocation();
  const mainRef = useRef(null);
  const base = "/" + (loc.pathname.split("/")[1] || "");
  const key = base === "/requests" ? "/contracts" : base === "/notifications" ? "" : base;
  const workspace = [
    { key: "/", icon: <DashboardOutlined />, label: "Dashboard", show: can(user, "DASHBOARD.VIEW") },
    { key: "/suppliers", icon: <ShopOutlined />, label: "Suppliers", show: can(user, "SUPPLIERS.VIEW") },
    { key: "/contracts", icon: <FileTextOutlined />, label: "Contracts", show: can(user, "CONTRACTS.VIEW") },
  ].filter((i) => i.show);
  const admin = [
    { key: "/users", icon: <TeamOutlined />, label: "Users", show: can(user, "USERS.VIEW") },
    { key: "/roles", icon: <SafetyCertificateOutlined />, label: "Roles", show: can(user, "ROLES.VIEW") },
    { key: "/audit", icon: <AuditOutlined />, label: "Audit History", show: can(user, "AUDIT_HISTORY.VIEW") },
    { key: "/settings", icon: <SettingOutlined />, label: "Settings", show: can(user, "SETTINGS.VIEW") },
  ].filter((i) => i.show);
  const items = [
    { type: "group", label: collapsed ? "" : "WORKSPACE", children: workspace },
    ...(admin.length ? [{ type: "group", label: collapsed ? "" : "ADMINISTRATION", children: admin }] : []),
  ];
  useEffect(() => {
    document.title = `${TITLES[base] || "Northstar"} · Northstar CLM`;
    mainRef.current?.focus({ preventScroll: true }); // keyboard and screen-reader users land on the new page, not the sidebar
    window.scrollTo(0, 0);
  }, [loc.pathname]); // eslint-disable-line
  useEffect(() => {
    const onResize = () => { if (window.innerWidth < 1024) setCollapsed(true); };
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);
  const home = workspace[0]?.key || admin[0]?.key || "/notifications";
  return (
    <>
      <a className="skip-link" href="#main">Skip to main content</a>
      <nav aria-label="Main" className={`left-section ${collapsed ? "collapsed" : ""}`}>
        <div className="brand"><span className="brand-mark">N</span>{!collapsed && <span>Northstar CLM<div className="brand-sub">Enterprise workspace</div></span>}</div>
        <Menu mode="inline" inlineCollapsed={collapsed} selectedKeys={[key]} items={items} onClick={(i) => nav(i.key)} />
      </nav>
      <header className={`top-banner ${collapsed ? "collapsed" : ""}`}>
        <div className="top-left">
          <button type="button" className="collapse-btn" aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-expanded={!collapsed} onClick={() => setCollapsed(!collapsed)}>{collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}</button>
          <nav className="crumbs" aria-label="Breadcrumb"><Link to={home}>Home</Link><span className="crumb-sep">/</span><span className="crumb-current">{TITLES[base] || "Northstar"}</span></nav>
        </div>
        <Space size="middle">
          <Bell user={user} />
          <div className="user-chip"><UserOutlined className="user-avatar" /><div><div className="user-name">{user.full_name}</div><div className="user-sub">{user.role} · {SCOPE[user.access_scope]}</div></div></div>
          <Button onClick={onLogout}>Sign out</Button>
        </Space>
      </header>
      <main id="main" ref={mainRef} tabIndex={-1} className={`render-section ${collapsed ? "collapsed" : ""}`}><div className="render-inner">
        <Routes>
          <Route path="/" element={can(user, "DASHBOARD.VIEW") ? <Dashboard user={user} /> : <Navigate to={home} replace />} />
          <Route path="/suppliers" element={<Suppliers user={user} />} />
          <Route path="/suppliers/new" element={<SupplierForm user={user} />} />
          <Route path="/suppliers/:id" element={<SupplierProfile user={user} />} />
          <Route path="/suppliers/:id/edit" element={<SupplierForm user={user} />} />
          <Route path="/contracts" element={<Contracts user={user} />} />
          <Route path="/contracts/new" element={<NewContract user={user} />} />
          <Route path="/contracts/:id" element={<ContractPage user={user} />} />
          <Route path="/contracts/:id/new/:type" element={<NewRequest user={user} />} />
          <Route path="/requests/:id" element={<RequestEditor user={user} />} />
          <Route path="/requests/:id/authorize" element={<Authorize user={user} />} />
          <Route path="/users" element={<Users user={user} />} />
          <Route path="/users/new" element={<UserForm user={user} />} />
          <Route path="/users/:id" element={<UserForm user={user} />} />
          <Route path="/roles" element={<Roles user={user} />} />
          <Route path="/roles/new" element={<RoleForm user={user} />} />
          <Route path="/roles/:id" element={<RoleForm user={user} />} />
          <Route path="/audit" element={<Audit user={user} />} />
          <Route path="/settings" element={<Settings user={user} />} />
          <Route path="/notifications" element={<NotificationCenter user={user} />} />
          <Route path="*" element={<Navigate to={home} replace />} />
        </Routes>
      </div></main>
    </>
  );
}

export default function App() {
  const [user, setUser] = useState(() => session.get()?.user || null);
  useEffect(() => {
    if (user) api.get("/auth/me").then((u) => { setUser(u); const s = session.get(); if (s) session.set({ ...s, user: u }); }).catch(() => { session.clear(); setUser(null); });
  }, []); // eslint-disable-line
  // a 401 anywhere (expired session, deactivated account) returns to the sign-in page
  useEffect(() => {
    const id = setInterval(() => { if (user && !session.get()) setUser(null); }, 1000);
    return () => clearInterval(id);
  }, [user]);
  if (!user) return <Login onLogin={setUser} />;
  return <Shell user={user} onLogout={() => { session.clear(); setUser(null); }} />;
}
