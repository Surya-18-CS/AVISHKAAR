import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, GitBranch, Sparkles, UserCheck } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { PriorityBadge } from "../components/PriorityBadge";
import { StatusBadge } from "../components/StatusBadge";

export function AssignmentsPage() {
  const { user } = useAuth();
  const { addToast } = useToast();
  const [leads, setLeads] = useState([]);
  const [reps, setReps] = useState([]);
  const [selectedLead, setSelectedLead] = useState(null);
  const [candidates, setCandidates] = useState([]);
  const [history, setHistory] = useState([]);
  const [batchResult, setBatchResult] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadAll = () => {
    setLoading(true);
    Promise.all([api.get("/leads"), api.get("/assignments/history"), api.get("/representatives")])
      .then(([ls, hist, repList]) => {
        setLeads(ls);
        setHistory(hist);
        setReps(repList);
        const firstUnassigned = ls.find((l) => !l.assigned_rep_id) || ls[0];
        if (firstUnassigned) selectLeadForMatching(firstUnassigned);
      })
      .catch((e) => addToast(e.message || "Failed to load assignments", "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadAll();
  }, []);

  const selectLeadForMatching = async (lead) => {
    setSelectedLead(lead);
    try {
      const res = await api.get(`/assignments/recommendations/${lead.id}`);
      setCandidates(res.candidates || []);
    } catch (e) {
      setCandidates([]);
      addToast(e.message || "Failed to load representative recommendations", "error");
    }
  };

  const handleAssign = async (repId, auto = false) => {
    if (!selectedLead) return;
    try {
      if (auto) {
        const res = await api.post(`/assignments/auto/${selectedLead.id}`, {});
        addToast(res.message);
      } else {
        const res = await api.post("/assignments/manual", { lead_id: selectedLead.id, rep_id: repId });
        addToast(res.message);
      }
      loadAll();
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  if (loading) return <LoadingSkeleton rows={6} />;

  const canAssign = user?.role === "admin" || user?.role === "manager";
  const onLeaveReps = reps.filter((r) => r.availability === "On Leave");

  const handleBulkHighPriority = async () => {
    try {
      const res = await api.post("/assignments/assign-high-priority", {});
      setBatchResult(res);
      addToast(`Processed ${res.total_processed} high-priority lead(s): ${res.assigned_count} assigned, ${res.handover_count} leave handovers.`);
      loadAll();
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-800">Assign Leads to Team</h1>
          <p className="text-sm text-slate-500">Pair each inquiry with the right sales rep based on region, specialty, and current workload.</p>
        </div>
        {canAssign && (
          <button
            onClick={handleBulkHighPriority}
            className="inline-flex items-center gap-2 px-4 py-2 bg-navy-800 hover:bg-navy-700 text-white text-sm font-medium rounded-lg"
          >
            <Sparkles className="w-4 h-4 text-teal-300" />
            Auto-Assign Urgent Leads & Cover Leave
          </button>
        )}
      </div>

      {onLeaveReps.length > 0 && (
        <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start gap-2.5 text-sm text-amber-900">
            <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold">
                {onLeaveReps.length} Team Member(s) Currently On Leave
              </div>
              <div className="text-xs text-amber-800 mt-0.5">
                {onLeaveReps.map((r) => `${r.name} (${r.territory})`).join(" • ")} — excluded from new assignments; open leads are reassigned by location, skill, priority, and workload.
              </div>
            </div>
          </div>
          <Link to="/representatives" className="text-xs font-semibold text-navy-800 underline">
            Update Availability
          </Link>
        </div>
      )}

      {batchResult && (batchResult.assignments?.length > 0 || batchResult.unassigned_leads?.length > 0) && (
        <div className="card-surface p-4 space-y-2 border-l-4 border-l-teal-600">
          <div className="font-semibold text-sm text-navy-800">
            High-Priority Assignment & Leave Handover Summary ({batchResult.total_processed} assigned)
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
            {batchResult.assignments.map((a) => (
              <div key={a.lead_id} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                <div className="font-semibold text-navy-800">
                  {a.lead_code} • {a.organization_name} ({a.assignment_type})
                </div>
                <div className="text-teal-700">
                  → {a.new_rep} ({a.new_rep_territory}) • {a.match_score}% match
                </div>
                <div className="text-slate-500 mt-0.5">{a.reason}</div>
              </div>
            ))}
            {candidates.length === 0 && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                No active representative has available workload capacity. This lead remains unassigned for administrator review.
              </div>
            )}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-surface overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 font-semibold text-navy-800 text-sm flex justify-between">
            <span>Select Lead to Assign / Reassign</span>
            <span className="text-xs text-amber-600">{leads.filter((l) => !l.assigned_rep_id).length} Pending</span>
          </div>
          <div className="divide-y divide-slate-100 max-h-[460px] overflow-y-auto">
            {leads.map((l) => (
              <div
                key={l.id}
                onClick={() => selectLeadForMatching(l)}
                className={`p-3.5 cursor-pointer flex items-center justify-between gap-2 ${
                  selectedLead?.id === l.id ? "bg-teal-50/70" : "hover:bg-slate-50"
                }`}
              >
                <div>
                  <div className="font-semibold text-sm text-navy-800">{l.organization_name}</div>
                  <div className="text-xs text-slate-500">{l.lead_code} • {l.territory} • {l.specialty}</div>
                </div>
                <div className="text-right space-y-1">
                  <PriorityBadge priority={l.priority} />
                  <div className="text-xs font-medium text-slate-700">
                    {l.assigned_rep_name || <span className="text-amber-600">Unassigned</span>}
                  </div>
                </div>
              </div>
            ))}
          </div>
          {batchResult?.unassigned_leads?.length > 0 && (
            <div className="pt-2 border-t border-amber-200 text-xs text-amber-800">
              <b>{batchResult.unassigned_leads.length} lead(s) need admin review:</b>{" "}
              {batchResult.unassigned_leads.map((item) => `${item.organization_name} (${item.priority})`).join(", ")}
            </div>
          )}
        </div>

        <div className="card-surface p-5 space-y-4">
          {selectedLead ? (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div>
                  <h3 className="font-semibold text-navy-800 flex items-center gap-2">
                    <Sparkles className="w-4 h-4 text-teal-600" />
                    Recommended Reps for {selectedLead.organization_name}
                  </h3>
                  <p className="text-xs text-slate-500">
                    Territory: <b>{selectedLead.territory}</b> • Specialty: <b>{selectedLead.specialty}</b> • Segment: <b>{selectedLead.organization_type}</b>
                  </p>
                </div>
                {canAssign && (
                  <button
                    onClick={() => handleAssign(null, true)}
                    className="px-3 py-1.5 bg-teal-600 hover:bg-teal-700 text-white text-xs font-medium rounded-lg"
                  >
                    Assign Best Match
                  </button>
                )}
              </div>

              <div className="space-y-3 max-h-[380px] overflow-y-auto">
                {candidates.map((c, idx) => (
                  <div key={c.rep_id} className={`p-3.5 rounded-xl border ${idx === 0 ? "border-teal-400 bg-teal-50/40" : "border-slate-200"}`}>
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <div className="font-semibold text-sm text-navy-800 flex items-center gap-2">
                          {c.name}
                          {idx === 0 && <span className="text-[10px] px-2 py-0.5 rounded-full bg-teal-600 text-white">Best Match</span>}
                        </div>
                        <div className="text-xs text-slate-500">{c.city ? `${c.city} • ` : ""}{c.territory} • Load {c.current_workload}/{c.max_capacity} • {c.availability}</div>
                      </div>
                      <div className="text-right">
                        <div className="font-bold text-teal-700">{c.match_score}% Match</div>
                        {canAssign && (
                          <button
                            onClick={() => handleAssign(c.rep_id, false)}
                            className="mt-1 px-2.5 py-1 bg-navy-800 hover:bg-navy-700 text-white text-xs rounded"
                          >
                            Assign
                          </button>
                        )}
                      </div>
                    </div>
                    <div className="mt-2 text-xs text-slate-600">{c.reason_summary}</div>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <div className="text-sm text-slate-500">Select a lead to view recommendations.</div>
          )}
        </div>
      </div>

      {/* Assignment History */}
      <div className="card-surface overflow-x-auto">
        <div className="px-4 py-3 border-b border-slate-200 font-semibold text-navy-800 text-sm flex items-center gap-2">
          <GitBranch className="w-4 h-4 text-teal-600" />
          Recent Assignment History
        </div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200">
            <tr>
              <th className="p-3">Hospital / Lead</th>
              <th className="p-3">Location</th>
              <th className="p-3">Priority</th>
              <th className="p-3">Previous Sales Rep</th>
              <th className="p-3">Assigned Sales Rep</th>
              <th className="p-3">Match</th>
              <th className="p-3">Status</th>
              <th className="p-3">Assignment Reason</th>
              <th className="p-3">Date</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {history.map((h) => (
              <tr key={h.id}>
                <td className="p-3 font-medium text-navy-800">
                  <Link to={`/leads/${h.lead_id}`} className="hover:underline">{h.lead_code} • {h.organization_name}</Link>
                </td>
                <td className="p-3 text-slate-600">{h.lead_location || "—"}</td>
                <td className="p-3"><PriorityBadge priority={h.priority || "Medium"} /></td>
                <td className="p-3 text-slate-600">{h.previous_rep_name || "—"}</td>
                <td className="p-3 font-medium">{h.rep_name}</td>
                <td className="p-3 text-teal-700 font-semibold">{h.match_score}%</td>
                <td className="p-3"><StatusBadge status={h.is_active ? (h.assignment_type === "Leave Handover" ? "Reassigned" : "Assigned") : "Reassigned"} /></td>
                <td className="p-3 text-slate-600">{h.reason}</td>
                <td className="p-3 text-slate-500">{new Date(h.assigned_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
