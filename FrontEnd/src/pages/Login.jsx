import React, { useState } from "react";
import { Button, Form, Input } from "antd";
import { api, errorText, session } from "../api/client.js";
import { can } from "../components/common.jsx";

export function Login({ onLogin }) {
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
