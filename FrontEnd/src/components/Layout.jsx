import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Badge, Button, Dropdown, Menu, Space } from "antd";
import { AuditOutlined, BellOutlined, DashboardOutlined, FileTextOutlined, MenuFoldOutlined, MenuUnfoldOutlined, SafetyCertificateOutlined, SettingOutlined, ShopOutlined, TeamOutlined, UserOutlined } from "@ant-design/icons";
import { api } from "../api/client.js";
import { can, SCOPE } from "./common.jsx";
import { timeAgo } from "../pages/Notifications.jsx";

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

export function Layout({ user, onLogout, children }) {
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
        {typeof children === "function" ? children(home) : children}
      </div></main>
    </>
  );
}
