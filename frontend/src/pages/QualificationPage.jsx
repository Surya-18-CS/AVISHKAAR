import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { RefreshCw, Sliders, Sparkles } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { PriorityBadge } from "../components/PriorityBadge";
import { ScoreExplainabilityCard } from "../components/ScoreExplainabilityCard";

export function QualificationPage() {
  const { user } = useAuth();
  const { addToast } = useToast();
  const [leads, setLeads] = useState([]);
  const [selected, setSelected] = useState(null);
  const [weights, setWeights] = useState(null);
  const [loading, setLoading] = useState(true);
  const [recalculating, setRecalculating] = useState(false);

  const loadData = () => {
    setLoading(true);
    Promise.all([api.get("/leads?sort_by=score&sort_dir=desc"), api.get("/settings")])
      .then(([ls, cfg]) => {
        setLeads(ls);
        if (ls.length > 0) setSelected((prev) => ls.find((x) => x.id === prev?.id) || ls[0]);
        setWeights(cfg.weights);
      })
      .catch((e) => addToast(e.message || "Failed to load qualification data", "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleRescoreAll = async () => {
    setRecalculating(true);
    try {
      if (user?.role === "admin" && weights) {
        await api.put("/settings/scoring", { weights });
      }
      const res = await api.post("/settings/recalculate-scores", {});
      addToast(res.message);
      loadData();
    } catch (e) {
      addToast(e.message, "error");
    } finally {
      setRecalculating(false);
    }
  };

  if (loading) return <LoadingSkeleton rows={6} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-800">Lead Scoring & Priority</h1>
          <p className="text-sm text-slate-500">See how each inquiry is ranked and why, based on your team's priorities.</p>
        </div>
        {(user?.role === "admin" || user?.role === "manager") && (
          <button
            onClick={handleRescoreAll}
            disabled={recalculating}
            className="inline-flex items-center gap-2 px-4 py-2 bg-navy-800 hover:bg-navy-700 text-white text-sm font-medium rounded-lg"
          >
            <RefreshCw className={`w-4 h-4 ${recalculating ? "animate-spin" : ""}`} />
            {user?.role === "admin" ? "Save & Update All Scores" : "Refresh All Scores"}
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 card-surface overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 flex items-center gap-2 font-semibold text-navy-800 text-sm">
            <Sparkles className="w-4 h-4 text-teal-600" />
            Ranked Leads (Click any lead to see why it scored this way)
          </div>
          <div className="divide-y divide-slate-100 max-h-[620px] overflow-y-auto">
            {leads.map((l) => (
              <div
                key={l.id}
                onClick={() => setSelected(l)}
                className={`p-3.5 cursor-pointer flex items-center justify-between gap-3 transition-colors ${
                  selected?.id === l.id ? "bg-teal-50/70" : "hover:bg-slate-50"
                }`}
              >
                <div>
                  <div className="font-semibold text-sm text-navy-800">{l.organization_name}</div>
                  <div className="text-xs text-slate-500">
                    {l.lead_code} • {l.specialty} • {l.purchase_intent} • ₹{(l.estimated_value / 100000).toFixed(1)}L
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <PriorityBadge priority={l.priority} />
                  <div className="text-right">
                    <div className="font-bold text-navy-800 text-sm">{l.score}/100</div>
                    <div className="text-[11px] text-teal-600">{l.ml_conversion_probability}% ML</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="space-y-6">
          {selected && (
            <div>
              <ScoreExplainabilityCard
                score={selected.score}
                mlProbability={selected.ml_conversion_probability}
                priority={selected.priority}
                qualificationStatus={selected.qualification_status}
                explanation={selected.score_explanation}
              />
              <div className="mt-2 text-right">
                <Link to={`/leads/${selected.id}`} className="text-xs font-medium text-teal-600 hover:underline">
                  Open full lead profile →
                </Link>
              </div>
            </div>
          )}

          {user?.role === "admin" && weights && (
            <div className="card-surface p-5 space-y-3">
              <div className="flex items-center gap-2 font-semibold text-navy-800 text-sm">
                <Sliders className="w-4 h-4 text-teal-600" />
                Adjust Scoring Priorities (Admin)
              </div>
              {Object.entries(weights).map(([key, val]) => (
                <div key={key} className="space-y-1">
                  <div className="flex justify-between text-xs text-slate-600">
                    <span className="capitalize">{key.replace(/_/g, " ")}</span>
                    <span className="font-semibold">{val}</span>
                  </div>
                  <input
                    type="range"
                    min="2"
                    max="35"
                    value={val}
                    onChange={(e) => setWeights((prev) => ({ ...prev, [key]: Number(e.target.value) }))}
                    className="w-full accent-teal-600"
                  />
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
