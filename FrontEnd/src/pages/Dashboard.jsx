import React from "react";
import { Link, useNavigate } from "react-router-dom";
import { Alert, Card, Table } from "antd";
import { api } from "../api/client.js";
import { Pill, fmtDate } from "../components/common.jsx";
import { useLoad } from "../hooks/useLoad.js";

export function Dashboard({ user }) {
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
