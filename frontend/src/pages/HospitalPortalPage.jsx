import React, { useEffect, useState } from "react";
import { ExternalLink, FileCheck2, Hospital, ShieldCheck } from "lucide-react";
import { api } from "../api/client";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { useToast } from "../context/ToastContext";

export function HospitalPortalPage() {
  const { addToast } = useToast();
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get("/hospital-applications/portal/me")
      .then(setProfile)
      .catch((error) => addToast(error.message || "Could not load the hospital portal", "error"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSkeleton rows={5} />;
  if (!profile) return <div className="card-surface p-6 text-sm text-slate-500">Hospital profile could not be loaded. Sign in again or contact PharmaLead AI.</div>;

  return (
    <div className="space-y-6">
      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="bg-navy-800 px-6 py-7 text-white sm:px-8">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-3">
              <div className="rounded-xl bg-teal-600 p-2.5"><Hospital className="h-6 w-6" /></div>
              <div><p className="text-xs font-semibold uppercase tracking-wider text-teal-200">Approved hospital partner</p><h1 className="mt-1 text-2xl font-bold">{profile.hospital_name}</h1><p className="mt-1 font-mono text-sm text-slate-300">{profile.application_number}</p></div>
            </div>
            <div className="inline-flex items-center gap-2 rounded-full border border-teal-300/30 bg-teal-500/15 px-3 py-1.5 text-sm font-semibold text-teal-100"><ShieldCheck className="h-4 w-4" /> Verified by administrator</div>
          </div>
          <p className="mt-5 max-w-2xl text-sm leading-relaxed text-slate-300">Your hospital account is active. This portal confirms your registration and gives you access to approved hospital partner features.</p>
        </div>
        <div className="grid gap-4 p-6 sm:grid-cols-2 lg:grid-cols-4 sm:px-8">
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4"><p className="text-xs text-slate-500">Licence / KPME ID</p><p className="mt-1 break-words font-semibold text-navy-800">{profile.license_id}</p></div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4"><p className="text-xs text-slate-500">Hospital email</p><p className="mt-1 break-words font-semibold text-navy-800">{profile.email}</p></div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4"><p className="text-xs text-slate-500">Contact number</p><p className="mt-1 font-semibold text-navy-800">{profile.phone}</p></div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4"><p className="text-xs text-slate-500">Approved on</p><p className="mt-1 font-semibold text-navy-800">{new Date(profile.approved_at).toLocaleDateString()}</p></div>
        </div>
        <div className="border-t border-slate-200 px-6 py-4 sm:px-8"><p className="text-xs text-slate-500">Registered address</p><p className="mt-1 text-sm text-slate-700">{profile.address}</p></div>
      </section>

      <section className="card-surface grid gap-5 p-6 md:grid-cols-[1fr_auto] md:items-center">
        <div><div className="flex items-center gap-2 text-teal-700"><FileCheck2 className="h-5 w-5" /><h2 className="font-semibold text-navy-800">Hospital verification complete</h2></div><p className="mt-2 max-w-3xl text-sm leading-relaxed text-slate-500">Your licence details were reviewed by a PharmaLead AI administrator. Automated text extraction helps identify document details but does not determine whether a licence is genuine.</p></div>
        <a href="https://pharmalead.ai" target="_blank" rel="noreferrer" className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Explore PharmaLead AI <ExternalLink className="h-4 w-4" /></a>
      </section>
    </div>
  );
}
