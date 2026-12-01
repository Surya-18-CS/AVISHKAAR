import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Download, GitMerge, Plus, Search, Trash2 } from "lucide-react";
import { api, downloadBlob } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { Modal } from "../components/Modal";
import { PriorityBadge } from "../components/PriorityBadge";
import { StatusBadge } from "../components/StatusBadge";

export function LeadsPage() {
  const { user } = useAuth();
  const { addToast } = useToast();
  const [searchParams] = useSearchParams();
  const [leads, setLeads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [specialty, setSpecialty] = useState("");
  const [selectedIds, setSelectedIds] = useState([]);
  const [mergeOpen, setMergeOpen] = useState(false);
  const [masterId, setMasterId] = useState(null);

  const fetchLeads = () => {
    setLoading(true);
    const params = new URLSearchParams();
    if (search) params.set("search", search);
    if (status) params.set("status", status);
    if (priority) params.set("priority", priority);
    if (specialty) params.set("specialty", specialty);
    api
      .get(`/leads?${params.toString()}`)
      .then(setLeads)
      .catch((e) => addToast(e.message, "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchLeads();
  }, [status, priority, specialty]);

  const handleExport = async () => {
    try {
      const blob = await api.get("/leads/export/csv");
      downloadBlob(blob, "pharmalead_leads.csv");
      addToast("Leads CSV exported");
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  const handleDelete = async (id, code) => {
    if (!window.confirm(`Delete lead ${code}?`)) return;
    try {
      await api.delete(`/leads/${id}`);
      addToast(`Deleted ${code}`);
      fetchLeads();
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  const toggleSelect = (id) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id]
    );
  };

  const handleMerge = async () => {
    if (!masterId || selectedIds.length < 2) return;
    const dupIds = selectedIds.filter((id) => id !== masterId);
    try {
      await api.post("/leads/merge", {
        master_lead_id: masterId,
        duplicate_lead_ids: dupIds,
      });
      addToast("Duplicate leads consolidated into master record");
      setMergeOpen(false);
      setSelectedIds([]);
      fetchLeads();
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  const canManage = user?.role === "admin" || user?.role === "manager";

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-800">All Leads</h1>
          <p className="text-sm text-slate-500">Browse all customer inquiries, priority ratings, contact permissions, and merge duplicates.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {canManage && selectedIds.length >= 2 && (
            <button
              onClick={() => {
                setMasterId(selectedIds[0]);
                setMergeOpen(true);
              }}
              className="inline-flex items-center gap-1.5 px-3 py-2 bg-amber-600 hover:bg-amber-700 text-white text-sm font-medium rounded-lg"
            >
              <GitMerge className="w-4 h-4" />
              Merge Duplicates ({selectedIds.length})
            </button>
          )}
          <button
            onClick={handleExport}
            className="inline-flex items-center gap-1.5 px-3 py-2 bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 text-sm font-medium rounded-lg"
          >
            <Download className="w-4 h-4" />
            Export CSV
          </button>
          <Link
            to="/leads/new"
            className="inline-flex items-center gap-1.5 px-4 py-2 bg-teal-600 hover:bg-teal-700 text-white text-sm font-medium rounded-lg"
          >
            <Plus className="w-4 h-4" />
            Add Lead
          </Link>
        </div>
      </div>

      {/* Filters */}
      <div className="card-surface p-4 flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && fetchLeads()}
            placeholder="Search by contact, hospital, email, product..."
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-teal-500"
          />
        </div>
        <select value={status} onChange={(e) => setStatus(e.target.value)} className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white">
          <option value="">All Statuses</option>
          {["New", "Qualified", "Contacted", "Converted", "Unqualified"].map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <select value={priority} onChange={(e) => setPriority(e.target.value)} className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white">
          <option value="">All Priorities</option>
          {["High", "Medium", "Low"].map((p) => (
            <option key={p} value={p}>{p}</option>
          ))}
        </select>
        <select value={specialty} onChange={(e) => setSpecialty(e.target.value)} className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white">
          <option value="">All Specialties</option>
          {["Oncology", "Cardiology", "Diagnostics", "Vaccines", "Immunology", "Neurology", "General Medicine"].map((sp) => (
            <option key={sp} value={sp}>{sp}</option>
          ))}
        </select>
        <button onClick={fetchLeads} className="px-4 py-2 bg-navy-800 text-white text-sm rounded-lg hover:bg-navy-700">
          Apply
        </button>
      </div>

      {loading ? (
        <LoadingSkeleton rows={6} />
      ) : (
        <div className="card-surface overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                {canManage && <th className="p-3 w-8"></th>}
                <th className="p-3">Organization & Contact</th>
                <th className="p-3">Specialty & Product</th>
                <th className="p-3">Region & Source</th>
                <th className="p-3">Lead Score</th>
                <th className="p-3">Urgency & Stage</th>
                <th className="p-3">Assigned Rep</th>
                <th className="p-3">Permission</th>
                <th className="p-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {leads.length === 0 ? (
                <tr>
                  <td colSpan={9} className="p-8 text-center text-slate-500">No leads match your filters.</td>
                </tr>
              ) : (
                leads.map((l) => (
                  <tr key={l.id} className="hover:bg-slate-50/80">
                    {canManage && (
                      <td className="p-3">
                        <input
                          type="checkbox"
                          checked={selectedIds.includes(l.id)}
                          onChange={() => toggleSelect(l.id)}
                          className="rounded border-slate-300"
                        />
                      </td>
                    )}
                    <td className="p-3">
                      <Link to={`/leads/${l.id}`} className="font-semibold text-navy-800 hover:text-teal-600">
                        {l.organization_name}
                      </Link>
                      <div className="text-xs text-slate-500">
                        {l.lead_code} • {l.contact_name} ({l.lead_type})
                      </div>
                    </td>
                    <td className="p-3">
                      <div className="font-medium text-slate-800">{l.specialty}</div>
                      <div className="text-xs text-slate-500 truncate max-w-[200px]">{l.product_interest}</div>
                    </td>
                    <td className="p-3">
                      <div className="text-slate-800">{l.territory}</div>
                      <div className="text-xs text-slate-500">{l.lead_source}</div>
                    </td>
                    <td className="p-3">
                      <div className="font-bold text-navy-800">{l.score}/100</div>
                      <div className="text-xs text-teal-600">{l.ml_conversion_probability}% Likely to Close</div>
                    </td>
                    <td className="p-3 space-y-1">
                      <div><PriorityBadge priority={l.priority} /></div>
                      <div><StatusBadge status={l.status} /></div>
                    </td>
                    <td className="p-3 text-xs">
                      {l.assigned_rep_name ? (
                        <span className="font-medium text-slate-800">{l.assigned_rep_name}</span>
                      ) : (
                        <span className="text-amber-600 font-medium">Needs a Rep</span>
                      )}
                    </td>
                    <td className="p-3"><StatusBadge status={l.consent_status} /></td>
                    <td className="p-3 text-right space-x-2">
                      <Link to={`/leads/${l.id}`} className="text-xs font-medium text-teal-600 hover:underline">
                        View
                      </Link>
                      {canManage && (
                        <button onClick={() => handleDelete(l.id, l.lead_code)} className="text-slate-400 hover:text-red-600 align-middle">
                          <Trash2 className="w-4 h-4 inline" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={mergeOpen} onClose={() => setMergeOpen(false)} title="Merge Duplicate Contacts">
        <div className="space-y-4 text-sm">
          <p className="text-slate-600">Choose the main contact record to keep. Notes, history, and activity from the duplicates will be combined into it.</p>
          <div className="space-y-2">
            {leads
              .filter((l) => selectedIds.includes(l.id))
              .map((l) => (
                <label key={l.id} className="flex items-center gap-3 p-3 rounded-lg border border-slate-200 cursor-pointer">
                  <input
                    type="radio"
                    name="masterLead"
                    checked={masterId === l.id}
                    onChange={() => setMasterId(l.id)}
                  />
                  <div>
                    <div className="font-semibold text-navy-800">{l.lead_code} — {l.organization_name}</div>
                    <div className="text-xs text-slate-500">{l.contact_name} • {l.email} • Score {l.score}</div>
                  </div>
                </label>
              ))}
          </div>
          <div className="flex justify-end gap-2">
            <button onClick={() => setMergeOpen(false)} className="px-4 py-2 text-sm border rounded-lg">Cancel</button>
            <button onClick={handleMerge} className="px-4 py-2 text-sm bg-navy-800 text-white rounded-lg">Merge Duplicates</button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
