import React, { useEffect, useState } from "react";
import { KeyRound, Save, ShieldCheck } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { LoadingSkeleton } from "../components/LoadingSkeleton";

export function SettingsPage() {
  const { user, logout } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();
  const [cfg, setCfg] = useState(null);
  const [loading, setLoading] = useState(true);
  const [credentials, setCredentials] = useState({
    currentPassword: "",
    newEmail: "",
    newPassword: "",
    confirmPassword: "",
  });
  const [credentialsSubmitting, setCredentialsSubmitting] = useState(false);
  const [credentialsError, setCredentialsError] = useState("");

  useEffect(() => {
    api
      .get("/settings")
      .then(setCfg)
      .catch((e) => addToast(e.message || "Failed to load settings", "error"))
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async () => {
    try {
      await api.put("/settings/scoring", {
        weights: cfg.weights,
        auto_assign_enabled: cfg.auto_assign_enabled,
        compliance_strict_mode: cfg.compliance_strict_mode,
        high_priority_threshold: Number(cfg.high_priority_threshold),
        medium_priority_threshold: Number(cfg.medium_priority_threshold),
      });
      await api.post("/settings/recalculate-scores", {});
      addToast("System configuration saved & scores updated");
    } catch (e) {
      addToast(e.message, "error");
    }
  };

  const handleCredentialsUpdate = async (e) => {
    e.preventDefault();
    setCredentialsError("");

    if (credentials.newPassword && credentials.newPassword !== credentials.confirmPassword) {
      setCredentialsError("New passwords do not match.");
      return;
    }

    if (!credentials.newEmail.trim() && !credentials.newPassword) {
      setCredentialsError("Enter a new admin ID or password.");
      return;
    }

    const payload = { current_password: credentials.currentPassword };
    if (credentials.newEmail.trim()) payload.new_email = credentials.newEmail.trim();
    if (credentials.newPassword) payload.new_password = credentials.newPassword;

    setCredentialsSubmitting(true);
    try {
      await api.patch("/auth/account", payload);
      addToast("Admin credentials updated. Sign in with the new credentials.");
      logout();
      navigate("/login");
    } catch (e) {
      setCredentialsError(e.message || "Failed to update admin credentials.");
    } finally {
      setCredentialsSubmitting(false);
    }
  };

  if (loading) return <LoadingSkeleton rows={4} />;
  if (!cfg) return null;

  const isAdmin = user?.role === "admin";

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold text-navy-800">Workspace Settings</h1>
        <p className="text-sm text-slate-500">Configure how leads are assigned, scored, and checked for contact permission.</p>
      </div>

      {isAdmin && (
        <form onSubmit={handleCredentialsUpdate} className="card-surface p-5 space-y-4">
          <div>
            <h3 className="font-semibold text-navy-800 text-sm flex items-center gap-2">
              <KeyRound className="w-4 h-4 text-teal-600" /> Admin Account Security
            </h3>
            <p className="mt-1 text-xs text-slate-500">Current admin ID: {user.email}. Verify your current password to change your ID or password.</p>
          </div>

          {credentialsError && (
            <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
              {credentialsError}
            </div>
          )}

          <label className="block text-sm">
            <span className="block text-xs text-slate-600 mb-1">Current password</span>
            <input
              type="password"
              required
              autoComplete="current-password"
              value={credentials.currentPassword}
              onChange={(e) => setCredentials((p) => ({ ...p, currentPassword: e.target.value }))}
              className="w-full px-3 py-2 border rounded-lg"
            />
          </label>

          <label className="block text-sm">
            <span className="block text-xs text-slate-600 mb-1">New admin ID (email, optional)</span>
            <input
              type="email"
              autoComplete="email"
              value={credentials.newEmail}
              onChange={(e) => setCredentials((p) => ({ ...p, newEmail: e.target.value }))}
              className="w-full px-3 py-2 border rounded-lg"
            />
          </label>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <label className="block text-sm">
              <span className="block text-xs text-slate-600 mb-1">New password (12+ characters, optional)</span>
              <input
                type="password"
                minLength={12}
                maxLength={72}
                autoComplete="new-password"
                value={credentials.newPassword}
                onChange={(e) => setCredentials((p) => ({ ...p, newPassword: e.target.value }))}
                className="w-full px-3 py-2 border rounded-lg"
              />
            </label>
            <label className="block text-sm">
              <span className="block text-xs text-slate-600 mb-1">Confirm new password</span>
              <input
                type="password"
                minLength={12}
                maxLength={72}
                autoComplete="new-password"
                value={credentials.confirmPassword}
                onChange={(e) => setCredentials((p) => ({ ...p, confirmPassword: e.target.value }))}
                className="w-full px-3 py-2 border rounded-lg"
              />
            </label>
          </div>

          <button
            type="submit"
            disabled={credentialsSubmitting}
            className="inline-flex items-center gap-2 px-4 py-2 bg-navy-800 text-white text-sm font-medium rounded-lg disabled:opacity-60"
          >
            <KeyRound className="w-4 h-4" />
            {credentialsSubmitting ? "Updating..." : "Update Admin Credentials"}
          </button>
        </form>
      )}

      <div className="card-surface p-5 space-y-3 text-sm">
        <h3 className="font-semibold text-navy-800 flex items-center gap-2">
          <ShieldCheck className="w-5 h-5 text-teal-600" /> System Status
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
            <div className="text-slate-500">Smart Assistant Mode</div>
            <div className="font-semibold text-navy-800 mt-1">{cfg.llm_mode}</div>
          </div>
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
            <div className="text-slate-500">Card & Text Reader</div>
            <div className="font-semibold text-navy-800 mt-1">{cfg.ocr_mode}</div>
          </div>
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
            <div className="text-slate-500">Data Storage</div>
            <div className="font-semibold text-navy-800 mt-1">{cfg.database_dialect}</div>
          </div>
        </div>
      </div>

      <div className="card-surface p-5 space-y-4">
        <h3 className="font-semibold text-navy-800 text-sm">Automation & Safety Rules</h3>
        <label className="flex items-center justify-between p-3 rounded-lg border border-slate-200 text-sm">
          <span>Automatically assign new leads to a rep</span>
          <input
            type="checkbox"
            disabled={!isAdmin}
            checked={cfg.auto_assign_enabled}
            onChange={(e) => setCfg((p) => ({ ...p, auto_assign_enabled: e.target.checked }))}
          />
        </label>
        <label className="flex items-center justify-between p-3 rounded-lg border border-slate-200 text-sm">
          <span>Require contact permission & safe wording before sending emails</span>
          <input
            type="checkbox"
            disabled={!isAdmin}
            checked={cfg.compliance_strict_mode}
            onChange={(e) => setCfg((p) => ({ ...p, compliance_strict_mode: e.target.checked }))}
          />
        </label>

        <div className="grid grid-cols-2 gap-4 pt-2 text-sm">
          <div>
            <label className="block text-xs text-slate-600 mb-1">High Priority Threshold</label>
            <input
              type="number"
              disabled={!isAdmin}
              value={cfg.high_priority_threshold}
              onChange={(e) => setCfg((p) => ({ ...p, high_priority_threshold: e.target.value }))}
              className="w-full px-3 py-2 border rounded-lg"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-600 mb-1">Medium Priority Threshold</label>
            <input
              type="number"
              disabled={!isAdmin}
              value={cfg.medium_priority_threshold}
              onChange={(e) => setCfg((p) => ({ ...p, medium_priority_threshold: e.target.value }))}
              className="w-full px-3 py-2 border rounded-lg"
            />
          </div>
        </div>

        {isAdmin ? (
          <button onClick={handleSave} className="inline-flex items-center gap-2 px-4 py-2 bg-navy-800 text-white text-sm font-medium rounded-lg">
            <Save className="w-4 h-4" /> Save & Recalculate
          </button>
        ) : (
          <p className="text-xs text-slate-500">Only Administrators can modify global scoring thresholds and compliance policies.</p>
        )}
      </div>
    </div>
  );
}
