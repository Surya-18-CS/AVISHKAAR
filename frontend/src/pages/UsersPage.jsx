import React, { useEffect, useState } from "react";
import { Shield, UserPlus } from "lucide-react";
import { api } from "../api/client";
import { useToast } from "../context/ToastContext";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { StatusBadge } from "../components/StatusBadge";

export function UsersPage() {
  const { addToast } = useToast();
  const [users, setUsers] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [tab, setTab] = useState("users");
  const [loading, setLoading] = useState(true);
  const emptyForm = { name: "", email: "", password: "", role: "rep", territory: "South - Bengaluru", employee_id: "", phone: "" };
  const [form, setForm] = useState(emptyForm);

  const loadData = () => {
    setLoading(true);
    Promise.all([api.get("/users"), api.get("/audit-logs")])
      .then(([u, logs]) => {
        setUsers(u);
        setAuditLogs(logs);
      })
      .catch((e) => addToast(e.message || "Failed to load users", "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.post("/users", {
        ...form,
        employee_id: form.employee_id || null,
        phone: form.phone || null,
      });
      addToast("User created successfully");
      setForm(emptyForm);
      loadData();
    } catch (err) {
      addToast(err.message, "error");
    }
  };

  const toggleActive = async (u) => {
    try {
      await api.patch(`/users/${u.id}`, { is_active: !u.is_active });
      addToast(`User ${u.email} ${!u.is_active ? "activated" : "deactivated"}`);
      loadData();
    } catch (err) {
      addToast(err.message, "error");
    }
  };

  if (loading) return <LoadingSkeleton rows={5} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-800">Team Accounts & Activity Log</h1>
          <p className="text-sm text-slate-500">Add team members, manage access, and review a log of important account changes.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => setTab("users")} className={`px-4 py-2 text-sm rounded-lg font-medium ${tab === "users" ? "bg-navy-800 text-white" : "bg-white border"}`}>
            Team Members ({users.length})
          </button>
          <button onClick={() => setTab("audit")} className={`px-4 py-2 text-sm rounded-lg font-medium ${tab === "audit" ? "bg-navy-800 text-white" : "bg-white border"}`}>
            Activity Log ({auditLogs.length})
          </button>
        </div>
      </div>

      {tab === "users" ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <form onSubmit={handleCreate} className="card-surface p-5 space-y-3 h-fit">
            <h3 className="font-semibold text-navy-800 flex items-center gap-2 text-sm">
              <UserPlus className="w-4 h-4 text-teal-600" /> Add Team Member
            </h3>
            <input required placeholder="Full Name" value={form.name} onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))} className="w-full px-3 py-2 text-sm border rounded-lg" />
            <input required type="email" placeholder="Work Email" value={form.email} onChange={(e) => setForm((p) => ({ ...p, email: e.target.value }))} className="w-full px-3 py-2 text-sm border rounded-lg" />
            <input required type="password" placeholder="Password (min 6 chars)" value={form.password} onChange={(e) => setForm((p) => ({ ...p, password: e.target.value }))} className="w-full px-3 py-2 text-sm border rounded-lg" />
            <input inputMode="numeric" pattern="[0-9]{4}" maxLength={4} placeholder="Employee ID (4 digits)" value={form.employee_id} onChange={(e) => setForm((p) => ({ ...p, employee_id: e.target.value.replace(/\D/g, "").slice(0, 4) }))} className="w-full px-3 py-2 text-sm border rounded-lg" />
            <input type="tel" placeholder="Phone number" value={form.phone} onChange={(e) => setForm((p) => ({ ...p, phone: e.target.value }))} className="w-full px-3 py-2 text-sm border rounded-lg" />
            <select value={form.role} onChange={(e) => setForm((p) => ({ ...p, role: e.target.value }))} className="w-full px-3 py-2 text-sm border rounded-lg bg-white">
              <option value="rep">Sales Representative</option>
              <option value="manager">Sales Manager</option>
              <option value="admin">Admin</option>
            </select>
            {form.role === "rep" && (
              <input placeholder="Territory (e.g. South - Bengaluru)" value={form.territory} onChange={(e) => setForm((p) => ({ ...p, territory: e.target.value }))} className="w-full px-3 py-2 text-sm border rounded-lg" />
            )}
            <button type="submit" className="w-full py-2 bg-teal-600 text-white text-sm font-medium rounded-lg hover:bg-teal-700">Create Account</button>
          </form>

          <div className="lg:col-span-2 card-surface overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b">
                <tr>
                  <th className="p-3">User</th>
                  <th className="p-3">Employee ID / Contact</th>
                  <th className="p-3">Role</th>
                  <th className="p-3">Territory / Location</th>
                  <th className="p-3">Status</th>
                  <th className="p-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="p-3">
                      <div className="font-semibold text-navy-800">{u.name}</div>
                      <div className="text-xs text-slate-500">{u.email}</div>
                    </td>
                    <td className="p-3 text-xs text-slate-600">
                      <div>{u.employee_id || "—"}</div>
                      <div>{u.phone || "—"}</div>
                    </td>
                    <td className="p-3 capitalize font-medium">{u.role}</td>
                    <td className="p-3 text-xs text-slate-600">
                      <div>{u.territory || "—"}</div>
                      {(u.locality || u.city || u.taluk || u.district || u.state) && (
                        <div className="mt-1">{[u.locality, u.city, u.taluk, u.district, u.state].filter(Boolean).join(", ")}</div>
                      )}
                    </td>
                    <td className="p-3"><StatusBadge status={!u.is_approved ? "Pending Approval" : (u.is_active ? "Available" : "Archived")} /></td>
                    <td className="p-3 text-right">
                      <button onClick={() => toggleActive(u)} className="text-xs text-teal-600 hover:underline">
                        {u.is_active ? "Deactivate" : (!u.is_approved ? "Approve" : "Activate")}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="card-surface overflow-x-auto">
          <div className="px-4 py-3 border-b flex items-center gap-2 font-semibold text-navy-800 text-sm">
            <Shield className="w-4 h-4 text-teal-600" /> Account Activity Log
          </div>
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-500 uppercase border-b">
              <tr>
                <th className="p-3">Timestamp</th>
                <th className="p-3">Actor</th>
                <th className="p-3">Action</th>
                <th className="p-3">Entity</th>
                <th className="p-3">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {auditLogs.map((l) => (
                <tr key={l.id}>
                  <td className="p-3 text-slate-500">{new Date(l.created_at).toLocaleString()}</td>
                  <td className="p-3 font-medium">{l.user_email} ({l.user_role})</td>
                  <td className="p-3 font-semibold text-navy-800">{l.action}</td>
                  <td className="p-3">{l.entity_type} {l.entity_id ? `#${l.entity_id}` : ""}</td>
                  <td className="p-3 text-slate-600">{l.details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
