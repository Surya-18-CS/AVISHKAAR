import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Bot, Briefcase, CalendarPlus, CheckCircle2, RefreshCw, ShieldAlert } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { PriorityBadge } from "../components/PriorityBadge";
import { ScoreExplainabilityCard } from "../components/ScoreExplainabilityCard";
import { StatusBadge } from "../components/StatusBadge";

export function LeadDetailsPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();
  const [lead, setLead] = useState(null);
  const [insights, setInsights] = useState(null);
  const [loading, setLoading] = useState(true);
  const [followUpForm, setFollowUpForm] = useState({ title: "", channel: "Virtual Meeting", due_date: "" });
  const [noteText, setNoteText] = useState("");

  const loadLead = () => {
    setLoading(true);
    Promise.all([
      api.get(`/leads/${id}`),
      api.post(`/assistant/insights/${id}`, {}),
    ])
      .then(([l, ins]) => {
        setLead(l);
        setInsights(ins);
      })
      .catch((e) => addToast(e.message, "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadLead();
  }, [id]);

  const handleStatusChange = async (newStatus) => {
    try {
      await api.patch(`/leads/${id}`, { status: newStatus });
      addToast(`Status updated to ${newStatus}`);
      loadLead();
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  const handleAutoAssign = async () => {
    try {
      const res = await api.post(`/assignments/auto/${id}`, {});
      addToast(res.message);
      loadLead();
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  const handleConvertOpportunity = async () => {
    try {
      await api.post("/opportunities", { lead_id: Number(id) });
      addToast("Converted lead to Opportunity!");
      navigate("/opportunities");
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  const handleAddFollowUp = async (e) => {
    e.preventDefault();
    try {
      await api.post(`/leads/${id}/followups`, {
        title: followUpForm.title,
        channel: followUpForm.channel,
        due_date: new Date(followUpForm.due_date).toISOString(),
      });
      setFollowUpForm({ title: "", channel: "Virtual Meeting", due_date: "" });
      addToast("Follow-up scheduled");
      loadLead();
    } catch (err) {
      addToast(err.message, "error");
    }
  };

  const handleCompleteFollowUp = async (fid) => {
    try {
      await api.patch(`/leads/followups/${fid}`, { status: "Completed" });
      addToast("Follow-up marked completed");
      loadLead();
    } catch (err) {
      addToast(err.message, "error");
    }
  };

  const handleAddActivity = async (e) => {
    e.preventDefault();
    if (!noteText.trim()) return;
    try {
      await api.post(`/leads/${id}/activities`, { activity_type: "CallLogged", description: noteText });
      setNoteText("");
      addToast("Activity logged");
      loadLead();
    } catch (err) {
      addToast(err.message, "error");
    }
  };

  if (loading) return <LoadingSkeleton rows={6} />;
  if (!lead) return <div className="text-sm text-slate-500">Lead not found.</div>;

  const canAssign = user?.role === "admin" || user?.role === "manager";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link to="/leads" className="inline-flex items-center gap-1 text-xs text-teal-600 hover:underline mb-1">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Leads
          </Link>
          <h1 className="text-2xl font-bold text-navy-800 flex items-center gap-2.5 flex-wrap">
            <span>{lead.organization_name}</span>
            <PriorityBadge priority={lead.priority} />
            <StatusBadge status={lead.status} />
          </h1>
          <p className="text-sm text-slate-500">
            {lead.lead_code} • {lead.contact_name} ({lead.designation || lead.lead_type}) • {lead.territory}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <select
            value={lead.status}
            onChange={(e) => handleStatusChange(e.target.value)}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
          >
            {["New", "Qualified", "Contacted", "Converted", "Unqualified"].map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          {canAssign && (
            <button onClick={handleAutoAssign} className="inline-flex items-center gap-1.5 px-3 py-2 bg-teal-600 hover:bg-teal-700 text-white text-sm rounded-lg">
              <RefreshCw className="w-4 h-4" /> Auto-Assign Rep
            </button>
          )}
          {lead.status !== "Converted" && (
            <button onClick={handleConvertOpportunity} className="inline-flex items-center gap-1.5 px-3 py-2 bg-navy-800 hover:bg-navy-700 text-white text-sm rounded-lg">
              <Briefcase className="w-4 h-4" /> Move to Active Deal
            </button>
          )}
          <Link to={`/assistant?leadId=${lead.id}`} className="inline-flex items-center gap-1.5 px-3 py-2 border border-navy-800 text-navy-800 text-sm rounded-lg hover:bg-navy-50">
            <Bot className="w-4 h-4" /> AI Copilot
          </Link>
        </div>
      </div>

      {/* Top Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <ScoreExplainabilityCard
            score={lead.score}
            mlProbability={lead.ml_conversion_probability}
            priority={lead.priority}
            qualificationStatus={lead.qualification_status}
            explanation={lead.score_explanation}
          />

          {/* AI Sales Assistant Next Best Action */}
          {insights && (
            <div className="card-surface p-5 space-y-3 border-l-4 border-l-teal-600">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-navy-800 flex items-center gap-2">
                  <Bot className="w-5 h-5 text-teal-600" /> Smart Summary & Recommended Next Step
                </h3>
                <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-600">{insights.mode}</span>
              </div>
              <p className="text-sm text-slate-700">{insights.summary}</p>
              <div className="p-3 rounded-lg bg-teal-50 border border-teal-200 text-sm">
                <div className="font-semibold text-teal-900">Recommended Next Step: {insights.next_best_action.action}</div>
                <div className="text-xs text-teal-700 mt-1">
                  Best Way to Reach Out: <b>{insights.next_best_action.recommended_channel}</b> • Suggested Timing: <b>{insights.next_best_action.recommended_timeline}</b>
                </div>
              </div>
              <div className="space-y-1 text-xs text-slate-600">
                {insights.risks.map((r, i) => (
                  <div key={i} className="flex items-center gap-1.5 text-amber-700">
                    <ShieldAlert className="w-3.5 h-3.5 shrink-0" /> {r}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Activity Timeline */}
          <div className="card-surface p-5 space-y-4">
            <h3 className="font-semibold text-navy-800">Activity Timeline</h3>
            <form onSubmit={handleAddActivity} className="flex gap-2">
              <input
                value={noteText}
                onChange={(e) => setNoteText(e.target.value)}
                placeholder="Write a quick note about a call, meeting, or email..."
                className="flex-1 px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
              <button type="submit" className="px-4 py-2 bg-navy-800 text-white text-sm rounded-lg">Save Note</button>
            </form>
            <div className="space-y-2.5 max-h-72 overflow-y-auto">
              {lead.activities.map((a) => (
                <div key={a.id} className="text-xs border-l-2 border-teal-500 pl-3 py-1">
                  <div className="font-semibold text-slate-800">{a.activity_type}</div>
                  <div className="text-slate-600">{a.description}</div>
                  <div className="text-slate-400">{a.actor_name} • {new Date(a.created_at).toLocaleString()}</div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Right Column */}
        <div className="space-y-6">
          <div className="card-surface p-5 space-y-3 text-sm">
            <h3 className="font-semibold text-navy-800 border-b border-slate-100 pb-2">Contact & Permission Details</h3>
            <div className="space-y-1.5 text-xs">
              <div><span className="text-slate-500">Email:</span> <span className="font-medium">{lead.email}</span></div>
              <div><span className="text-slate-500">Phone:</span> <span className="font-medium">{lead.phone}</span></div>
              <div><span className="text-slate-500">Org Type:</span> <span className="font-medium">{lead.organization_type}</span></div>
              <div><span className="text-slate-500">Specialty:</span> <span className="font-medium">{lead.specialty}</span></div>
              <div><span className="text-slate-500">Interested In:</span> <span className="font-medium">{lead.product_interest}</span></div>
              <div><span className="text-slate-500">Estimated Value:</span> <span className="font-medium">₹{lead.estimated_value.toLocaleString()}</span></div>
              <div><span className="text-slate-500">Goal:</span> <span className="font-medium">{lead.purchase_intent}</span></div>
              <div><span className="text-slate-500">Came From:</span> <span className="font-medium">{lead.lead_source}</span></div>
              <div className="pt-1 flex items-center gap-2"><span className="text-slate-500">Permission:</span> <StatusBadge status={lead.consent_status} /></div>
            </div>
            <div className="pt-2 border-t border-slate-100 text-xs">
              <div className="text-slate-500">Assigned Representative:</div>
              <div className="font-semibold text-navy-800 mt-0.5">{lead.assigned_rep_name || "Unassigned"}</div>
              {lead.assignment_reason && <div className="text-slate-500 mt-0.5">{lead.assignment_reason}</div>}
            </div>
          </div>

          <div className="card-surface p-5 space-y-3">
            <h3 className="font-semibold text-navy-800 flex items-center gap-2 text-sm">
              <CalendarPlus className="w-4 h-4 text-teal-600" /> Follow-up Scheduler
            </h3>
            <form onSubmit={handleAddFollowUp} className="space-y-2 text-xs">
              <input
                required
                value={followUpForm.title}
                onChange={(e) => setFollowUpForm((p) => ({ ...p, title: e.target.value }))}
                placeholder="Follow-up objective..."
                className="w-full px-2.5 py-2 border border-slate-300 rounded-lg"
              />
              <div className="grid grid-cols-2 gap-2">
                <select
                  value={followUpForm.channel}
                  onChange={(e) => setFollowUpForm((p) => ({ ...p, channel: e.target.value }))}
                  className="px-2 py-2 border border-slate-300 rounded-lg"
                >
                  {["Virtual Meeting", "Email", "Phone", "In-Person Visit"].map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
                <input
                  required
                  type="datetime-local"
                  value={followUpForm.due_date}
                  onChange={(e) => setFollowUpForm((p) => ({ ...p, due_date: e.target.value }))}
                  className="px-2 py-2 border border-slate-300 rounded-lg"
                />
              </div>
              <button type="submit" className="w-full py-2 bg-teal-600 text-white rounded-lg font-medium">Schedule Follow-up</button>
            </form>

            <div className="space-y-2 pt-2">
              {lead.followups.map((f) => (
                <div key={f.id} className="p-2.5 rounded-lg border border-slate-200 text-xs flex justify-between items-center gap-2">
                  <div>
                    <div className="font-medium text-slate-800">{f.title}</div>
                    <div className="text-slate-500">{f.channel} • {new Date(f.due_date).toLocaleDateString()}</div>
                  </div>
                  {f.status !== "Completed" ? (
                    <button onClick={() => handleCompleteFollowUp(f.id)} className="text-teal-600 hover:text-teal-800" title="Mark Completed">
                      <CheckCircle2 className="w-4 h-4" />
                    </button>
                  ) : (
                    <StatusBadge status="Completed" />
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
