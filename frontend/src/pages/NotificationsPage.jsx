import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, Check, CheckCheck } from "lucide-react";
import { api } from "../api/client";
import { useToast } from "../context/ToastContext";
import { LoadingSkeleton } from "../components/LoadingSkeleton";

export function NotificationsPage() {
  const { addToast } = useToast();
  const [items, setItems] = useState([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    api
      .get("/notifications")
      .then((res) => {
        setItems(res.items || []);
        setUnread(res.unread_count || 0);
      })
      .catch((e) => addToast(e.message || "Failed to load notifications", "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const markOne = async (id) => {
    await api.patch(`/notifications/${id}/read`, {});
    load();
  };

  const markAll = async () => {
    await api.post("/notifications/read-all", {});
    addToast("All notifications marked as read");
    load();
  };

  if (loading) return <LoadingSkeleton rows={5} />;

  return (
    <div className="space-y-5 max-w-4xl">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-800">Alerts & Reminders</h1>
          <p className="text-sm text-slate-500">{unread} unread updates and reminders</p>
        </div>
        {unread > 0 && (
          <button onClick={markAll} className="inline-flex items-center gap-1.5 px-3 py-2 bg-navy-800 text-white text-xs font-medium rounded-lg">
            <CheckCheck className="w-4 h-4" /> Mark All Read
          </button>
        )}
      </div>

      <div className="space-y-3">
        {items.map((n) => (
          <div key={n.id} className={`card-surface p-4 flex items-start justify-between gap-4 ${!n.is_read ? "border-l-4 border-l-teal-600 bg-teal-50/20" : ""}`}>
            <div className="flex gap-3">
              <Bell className={`w-5 h-5 mt-0.5 shrink-0 ${!n.is_read ? "text-teal-600" : "text-slate-400"}`} />
              <div>
                <div className="font-semibold text-sm text-navy-800">{n.title}</div>
                <p className="text-xs text-slate-600 mt-0.5">{n.message}</p>
                <div className="flex items-center gap-3 mt-1.5 text-[11px] text-slate-400">
                  <span>{n.category}</span>
                  <span>{new Date(n.created_at).toLocaleString()}</span>
                  {n.related_lead_id && (
                    <Link to={`/leads/${n.related_lead_id}`} className="text-teal-600 font-medium hover:underline">
                      Inspect Lead →
                    </Link>
                  )}
                </div>
              </div>
            </div>
            {!n.is_read && (
              <button onClick={() => markOne(n.id)} className="text-xs text-teal-700 hover:underline inline-flex items-center gap-1 shrink-0">
                <Check className="w-3.5 h-3.5" /> Read
              </button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
