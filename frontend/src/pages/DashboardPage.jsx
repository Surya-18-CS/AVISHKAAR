import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Briefcase,
  CheckCircle2,
  Clock,
  Flame,
  TrendingUp,
  UserPlus,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { useToast } from "../context/ToastContext";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { PriorityBadge } from "../components/PriorityBadge";
import { StatusBadge } from "../components/StatusBadge";

const PIE_COLORS = ["#3730a3", "#7c3aed", "#818cf8", "#f59e0b", "#a78bfa", "#64748b"];
const PRIORITY_COLORS = { High: "#ef4444", Medium: "#f59e0b", Low: "#64748b" };

export function DashboardPage() {
  const { addToast } = useToast();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get("/analytics/dashboard")
      .then(setData)
      .catch((e) => addToast(e.message || "Backend server unreachable on port 8000", "error"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSkeleton rows={6} />;
  if (!data) return <div className="text-sm text-slate-500">Unable to load dashboard metrics.</div>;

  const { kpis, charts, immediate_attention, stalled_opportunities, recent_activities, pending_followups } = data;

  const kpiCards = [
    { label: "Total Leads", value: kpis.total_leads, sub: `${kpis.qualified_leads} Ready • ${kpis.unqualified_leads} Not a Fit`, icon: Users, color: "text-navy-800 bg-navy-50" },
    { label: "Urgent Leads", value: kpis.high_priority_leads, sub: `${kpis.pending_assignments} Waiting for Rep`, icon: Flame, color: "text-red-600 bg-red-50" },
    { label: "Active Deals", value: kpis.opportunities_created, sub: `${kpis.conversion_rate}% Became Deals`, icon: Briefcase, color: "text-teal-600 bg-teal-50" },
    { label: "Projected Value", value: `₹${(kpis.expected_pipeline_value / 100000).toFixed(1)}L`, sub: `Total: ₹${(kpis.total_pipeline_value / 100000).toFixed(1)}L`, icon: TrendingUp, color: "text-emerald-600 bg-emerald-50" },
    { label: "Avg. Assign Speed", value: `${kpis.avg_assignment_hours}h`, sub: `Avg. to deal: ${kpis.avg_conversion_days} days`, icon: Clock, color: "text-blue-600 bg-blue-50" },
    { label: "Deals Needing Attention", value: kpis.stalled_opportunities_count, sub: "No update in 7+ days", icon: AlertTriangle, color: "text-amber-600 bg-amber-50" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-800">Sales Overview</h1>
          <p className="text-sm text-slate-500">Track incoming inquiries, team workload, and active deals at a glance.</p>
        </div>
        <Link
          to="/leads/new"
          className="inline-flex items-center gap-2 px-4 py-2 bg-navy-800 hover:bg-navy-700 text-white text-sm font-medium rounded-lg"
        >
          <UserPlus className="w-4 h-4" />
          Add or Scan Lead
        </Link>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        {kpiCards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="card-surface p-4 flex flex-col justify-between">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-medium text-slate-500">{c.label}</span>
                <span className={`p-2 rounded-lg ${c.color}`}>
                  <Icon className="w-4 h-4" />
                </span>
              </div>
              <div className="text-2xl font-bold text-navy-800">{c.value}</div>
              <div className="text-xs text-slate-500 mt-1">{c.sub}</div>
            </div>
          );
        })}
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card-surface p-5">
          <h3 className="font-semibold text-navy-800 mb-3">Leads by Stage</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={charts.lead_status} dataKey="value" nameKey="name" innerRadius={50} outerRadius={80} paddingAngle={3}>
                  {charts.lead_status.map((_, idx) => (
                    <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="flex flex-wrap gap-2 mt-2 text-xs">
            {charts.lead_status.map((item, idx) => (
              <span key={item.name} className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-slate-50 border border-slate-200">
                <span className="w-2 h-2 rounded-full" style={{ backgroundColor: PIE_COLORS[idx % PIE_COLORS.length] }} />
                {item.name}: <b>{item.value}</b>
              </span>
            ))}
          </div>
        </div>

        <div className="card-surface p-5">
          <h3 className="font-semibold text-navy-800 mb-3">Leads by Urgency</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.priority_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                  {charts.priority_distribution.map((entry) => (
                    <Cell key={entry.name} fill={PRIORITY_COLORS[entry.name] || "#7c3aed"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface p-5">
          <h3 className="font-semibold text-navy-800 mb-3">New Leads Over Time</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={charts.monthly_generation}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Line type="monotone" dataKey="leads" stroke="#7c3aed" strokeWidth={2.5} dot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-surface p-5">
          <h3 className="font-semibold text-navy-800 mb-3">Performance by Region (₹ Lakhs)</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.territory_performance} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" tick={{ fontSize: 12 }} />
                <YAxis type="category" dataKey="territory" width={120} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="leads" name="Total Leads" fill="#3730a3" radius={[0, 4, 4, 0]} />
                <Bar dataKey="qualified" name="Qualified" fill="#7c3aed" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface p-5">
          <h3 className="font-semibold text-navy-800 mb-3">Team Workload & Success Rate</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.rep_performance}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="current_workload" name="Active Leads" fill="#7c3aed" radius={[4, 4, 0, 0]} />
                <Bar dataKey="win_rate" name="Win Rate %" fill="#4f46e5" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Action Panels */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card-surface p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold text-navy-800">Needs Urgent Action</h3>
            <Link to="/assignments" className="text-xs text-teal-600 hover:underline font-medium">Assign</Link>
          </div>
          <div className="space-y-2.5">
            {immediate_attention.length === 0 ? (
              <div className="text-sm text-slate-500 flex items-center gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-500" />All urgent leads are assigned.</div>
            ) : (
              immediate_attention.map((item) => (
                <Link key={item.id} to={`/leads/${item.id}`} className="block p-3 rounded-lg border border-slate-200 hover:border-teal-400 transition-colors">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-sm text-navy-800 truncate">{item.organization_name}</span>
                    <PriorityBadge priority={item.priority} />
                  </div>
                  <div className="text-xs text-slate-500 mt-1 flex justify-between">
                    <span>{item.specialty} • Score {item.score}</span>
                    <span className="text-amber-600 font-medium">{item.assigned_rep_name || "Unassigned"}</span>
                  </div>
                </Link>
              ))
            )}
          </div>
        </div>

        <div className="card-surface p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold text-navy-800">Pending & Overdue Follow-ups</h3>
            <Link to="/leads" className="text-xs text-teal-600 hover:underline font-medium">View All</Link>
          </div>
          <div className="space-y-2.5">
            {pending_followups.length === 0 ? (
              <div className="text-sm text-slate-500">No pending follow-ups.</div>
            ) : (
              pending_followups.map((f) => (
                <Link key={f.id} to={`/leads/${f.lead_id}`} className="block p-3 rounded-lg border border-slate-200 hover:border-teal-400">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-sm text-slate-800 truncate">{f.title}</span>
                    <StatusBadge status={f.status} />
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    {f.organization_name} • {f.channel} • Due {new Date(f.due_date).toLocaleDateString()}
                  </div>
                </Link>
              ))
            )}
          </div>
        </div>

        <div className="card-surface p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold text-navy-800">Latest Updates</h3>
            <Link to="/opportunities" className="text-xs text-teal-600 hover:underline font-medium">View Deals ({stalled_opportunities.length} Need Attention)</Link>
          </div>
          <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
            {recent_activities.map((a) => (
              <div key={a.id} className="text-xs border-l-2 border-teal-500 pl-3 py-1">
                <div className="font-medium text-slate-800">{a.lead_code} • {a.activity_type}</div>
                <div className="text-slate-600">{a.description}</div>
                <div className="text-slate-400 mt-0.5">{a.actor_name} • {new Date(a.created_at).toLocaleString()}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
