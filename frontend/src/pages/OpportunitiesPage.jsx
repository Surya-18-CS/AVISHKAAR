import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Briefcase, Download } from "lucide-react";
import { api, downloadBlob } from "../api/client";
import { useToast } from "../context/ToastContext";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { StatusBadge } from "../components/StatusBadge";

const STAGES = ["Discovery", "Scientific Demo", "Proposal / Quote", "Negotiation", "Closed Won", "Closed Lost"];

export function OpportunitiesPage() {
  const { addToast } = useToast();
  const [opps, setOpps] = useState([]);
  const [stageFilter, setStageFilter] = useState("");
  const [stalledOnly, setStalledOnly] = useState(false);
  const [loading, setLoading] = useState(true);

  const loadOpps = () => {
    setLoading(true);
    const params = new URLSearchParams();
    if (stageFilter) params.set("stage", stageFilter);
    if (stalledOnly) params.set("stalled_only", "true");
    api
      .get(`/opportunities?${params.toString()}`)
      .then(setOpps)
      .catch((e) => addToast(e.message || "Failed to load opportunities", "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadOpps();
  }, [stageFilter, stalledOnly]);

  const updateStage = async (id, stage) => {
    try {
      await api.patch(`/opportunities/${id}`, { stage });
      addToast(`Opportunity moved to ${stage}`);
      loadOpps();
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  const handleExport = async () => {
    try {
      const blob = await api.get("/opportunities/export/csv");
      downloadBlob(blob, "pharmalead_opportunities.csv");
      addToast("Opportunities CSV exported");
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  if (loading) return <LoadingSkeleton rows={6} />;

  const totalPipeline = opps.reduce((acc, o) => acc + o.estimated_value, 0);
  const weightedPipeline = opps.reduce((acc, o) => acc + o.weighted_value, 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-800">Active Deals</h1>
          <p className="text-sm text-slate-500">
            Total Deal Value: <b>₹{(totalPipeline / 100000).toFixed(1)}L</b> • Likely Value: <b className="text-teal-700">₹{(weightedPipeline / 100000).toFixed(1)}L</b>
          </p>
        </div>
        <button onClick={handleExport} className="inline-flex items-center gap-1.5 px-3 py-2 bg-white border border-slate-300 rounded-lg text-sm font-medium hover:bg-slate-50">
          <Download className="w-4 h-4" /> Export CSV
        </button>
      </div>

      <div className="card-surface p-4 flex flex-wrap items-center gap-3">
        <select value={stageFilter} onChange={(e) => setStageFilter(e.target.value)} className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white">
          <option value="">All Deal Stages</option>
          {STAGES.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <label className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
          <input type="checkbox" checked={stalledOnly} onChange={(e) => setStalledOnly(e.target.checked)} className="rounded" />
          Only Show Deals Needing Attention
        </label>
      </div>

      <div className="card-surface overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
            <tr>
              <th className="p-3">Deal</th>
              <th className="p-3">Region & Rep</th>
              <th className="p-3">Stage</th>
              <th className="p-3">Value / Likely</th>
              <th className="p-3">Chance to Close</th>
              <th className="p-3">Health</th>
              <th className="p-3">Next Step</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {opps.map((o) => (
              <tr key={o.id} className="hover:bg-slate-50/80">
                <td className="p-3">
                  <div className="font-semibold text-navy-800 flex items-center gap-1.5">
                    <Briefcase className="w-4 h-4 text-teal-600 shrink-0" />
                    <Link to={`/leads/${o.lead_id}`} className="hover:underline">{o.title}</Link>
                  </div>
                  <div className="text-xs text-slate-500">{o.opp_code} • {o.specialty}</div>
                </td>
                <td className="p-3 text-xs">
                  <div className="font-medium text-slate-800">{o.rep_name}</div>
                  <div className="text-slate-500">{o.territory}</div>
                </td>
                <td className="p-3">
                  <select
                    value={o.stage}
                    onChange={(e) => updateStage(o.id, e.target.value)}
                    className="px-2.5 py-1 text-xs border border-slate-300 rounded-lg bg-white"
                  >
                    {STAGES.map((s) => <option key={s} value={s}>{s}</option>)}
                  </select>
                </td>
                <td className="p-3 text-xs">
                  <div className="font-bold text-navy-800">₹{(o.estimated_value / 100000).toFixed(1)}L</div>
                  <div className="text-teal-700">Likely: ₹{(o.weighted_value / 100000).toFixed(1)}L</div>
                </td>
                <td className="p-3 font-semibold text-teal-700">{o.win_probability}%</td>
                <td className="p-3">
                  {o.is_stalled ? (
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-red-50 text-red-700 border border-red-200">
                      <AlertTriangle className="w-3.5 h-3.5" /> Needs Follow-up ({o.days_inactive}d)
                    </span>
                  ) : (
                    <StatusBadge status={o.stage === "Closed Won" ? "Closed Won" : "Qualified"} />
                  )}
                </td>
                <td className="p-3 text-xs text-slate-600 max-w-[220px]">{o.next_step}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
