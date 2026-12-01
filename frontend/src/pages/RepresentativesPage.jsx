import React, { useEffect, useState } from "react";
import { Award, MapPin, Phone, UserCheck } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { StatusBadge } from "../components/StatusBadge";

export function RepresentativesPage() {
  const { user } = useAuth();
  const { addToast } = useToast();
  const [reps, setReps] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadReps = () => {
    setLoading(true);
    api
      .get("/representatives")
      .then(setReps)
      .catch((e) => addToast(e.message || "Failed to load representatives", "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadReps();
  }, []);

  const updateAvailability = async (repId, availability) => {
    try {
      const res = await api.patch(`/representatives/${repId}`, { availability });
      const handedOver = res.reassigned_leads?.length || res.reassigned_high_priority_leads?.length || 0;
      const needsReview = res.unassigned_leads?.length || 0;
      addToast(
        availability === "On Leave"
          ? `${handedOver} open lead(s) reassigned${needsReview ? `; ${needsReview} need administrator review` : ""}`
          : "Representative availability updated",
        needsReview ? "error" : "success"
      );
      loadReps();
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  if (loading) return <LoadingSkeleton rows={5} />;

  const canEdit = user?.role === "admin" || user?.role === "manager";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-800">Sales Team</h1>
        <p className="text-sm text-slate-500">View each team member's region, medical specialties, current workload, and availability.</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        {reps.map((r) => (
          <div key={r.id} className="card-surface p-5 space-y-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="font-bold text-navy-800 flex items-center gap-2">
                  <UserCheck className="w-4 h-4 text-teal-600" />
                  {r.name}
                </h3>
                <div className="text-xs text-slate-500 flex items-center gap-1 mt-0.5">
                  <MapPin className="w-3.5 h-3.5" /> {[r.city, r.territory].filter(Boolean).join(" • ")}
                </div>
              </div>
              {canEdit ? (
                <select
                  value={r.availability}
                  onChange={(e) => updateAvailability(r.id, e.target.value)}
                  className="text-xs px-2 py-1 border border-slate-200 rounded-lg bg-white"
                >
                  {["Available", "Busy", "On Leave"].map((st) => (
                    <option key={st} value={st}>{st}</option>
                  ))}
                </select>
              ) : (
                <StatusBadge status={r.availability} />
              )}
            </div>

            <div className="space-y-1.5">
              <div className="flex justify-between text-xs text-slate-600">
                <span>Current Leads</span>
                <span className="font-semibold">{r.current_workload} / {r.max_capacity} ({r.utilization_pct}%)</span>
              </div>
              <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
                <div
                  className={`h-2 rounded-full ${r.utilization_pct > 85 ? "bg-amber-500" : "bg-teal-600"}`}
                  style={{ width: `${Math.min(100, r.utilization_pct)}%` }}
                />
              </div>
            </div>

            <div className="flex flex-wrap gap-1.5">
              {(r.specializations || []).map((sp) => (
                <span key={sp} className="px-2 py-0.5 text-[11px] rounded bg-navy-50 text-navy-800 font-medium">{sp}</span>
              ))}
            </div>

            <div className="text-xs text-slate-500">
              <span className="font-medium text-slate-700">Segments:</span> {(r.segment_expertise || []).join(", ")}
            </div>

            <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
              <span className="flex items-center gap-1"><Award className="w-3.5 h-3.5 text-teal-600" /> Success Rate: <b>{r.win_rate}%</b></span>
              <span className="flex items-center gap-1"><Phone className="w-3.5 h-3.5" /> Avg. Reply: <b>{r.avg_response_hours}h</b></span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
