import React, { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, downloadBlob } from "../api/client";
import { useToast } from "../context/ToastContext";
import { LoadingSkeleton } from "../components/LoadingSkeleton";

export function AnalyticsPage() {
  const { addToast } = useToast();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get("/analytics/reports")
      .then(setData)
      .catch((e) => addToast(e.message || "Failed to load analytics", "error"))
      .finally(() => setLoading(false));
  }, []);

  const exportCsv = async () => {
    try {
      const blob = await api.get("/analytics/export/csv");
      downloadBlob(blob, "pharmalead_analytics_report.csv");
      addToast("Analytics report exported");
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  if (loading) return <LoadingSkeleton rows={6} />;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-800">Reports & Insights</h1>
          <p className="text-sm text-slate-500">See which channels bring the best leads, how deals move forward, and where follow-ups are needed.</p>
        </div>
        <button onClick={exportCsv} className="inline-flex items-center gap-1.5 px-4 py-2 bg-navy-800 hover:bg-navy-700 text-white text-sm rounded-lg">
          <Download className="w-4 h-4" /> Download Report (CSV)
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="card-surface p-4">
          <div className="text-xs text-slate-500">Leads Turned Into Deals</div>
          <div className="text-2xl font-bold text-navy-800 mt-1">{data.kpis.conversion_rate}%</div>
        </div>
        <div className="card-surface p-4">
          <div className="text-xs text-slate-500">Avg. Time to Become a Deal</div>
          <div className="text-2xl font-bold text-teal-700 mt-1">{data.kpis.avg_conversion_days} Days</div>
        </div>
        <div className="card-surface p-4">
          <div className="text-xs text-slate-500">Avg. Assign Speed</div>
          <div className="text-2xl font-bold text-navy-800 mt-1">{data.kpis.avg_assignment_hours} Hours</div>
        </div>
        <div className="card-surface p-4">
          <div className="text-xs text-slate-500">Likely Deal Value</div>
          <div className="text-2xl font-bold text-emerald-700 mt-1">₹{(data.kpis.expected_pipeline_value / 100000).toFixed(1)}L</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-surface p-5">
          <h3 className="font-semibold text-navy-800 mb-3">Deals by Stage (₹ Lakhs)</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.stage_funnel}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="stage" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="value_lakhs" name="Pipeline (₹ Lakhs)" fill="#3730a3" radius={[4, 4, 0, 0]} />
                <Bar dataKey="count" name="Deals Count" fill="#7c3aed" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface p-5">
          <h3 className="font-semibold text-navy-800 mb-3">Lead Source Effectiveness</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.charts.lead_source}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="source" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="leads" name="Leads Captured" fill="#7c3aed" radius={[4, 4, 0, 0]} />
                <Bar dataKey="avg_score" name="Avg AI Score" fill="#4f46e5" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="card-surface p-5">
        <h3 className="font-semibold text-navy-800 mb-3">Deals Needing Follow-Up</h3>
        {data.stalled_opportunities.length === 0 ? (
          <div className="text-sm text-slate-500">All active deals have recent activity.</div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {data.stalled_opportunities.map((s) => (
              <div key={s.id} className="p-4 rounded-xl border border-amber-200 bg-amber-50/50 text-xs space-y-1">
                <div className="font-semibold text-navy-800 text-sm">{s.title}</div>
                <div className="text-amber-800">{s.opp_code} • Stage: {s.stage}</div>
                <div className="text-slate-600">Rep: {s.rep_name} • Inactive {s.days_inactive} days</div>
                <div className="font-bold text-navy-800">₹{(s.estimated_value / 100000).toFixed(1)} Lakhs</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
