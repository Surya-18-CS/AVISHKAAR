import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Bot, CheckCircle2, Mail, Send, ShieldAlert, ShieldCheck, Sparkles } from "lucide-react";
import { api } from "../api/client";
import { useToast } from "../context/ToastContext";
import { LoadingSkeleton } from "../components/LoadingSkeleton";

export function AssistantPage() {
  const [searchParams] = useSearchParams();
  const { addToast } = useToast();
  const [leads, setLeads] = useState([]);
  const [leadId, setLeadId] = useState(searchParams.get("leadId") || "");
  const [insights, setInsights] = useState(null);
  const [emailSubject, setEmailSubject] = useState("");
  const [emailBody, setEmailBody] = useState("");
  const [compliance, setCompliance] = useState(null);
  const [question, setQuestion] = useState("");
  const [chatHistory, setChatHistory] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get("/leads")
      .then((ls) => {
        setLeads(ls);
        const initialId = searchParams.get("leadId") || (ls[0]?.id ? String(ls[0].id) : "");
        if (initialId) {
          setLeadId(initialId);
          loadLeadAI(initialId);
        }
      })
      .catch((e) => addToast(e.message || "Failed to load assistant leads", "error"))
      .finally(() => setLoading(false));
  }, []);

  const loadLeadAI = async (id) => {
    try {
      const [ins, draft] = await Promise.all([
        api.post(`/assistant/insights/${id}`, {}),
        api.post(`/assistant/email-draft/${id}`, {
          tone: "Scientific & Consultative",
          objective: "Schedule Product Demonstration",
        }),
      ]);
      setInsights(ins);
      setEmailSubject(draft.subject);
      setEmailBody(draft.body);
      setCompliance(draft.compliance);
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  const handleSelectLead = (id) => {
    setLeadId(id);
    if (id) loadLeadAI(id);
  };

  const runComplianceCheck = async () => {
    try {
      const res = await api.post("/assistant/compliance-check", {
        subject: emailSubject,
        body: emailBody,
        lead_id: leadId ? Number(leadId) : null,
      });
      setCompliance(res);
      addToast(`Compliance Check: ${res.status}`, res.can_send ? "success" : "error");
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  const handleSendCompliantEmail = async () => {
    try {
      const res = await api.post(`/assistant/send-logged-email/${leadId}`, {
        subject: emailSubject,
        body: emailBody,
        lead_id: Number(leadId),
      });
      addToast(res.message);
      setCompliance(res.compliance);
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  const handleAskCopilot = async (e) => {
    e.preventDefault();
    if (!question.trim()) return;
    const q = question.trim();
    setQuestion("");
    setChatHistory((prev) => [...prev, { role: "user", text: q }]);
    try {
      const res = await api.post("/assistant/chat", {
        question: q,
        lead_id: leadId ? Number(leadId) : null,
      });
      setChatHistory((prev) => [...prev, { role: "ai", text: res.answer, mode: res.mode }]);
    } catch (err) {
      addToast(err.message, "error");
    }
  };

  if (loading) return <LoadingSkeleton rows={6} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-800">AI Sales Copilot & Safe Email Helper</h1>
          <p className="text-sm text-slate-500">Get quick lead summaries, suggested next steps, meeting talking points, and safe email drafts.</p>
        </div>
        <select
          value={leadId}
          onChange={(e) => handleSelectLead(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white min-w-[280px]"
        >
          {leads.map((l) => (
            <option key={l.id} value={l.id}>
              {l.lead_code} — {l.organization_name} ({l.specialty})
            </option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Insights & Meeting Brief */}
        <div className="space-y-5">
          {insights && (
            <div className="card-surface p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-navy-800 flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-teal-600" /> Quick Summary & Next Step
                </h3>
                <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-600">{insights.mode}</span>
              </div>
              <p className="text-sm text-slate-700 leading-relaxed">{insights.summary}</p>
              <div className="p-3.5 rounded-xl bg-teal-50 border border-teal-200 space-y-1">
                <div className="text-sm font-semibold text-teal-900">Recommended Next Step</div>
                <div className="text-sm text-teal-800">{insights.next_best_action.action}</div>
                <div className="text-xs text-teal-700 pt-1">
                  Best Channel: <b>{insights.next_best_action.recommended_channel}</b> • Timing: <b>{insights.next_best_action.recommended_timeline}</b>
                </div>
              </div>
              <div>
                <h4 className="text-xs font-semibold uppercase text-slate-500 mb-2">Meeting Talking Points</h4>
                <ul className="space-y-1.5 text-xs text-slate-700 list-disc pl-4">
                  {insights.meeting_brief.map((b, i) => <li key={i}>{b}</li>)}
                </ul>
              </div>
              <div>
                <h4 className="text-xs font-semibold uppercase text-slate-500 mb-1">Watch-Outs & Reminders</h4>
                {insights.risks.map((r, i) => (
                  <div key={i} className="text-xs text-amber-700 flex items-center gap-1.5">
                    <ShieldAlert className="w-3.5 h-3.5 shrink-0" /> {r}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Copilot Q&A */}
          <div className="card-surface p-5 space-y-3">
            <h3 className="font-semibold text-navy-800 flex items-center gap-2 text-sm">
              <Bot className="w-4 h-4 text-teal-600" /> Ask Anything About This Lead
            </h3>
            <div className="flex flex-wrap gap-1.5">
              {["Why did this lead get its score?", "What is the next best action?", "Any risks or consent issues?"].map((preset) => (
                <button
                  key={preset}
                  onClick={() => setQuestion(preset)}
                  className="text-xs px-2.5 py-1 rounded-full bg-slate-100 hover:bg-teal-50 text-slate-700"
                >
                  {preset}
                </button>
              ))}
            </div>
            <div className="space-y-2 max-h-48 overflow-y-auto bg-slate-50 p-3 rounded-lg border border-slate-200">
              {chatHistory.length === 0 ? (
                <div className="text-xs text-slate-400">Ask a question about this lead's score, assignment, or recommended strategy.</div>
              ) : (
                chatHistory.map((m, idx) => (
                  <div key={idx} className={`text-xs p-2.5 rounded-lg ${m.role === "user" ? "bg-navy-800 text-white ml-8" : "bg-white border border-slate-200 mr-6 text-slate-800"}`}>
                    <div>{m.text}</div>
                    {m.mode && <div className="text-[10px] text-slate-400 mt-1">{m.mode}</div>}
                  </div>
                ))
              )}
            </div>
            <form onSubmit={handleAskCopilot} className="flex gap-2">
              <input
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask anything about this lead or pipeline..."
                className="flex-1 px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
              <button type="submit" className="px-4 py-2 bg-navy-800 text-white rounded-lg text-sm inline-flex items-center gap-1">
                <Send className="w-3.5 h-3.5" /> Ask
              </button>
            </form>
          </div>
        </div>

        {/* Right: Editable Email Draft + MLR Compliance Guardrail */}
        <div className="card-surface p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-navy-800 flex items-center gap-2">
              <Mail className="w-5 h-5 text-teal-600" /> Email Draft (Edit Before Sending)
            </h3>
            <button onClick={runComplianceCheck} className="text-xs px-3 py-1.5 rounded-lg border border-teal-600 text-teal-700 font-medium hover:bg-teal-50">
              Check Safety & Consent
            </button>
          </div>

          <div className="space-y-3">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Subject</label>
              <input
                value={emailSubject}
                onChange={(e) => setEmailSubject(e.target.value)}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Message (Editable before sending)</label>
              <textarea
                rows={11}
                value={emailBody}
                onChange={(e) => setEmailBody(e.target.value)}
                className="w-full p-3 text-sm border border-slate-300 rounded-lg font-sans"
              />
            </div>
          </div>

          {compliance && (
            <div className={`p-3.5 rounded-xl border text-xs space-y-1.5 ${compliance.can_send ? "bg-emerald-50 border-emerald-200 text-emerald-900" : "bg-red-50 border-red-200 text-red-900"}`}>
              <div className="font-semibold flex items-center gap-1.5">
                {compliance.can_send ? <ShieldCheck className="w-4 h-4 text-emerald-600" /> : <ShieldAlert className="w-4 h-4 text-red-600" />}
                Safety & Permission Check: {compliance.status} (Permission: {compliance.consent_status})
              </div>
              {compliance.violations.map((v, i) => <div key={i}>• {v}</div>)}
              {compliance.warnings.map((w, i) => <div key={i} className="text-amber-700">• Note: {w}</div>)}
            </div>
          )}

          <div className="flex justify-end">
            <button
              onClick={handleSendCompliantEmail}
              className="inline-flex items-center gap-2 px-5 py-2.5 bg-teal-600 hover:bg-teal-700 text-white text-sm font-medium rounded-lg"
            >
              <CheckCircle2 className="w-4 h-4" />
              Approve & Save to Timeline
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
