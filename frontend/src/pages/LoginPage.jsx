import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Lock, Mail, ShieldCheck, Sparkles, UserPlus } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

const EMPTY_SIGNUP = {
  name: "",
  employee_id: "",
  email: "",
  phone: "",
  role: "rep",
  street_address: "",
  locality: "",
  city: "",
  taluk: "",
  district: "",
  state: "",
  password: "",
  password_confirmation: "",
};

const DEMO_ACCOUNTS = [
  { label: "Admin", email: "admin@pharmalead.ai", pass: "Admin@123", desc: "Manage team members, scoring rules, and activity history" },
  { label: "Sales Manager", email: "manager@pharmalead.ai", pass: "Manager@123", desc: "View team performance, assign leads, and track deals" },
  { label: "Sales Rep", email: "rep@pharmalead.ai", pass: "Rep@123", desc: "View and follow up on your assigned hospital & doctor leads" },
];

export function LoginPage() {
  const { login } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [mode, setMode] = useState("login");
  const [signup, setSignup] = useState(EMPTY_SIGNUP);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const u = await login(email, password);
      addToast(`Welcome back, ${u.name}`);
      navigate(u.role === "hospital" ? "/hospital-portal" : "/dashboard");
    } catch (err) {
      setError(err.message || "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  const quickLogin = async (acct) => {
    setEmail(acct.email);
    setPassword(acct.pass);
    setError("");
    setSubmitting(true);
    try {
      const u = await login(acct.email, acct.pass);
      addToast(`Signed in as ${u.name} (${acct.label})`);
      navigate("/dashboard");
    } catch (err) {
      setError(err.message || "Login failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const payload = {
        ...signup,
        name: signup.name.trim(),
        employee_id: signup.employee_id.trim(),
        email: signup.email.trim(),
        phone: signup.phone.trim(),
      };
      await api.post("/auth/register", payload);
      addToast("Account request submitted. An administrator must approve it before sign-in.");
      setEmail(payload.email);
      setPassword("");
      setSignup(EMPTY_SIGNUP);
      setMode("login");
    } catch (err) {
      setError(err.message || "Could not submit account request.");
    } finally {
      setSubmitting(false);
    }
  };

  const updateSignup = (field, value) => {
    setSignup((current) => ({ ...current, [field]: value }));
  };

  const fieldClass = "w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-teal-500";

  return (
    <div className="min-h-screen bg-transparent flex items-center justify-center p-4">
      <div className="login-card max-w-4xl w-full grid md:grid-cols-2 rounded-2xl shadow-2xl overflow-hidden">
        <div className="login-info-panel text-white p-8 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-3 mb-6">
              <div className="w-10 h-10 rounded-xl bg-violet-600 flex items-center justify-center">
                <ShieldCheck className="w-6 h-6 text-white" />
              </div>
              <div>
                <h1 className="text-xl font-bold">PharmaLead AI</h1>
                <p className="text-xs text-teal-300">Smart Healthcare & Pharma Sales Platform</p>
              </div>
            </div>
            <h2 className="text-2xl font-semibold leading-snug mb-3">
              Turn Healthcare Inquiries Into Closed Deals Faster
            </h2>
            <p className="text-sm text-slate-300 leading-relaxed">
              Bring together doctor, hospital, and lab inquiries from events, websites, and partner networks—with clear lead scoring, automatic rep matching, and safe outreach drafts.
            </p>
          </div>

          <div className="mt-8 space-y-2.5 bg-navy-900/60 p-4 rounded-xl border border-navy-700">
            <div className="flex items-center gap-2 text-xs font-semibold text-violet-300 uppercase tracking-wider">
              <Sparkles className="w-3.5 h-3.5" />
              Quick Demo Role Access
            </div>
            {DEMO_ACCOUNTS.map((acct) => (
              <button
                key={acct.email}
                type="button"
                disabled={submitting}
                onClick={() => quickLogin(acct)}
                className="w-full text-left px-3 py-2 rounded-lg bg-navy-800 hover:bg-violet-700/40 border border-navy-700 transition-colors"
              >
                <div className="flex justify-between items-center text-sm font-medium">
                  <span>{acct.label}</span>
                  <span className="text-xs text-teal-300">{acct.email}</span>
                </div>
                <div className="text-xs text-slate-400">{acct.desc}</div>
              </button>
            ))}
            <div className="grid grid-cols-2 gap-2 pt-1">
              <Link to="/hospital-access?view=apply" className="rounded-lg border border-violet-500/50 bg-violet-700/30 px-3 py-2.5 text-center text-xs font-semibold text-violet-100 hover:bg-violet-700/60">
                Hospital application
              </Link>
              <Link to="/hospital-access?view=track" className="rounded-lg border border-navy-600 bg-navy-800 px-3 py-2.5 text-center text-xs font-semibold text-slate-200 hover:bg-navy-700">
                Track application ID
              </Link>
            </div>
          </div>
        </div>

        <div className="p-8 flex flex-col justify-center">
          <h3 className="text-xl font-bold text-navy-800 mb-1">{mode === "login" ? "Sign in to Workspace" : "Create a staff account"}</h3>
          <p className="text-sm text-slate-500 mb-6">{mode === "login" ? "Enter your credentials or choose a demo role." : "Manager and representative accounts require administrator approval before sign-in."}</p>

          {error && (
            <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
              {error}
            </div>
          )}

          {mode === "login" ? (
            <>
              <form onSubmit={handleSubmit} className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">Work Email</label>
                  <div className="relative">
                    <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-teal-500" />
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-1">Password</label>
                  <div className="relative">
                    <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-teal-500" />
                  </div>
                </div>

                <button type="submit" disabled={submitting} className="w-full rounded-lg border-2 border-teal-400 bg-navy-800 py-2.5 text-sm font-semibold text-white shadow-md transition-colors hover:border-teal-300 hover:bg-navy-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-400 disabled:opacity-60">
                  {submitting ? "Signing in..." : "Sign In"}
                </button>
              </form>

              <button type="button" onClick={() => { setMode("signup"); setError(""); }} className="mt-4 inline-flex items-center justify-center gap-2 rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold text-navy-800 hover:bg-slate-50">
                <UserPlus className="h-4 w-4" /> Create a Manager or Representative Account
              </button>

              <div className="mt-6 pt-5 border-t border-slate-100 text-xs text-slate-500 space-y-1">
                <div><span className="font-semibold">Admin demo:</span> admin@pharmalead.ai / Admin@123 (unless changed)</div>
                <div>Admins can change their ID or password from Workspace Settings after signing in.</div>
                <div><span className="font-semibold">Manager:</span> manager@pharmalead.ai / Manager@123</div>
                <div><span className="font-semibold">Sales Rep:</span> rep@pharmalead.ai / Rep@123</div>
              </div>
            </>
          ) : (
            <form onSubmit={handleRegister} className="space-y-3">
              <label className="block text-xs font-medium text-slate-600">Account type
                <select required value={signup.role} onChange={(e) => updateSignup("role", e.target.value)} className={`${fieldClass} mt-1 bg-white`}>
                  <option value="manager">Sales Manager</option>
                  <option value="rep">Sales Representative</option>
                </select>
              </label>
              <label className="block text-xs font-medium text-slate-600">Full name
                <input required minLength={2} maxLength={120} value={signup.name} onChange={(e) => updateSignup("name", e.target.value)} className={`${fieldClass} mt-1`} autoComplete="name" />
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <label className="block text-xs font-medium text-slate-600">Employee ID (4 digits)
                  <input required pattern="[0-9]{4}" maxLength={4} inputMode="numeric" value={signup.employee_id} onChange={(e) => updateSignup("employee_id", e.target.value.replace(/\D/g, "").slice(0, 4))} className={`${fieldClass} mt-1`} />
                </label>
                <label className="block text-xs font-medium text-slate-600">Phone number
                  <input required type="tel" minLength={6} maxLength={40} value={signup.phone} onChange={(e) => updateSignup("phone", e.target.value)} className={`${fieldClass} mt-1`} autoComplete="tel" />
                </label>
              </div>
              <label className="block text-xs font-medium text-slate-600">Email address
                <input required type="email" maxLength={180} value={signup.email} onChange={(e) => updateSignup("email", e.target.value)} className={`${fieldClass} mt-1`} autoComplete="email" />
              </label>
              {signup.role === "rep" && (
                <div className="space-y-3 rounded-lg border border-slate-200 p-3">
                  <p className="text-xs font-semibold text-navy-800">Sales representative location</p>
                  <label className="block text-xs font-medium text-slate-600">Street address
                    <input required maxLength={250} value={signup.street_address} onChange={(e) => updateSignup("street_address", e.target.value)} className={`${fieldClass} mt-1`} autoComplete="street-address" />
                  </label>
                  <label className="block text-xs font-medium text-slate-600">Locality
                    <input required maxLength={120} value={signup.locality} onChange={(e) => updateSignup("locality", e.target.value)} className={`${fieldClass} mt-1`} />
                  </label>
                  <div className="grid grid-cols-2 gap-3">
                    <label className="block text-xs font-medium text-slate-600">City
                      <input required maxLength={100} value={signup.city} onChange={(e) => updateSignup("city", e.target.value)} className={`${fieldClass} mt-1`} />
                    </label>
                    <label className="block text-xs font-medium text-slate-600">Taluk
                      <input required maxLength={100} value={signup.taluk} onChange={(e) => updateSignup("taluk", e.target.value)} className={`${fieldClass} mt-1`} />
                    </label>
                    <label className="block text-xs font-medium text-slate-600">District
                      <input required maxLength={100} value={signup.district} onChange={(e) => updateSignup("district", e.target.value)} className={`${fieldClass} mt-1`} />
                    </label>
                    <label className="block text-xs font-medium text-slate-600">State
                      <input required maxLength={100} value={signup.state} onChange={(e) => updateSignup("state", e.target.value)} className={`${fieldClass} mt-1`} />
                    </label>
                  </div>
                </div>
              )}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <label className="block text-xs font-medium text-slate-600">Password (12+ characters)
                  <input required type="password" minLength={12} maxLength={72} autoComplete="new-password" value={signup.password} onChange={(e) => updateSignup("password", e.target.value)} className={`${fieldClass} mt-1`} />
                </label>
                <label className="block text-xs font-medium text-slate-600">Confirm password
                  <input required type="password" minLength={12} maxLength={72} autoComplete="new-password" value={signup.password_confirmation} onChange={(e) => updateSignup("password_confirmation", e.target.value)} className={`${fieldClass} mt-1`} />
                </label>
              </div>
              <button type="submit" disabled={submitting} className="w-full py-2.5 bg-navy-800 hover:bg-navy-700 text-white font-medium rounded-lg text-sm transition-colors disabled:opacity-60">
                {submitting ? "Submitting request..." : "Request Account"}
              </button>
              <button type="button" onClick={() => { setMode("login"); setError(""); }} className="w-full text-sm font-semibold text-teal-700 hover:text-teal-900">Back to sign in</button>
            </form>
          )}

        </div>
      </div>
    </div>
  );
}
