import React, { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowLeft, Building2, CheckCircle2, ExternalLink, FileText, Search, ShieldCheck, UploadCloud } from "lucide-react";
import { api } from "../api/client";

const MAX_FILE_SIZE = 10 * 1024 * 1024;
const STATUS_COLORS = {
  "Pending Verification": "border-amber-200 bg-amber-50 text-amber-800",
  "Under Review": "border-blue-200 bg-blue-50 text-blue-800",
  "Correction Required": "border-orange-200 bg-orange-50 text-orange-800",
  Approved: "border-teal-200 bg-teal-50 text-teal-800",
  Rejected: "border-red-200 bg-red-50 text-red-800",
};

function StatusBadge({ status }) {
  return <span className={`inline-flex rounded-full border px-3 py-1 text-sm font-semibold ${STATUS_COLORS[status] || "border-slate-200 bg-slate-50 text-slate-700"}`}>{status}</span>;
}

function LicensePicker({ id, file, onChange, required = true }) {
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-slate-700">Hospital licence document <span className={required ? "text-red-600" : "text-slate-500"}>{required ? "*" : "(optional)"}</span></label>
      <label htmlFor={id} className="flex cursor-pointer items-center gap-3 rounded-lg border border-dashed border-slate-300 px-3 py-3 hover:border-teal-500 hover:bg-teal-50/50">
        {file ? <FileText className="h-5 w-5 shrink-0 text-teal-700" /> : <UploadCloud className="h-5 w-5 shrink-0 text-slate-400" />}
        <span className="min-w-0"><span className="block truncate text-sm font-medium text-slate-700">{file?.name || "Choose a PDF, JPG or PNG"}</span><span className="block text-xs text-slate-500">PDF, JPG or PNG · Up to 10 MB{required ? "" : " · You may submit without it"}</span></span>
        <input id={id} required={required} type="file" accept="application/pdf,image/jpeg,image/png,.pdf,.jpg,.jpeg,.png" onChange={onChange} className="sr-only" />
      </label>
    </div>
  );
}

function CompanyInfo() {
  return (
    <div className="mt-8 rounded-xl border border-white/10 bg-navy-900/50 p-4">
      <h3 className="text-sm font-semibold text-white">About PharmaLead AI</h3>
      <p className="mt-2 text-xs leading-relaxed text-slate-300">PharmaLead AI is a pharmaceutical CRM and revenue intelligence platform for the life sciences and pharmaceutical industry.</p>
      <ul className="mt-3 space-y-1.5 text-xs text-slate-300">
        <li>• Omnichannel lead capture, OCR document enrichment and duplicate review</li>
        <li>• Explainable AI lead qualification and intelligent representative assignment</li>
        <li>• Consent-aware sales assistance and compliance checks</li>
        <li>• Opportunity management, dashboards and business analytics</li>
      </ul>
      <a href="https://pharmalead.ai" target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-teal-200 hover:text-white">Explore our company website <ExternalLink className="h-3.5 w-3.5" /></a>
    </div>
  );
}

function StatusCard({ application }) {
  const submitted = application.submitted_at ? new Date(application.submitted_at).toLocaleString() : "—";
  return (
    <div className="mt-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm" aria-live="polite">
      <div className="flex items-start gap-3">
        <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-teal-600" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-navy-800">Application status</p>
          <p className="mt-1 break-all font-mono text-sm text-slate-600">{application.application_number}</p>
          <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
            <div><dt className="text-xs text-slate-500">Hospital</dt><dd className="mt-0.5 font-medium text-slate-800">{application.hospital_name}</dd></div>
            <div><dt className="text-xs text-slate-500">Submitted</dt><dd className="mt-0.5 font-medium text-slate-800">{submitted}</dd></div>
          </dl>
          <div className="mt-4"><StatusBadge status={application.status} /></div>
          {application.ai_screening && <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">Automated document screening</p>
            <p className="mt-1 text-sm font-semibold text-slate-800">{application.ai_screening.label}</p>
            <p className="mt-1 text-xs leading-relaxed text-slate-600">{application.ai_screening.message}</p>
            <p className="mt-2 text-xs text-slate-600">Text extraction status: <span className="font-semibold">{application.ocr_status?.replaceAll("_", " ") || "not run"}</span></p>
            {application.ocr_message && <p className="mt-2 text-xs text-amber-800">{application.ocr_message}</p>}
            {application.verification_notice && <p className="mt-2 text-xs leading-relaxed text-amber-800">{application.verification_notice}</p>}
          </div>}
          {application.admin_remarks && <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3"><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Admin remarks</p><p className="mt-1 whitespace-pre-wrap text-sm leading-relaxed text-slate-700">{application.admin_remarks}</p></div>}
          {application.portal_access_enabled && <div className="mt-4 rounded-lg border border-teal-200 bg-teal-50 p-3"><p className="text-sm font-semibold text-teal-900">Hospital portal access is enabled.</p><Link to="/login" className="mt-2 inline-block text-sm font-semibold text-teal-800 underline underline-offset-2">Sign in to the hospital portal</Link></div>}
          {application.status === "Rejected" && <p className="mt-3 text-xs text-slate-500">If you believe this decision needs review, contact the company using the website link.</p>}
        </div>
      </div>
    </div>
  );
}

function Field({ id, label, value, onChange, type = "text", ...props }) {
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-slate-700">{label} <span className="text-red-600">*</span></label>
      <input id={id} required type={type} value={value} onChange={onChange} className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-100" {...props} />
    </div>
  );
}

export function HospitalAccessPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = searchParams.get("view") === "track" ? "track" : "apply";
  const [form, setForm] = useState({ hospital_name: "", license_id: "", email: "", phone: "", address: "", applicant_password: "", password_confirmation: "" });
  const [correctionForm, setCorrectionForm] = useState({ email: "", hospital_name: "", license_id: "", phone: "", address: "", applicant_password: "", password_confirmation: "" });
  const [licenseFile, setLicenseFile] = useState(null);
  const [correctionFile, setCorrectionFile] = useState(null);
  const [application, setApplication] = useState(null);
  const [applicationNumber, setApplicationNumber] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [tracking, setTracking] = useState(false);

  const changeTab = (next) => {
    setError("");
    setApplication(null);
    setSearchParams({ view: next });
  };

  const chooseFile = (event, updateFile) => {
    const file = event.target.files?.[0] || null;
    setError("");
    if (file && !/\.(pdf|jpe?g|png)$/i.test(file.name)) {
      updateFile(null);
      event.target.value = "";
      setError("Choose a PDF, JPG or PNG licence document.");
      return;
    }
    if (file && file.size > MAX_FILE_SIZE) {
      updateFile(null);
      event.target.value = "";
      setError("The licence document must be 10 MB or smaller.");
      return;
    }
    updateFile(file);
  };

  const submitApplication = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    const data = new FormData();
    Object.entries(form).forEach(([key, value]) => data.append(key, value.trim()));
    if (licenseFile) data.append("license_document", licenseFile);
    try {
      const result = await api.post("/hospital-applications", data);
      setApplicationNumber(result.application_number);
      setApplication(result);
      setForm({ hospital_name: "", license_id: "", email: "", phone: "", address: "", applicant_password: "", password_confirmation: "" });
      setLicenseFile(null);
      const input = document.getElementById("hospital-license-document");
      if (input) input.value = "";
    } catch (err) {
      setError(err.message || "We could not submit the application. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const trackApplication = async (event) => {
    event.preventDefault();
    setTracking(true);
    setError("");
    setApplication(null);
    try {
      const result = await api.get(`/hospital-applications/track/${encodeURIComponent(applicationNumber.trim())}`);
      setApplication(result);
      setCorrectionForm((current) => ({ ...current, hospital_name: result.hospital_name }));
    } catch (err) {
      setError(err.message || "We could not find that application number.");
    } finally {
      setTracking(false);
    }
  };

  const submitCorrections = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    const data = new FormData();
    Object.entries(correctionForm).forEach(([key, value]) => data.append(key, value.trim()));
    data.append("license_document", correctionFile);
    try {
      const result = await api.post(`/hospital-applications/${encodeURIComponent(applicationNumber.trim())}/corrections`, data);
      setApplication(result);
      setCorrectionFile(null);
      setCorrectionForm((current) => ({ ...current, applicant_password: "", password_confirmation: "" }));
    } catch (err) {
      setError(err.message || "We could not submit the corrections. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="min-h-screen bg-transparent px-4 py-8 sm:px-6">
      <div className="mx-auto max-w-6xl overflow-hidden rounded-2xl bg-white shadow-xl">
        <div className="grid min-h-[680px] md:grid-cols-[0.85fr_1.15fr]">
          <aside className="flex flex-col justify-between bg-navy-800 p-7 text-white sm:p-9">
            <div>
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-600"><ShieldCheck className="h-6 w-6" /></div>
                <div><h1 className="font-bold">PharmaLead AI</h1><p className="text-xs text-teal-300">Hospital partner access</p></div>
              </div>
              <div className="mt-10">
                <Building2 className="h-8 w-8 text-teal-300" />
                <h2 className="mt-4 text-2xl font-semibold leading-snug">Connect your hospital with our medicine network.</h2>
                <p className="mt-3 text-sm leading-relaxed text-slate-300">Submit your hospital details and licence for review. Keep your application ID to check its status.</p>
              </div>
              <CompanyInfo />
            </div>
            <Link to="/login" className="mt-8 inline-flex items-center gap-2 text-sm font-medium text-teal-200 hover:text-white"><ArrowLeft className="h-4 w-4" /> Back to sign in</Link>
          </aside>

          <section className="p-6 sm:p-9">
            <div className="border-b border-slate-200">
              <div className="flex gap-6">
                <button type="button" onClick={() => changeTab("apply")} className={`border-b-2 pb-3 text-sm font-semibold ${tab === "apply" ? "border-teal-600 text-teal-700" : "border-transparent text-slate-500 hover:text-navy-800"}`}>Hospital application</button>
                <button type="button" onClick={() => changeTab("track")} className={`border-b-2 pb-3 text-sm font-semibold ${tab === "track" ? "border-teal-600 text-teal-700" : "border-transparent text-slate-500 hover:text-navy-800"}`}>Track application</button>
              </div>
            </div>

            {tab === "apply" ? (
              <div className="pt-6">
                <h3 className="text-xl font-bold text-navy-800">Apply for hospital verification</h3>
                <p className="mt-1 text-sm text-slate-500">Complete the hospital details to apply. Attaching a licence soft copy is optional; without one, an administrator may request it or verify the licence with the issuing authority.</p>
                {application ? (
                  <div className="mt-6 rounded-xl border border-teal-200 bg-teal-50 p-5" aria-live="polite">
                    <CheckCircle2 className="h-6 w-6 text-teal-700" />
                    <h4 className="mt-3 font-semibold text-teal-900">Application submitted successfully</h4>
                    <p className="mt-1 text-sm text-teal-800">Save this application ID to track your verification status.</p>
                    <div className="mt-4 rounded-lg border border-teal-200 bg-white px-4 py-3 font-mono text-lg font-bold tracking-wide text-navy-800">{application.application_number}</div>
                    <div className="mt-4 rounded-lg border border-slate-200 bg-white p-3">
                      <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">Automated document screening</p>
                      <p className="mt-1 text-sm font-semibold text-slate-800">{application.ai_screening?.label || "Manual review needed"}</p>
                      <p className="mt-1 text-xs leading-relaxed text-slate-600">{application.ai_screening?.message}</p>
                      <p className="mt-2 text-xs text-slate-600">Text extraction status: <span className="font-semibold">{application.ocr_status?.replaceAll("_", " ") || "not run"}</span></p>
                      {application.ocr_message && <p className="mt-2 text-xs text-amber-800">{application.ocr_message}</p>}
                      {application.verification_notice && <p className="mt-2 text-xs leading-relaxed text-amber-800">{application.verification_notice}</p>}
                    </div>
                    <button type="button" onClick={() => { setApplicationNumber(application.application_number); changeTab("track"); }} className="mt-4 text-sm font-semibold text-teal-800 underline underline-offset-2">Track this application</button>
                    <p className="mt-3 text-xs text-teal-800">You can sign in to the hospital portal using the password you set after your application is approved.</p>
                  </div>
                ) : (
                  <form onSubmit={submitApplication} className="mt-6 space-y-4">
                    <Field id="hospital-name" label="Hospital name" value={form.hospital_name} onChange={(e) => setForm({ ...form, hospital_name: e.target.value })} minLength={2} maxLength={200} placeholder="e.g. City Care Hospital" />
                    <Field id="hospital-license-id" label="Hospital licence ID / KPME registration number" value={form.license_id} onChange={(e) => setForm({ ...form, license_id: e.target.value })} minLength={2} maxLength={100} placeholder="Enter the registration number" />
                    <LicensePicker id="hospital-license-document" file={licenseFile} onChange={(event) => chooseFile(event, setLicenseFile)} required={false} />
                    <div className="grid gap-4 sm:grid-cols-2">
                      <Field id="hospital-email" label="Hospital email ID" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} type="email" maxLength={180} placeholder="admin@hospital.org" />
                      <Field id="hospital-phone" label="Hospital contact number" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} type="tel" minLength={6} maxLength={40} placeholder="+91 98765 43210" />
                    </div>
                    <div><label htmlFor="hospital-address" className="mb-1 block text-sm font-medium text-slate-700">Hospital address <span className="text-red-600">*</span></label><textarea id="hospital-address" required minLength={8} maxLength={1000} rows={3} value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} placeholder="Street, city, state and postal code" className="w-full resize-y rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-100" /></div>
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                      <h4 className="text-sm font-semibold text-navy-800">Set your hospital portal password</h4>
                      <p className="mt-1 text-xs text-slate-500">This account remains inactive until an administrator approves the licence.</p>
                      <div className="mt-3 grid gap-3 sm:grid-cols-2">
                        <Field id="hospital-password" label="Password (12+ characters)" value={form.applicant_password} onChange={(e) => setForm({ ...form, applicant_password: e.target.value })} type="password" minLength={12} maxLength={72} autoComplete="new-password" />
                        <Field id="hospital-password-confirm" label="Confirm password" value={form.password_confirmation} onChange={(e) => setForm({ ...form, password_confirmation: e.target.value })} type="password" minLength={12} maxLength={72} autoComplete="new-password" />
                      </div>
                    </div>
                    {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-700">{error}</p>}
                    <button type="submit" disabled={submitting} className="w-full rounded-lg border-2 border-teal-400 bg-navy-800 px-4 py-3 text-sm font-semibold text-white shadow-md transition-colors hover:border-teal-300 hover:bg-navy-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-400 disabled:cursor-not-allowed disabled:opacity-50">{submitting ? "Submitting application…" : "Submit application"}</button>
                  </form>
                )}
              </div>
            ) : (
              <div className="pt-6">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-50 text-teal-700"><Search className="h-5 w-5" /></div>
                <h3 className="mt-4 text-xl font-bold text-navy-800">Track your application</h3>
                <p className="mt-1 text-sm text-slate-500">Enter the application ID shown after you submitted the form.</p>
                <form onSubmit={trackApplication} className="mt-6 space-y-4">
                  <Field id="application-number" label="Application ID" value={applicationNumber} onChange={(e) => setApplicationNumber(e.target.value)} placeholder="HOSP-2026-0001" autoCapitalize="characters" />
                  {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-700">{error}</p>}
                  <button type="submit" disabled={tracking} className="w-full rounded-lg border-2 border-teal-400 bg-navy-800 px-4 py-3 text-sm font-semibold text-white shadow-md transition-colors hover:border-teal-300 hover:bg-navy-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-400 disabled:opacity-50">{tracking ? "Checking status…" : "Track application"}</button>
                </form>
                {application && <StatusCard application={application} />}
                {application?.status === "Correction Required" && (
                  <form onSubmit={submitCorrections} className="mt-5 space-y-4 rounded-xl border border-orange-200 bg-orange-50/50 p-4">
                    <div><h4 className="font-semibold text-orange-900">Submit the requested corrections</h4><p className="mt-1 text-sm text-orange-800">Use the original hospital email to confirm the application, update the details and upload a corrected licence.</p></div>
                    <Field id="correction-email" label="Original hospital email" value={correctionForm.email} onChange={(e) => setCorrectionForm({ ...correctionForm, email: e.target.value })} type="email" maxLength={180} />
                    <Field id="correction-hospital-name" label="Hospital name" value={correctionForm.hospital_name} onChange={(e) => setCorrectionForm({ ...correctionForm, hospital_name: e.target.value })} minLength={2} maxLength={200} />
                    <Field id="correction-license-id" label="Hospital licence ID / KPME registration number" value={correctionForm.license_id} onChange={(e) => setCorrectionForm({ ...correctionForm, license_id: e.target.value })} minLength={2} maxLength={100} />
                    <div className="grid gap-3 sm:grid-cols-2">
                      <Field id="correction-phone" label="Hospital contact number" value={correctionForm.phone} onChange={(e) => setCorrectionForm({ ...correctionForm, phone: e.target.value })} type="tel" minLength={6} maxLength={40} />
                      <Field id="correction-address" label="Hospital address" value={correctionForm.address} onChange={(e) => setCorrectionForm({ ...correctionForm, address: e.target.value })} minLength={8} maxLength={1000} />
                    </div>
                    <LicensePicker id="correction-license-document" file={correctionFile} onChange={(event) => chooseFile(event, setCorrectionFile)} />
                    <div className="grid gap-3 sm:grid-cols-2">
                      <Field id="correction-password" label="Set portal password (if not set)" value={correctionForm.applicant_password} onChange={(e) => setCorrectionForm({ ...correctionForm, applicant_password: e.target.value })} type="password" minLength={12} maxLength={72} />
                      <Field id="correction-password-confirm" label="Confirm password" value={correctionForm.password_confirmation} onChange={(e) => setCorrectionForm({ ...correctionForm, password_confirmation: e.target.value })} type="password" minLength={12} maxLength={72} />
                    </div>
                    {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
                    <button type="submit" disabled={submitting || !correctionFile} className="w-full rounded-lg bg-orange-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-orange-800 disabled:opacity-50">{submitting ? "Sending corrections…" : "Resubmit for verification"}</button>
                  </form>
                )}
              </div>
            )}
          </section>
        </div>
      </div>
    </main>
  );
}
