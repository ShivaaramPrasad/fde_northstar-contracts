import React, { useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { api, session } from "./api/client.js";
import { Layout } from "./components/Layout.jsx";
import { can } from "./components/common.jsx";
import { Dashboard } from "./pages/Dashboard.jsx";
import { Login } from "./pages/Login.jsx";
import { Audit, Settings } from "./pages/Settings.jsx";
import { ContractPage, Contracts, NewContract, RequestEditor, NewRequest, Authorize } from "./pages/Contracts.jsx";
import { NotificationCenter } from "./pages/Notifications.jsx";
import { Roles, RoleForm, Users, UserForm } from "./pages/Admin.jsx";
import { SupplierForm, SupplierProfile, Suppliers } from "./pages/Suppliers.jsx";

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
  return (
    <Layout user={user} onLogout={() => { session.clear(); setUser(null); }}>
      {(home) => (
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
      )}
    </Layout>
  );
}
