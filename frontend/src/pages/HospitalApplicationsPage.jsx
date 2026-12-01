import React, { useEffect, useState } from "react";
import { Building2, Check, Download, Eye, RefreshCw, RotateCw, ShieldAlert } from "lucide-react";
import { api, downloadBlob } from "../api/client";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { Modal } from "../components/Modal";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

const STATUSES = ["Pending Verification", "Under Review", "Approved", "Rejected", "Correction Required"];
const STATUS_STYLES = {
  "Pending Verification": "border-amber-300 bg-amber-50 text-amber-800",
  "Under Review": "border-blue-300 bg-blue-50 text-blue-800",
  "Correction Required": "border-orange-300 bg-orange-50 text-orange-800",
  Approved: "border-teal-300 bg-teal-50 text-teal-800",
  Rejected: "border-red-300 bg-red-50 text-red-800",
};
const CHECK_STYLES = {
  match: "border-teal-300 bg-teal-50 text-teal-800",
  possible_match: "border-blue-300 bg-blue-50 text-blue-800",
  mismatch: "border-red-300 bg-red-50 text-red-800",
  expired: "border-red-300 bg-red-50 text-red-800",
  not_found: "border-amber-300 bg-amber-50 text-amber-800",
  not_checked: "border-slate-300 bg-slate-100 text-slate-700",
};
const SCREENING_STYLES = {
  potential_match: "border-teal-300 bg-teal-50 text-teal-800",
  needs_attention: "border-red-300 bg-red-50 text-red-800",
  manual_review: "border-amber-300 bg-amber-50 text-amber-800",
};

function StatusBadge({ status }) {
  return <span className={`inline-flex whitespace-nowrap rounded-full border px-2.5 py-1 text-xs font-semibold ${STATUS_STYLES[status] || "border-slate-300 bg-slate-100 text-slate-700"}`}>{status}</span>;
}

function ScreeningBadge({ screening }) {
  return <span className={`inline-flex whitespace-nowrap rounded-full border px-2.5 py-1 text-xs font-semibold ${SCREENING_STYLES[screening?.status] || SCREENING_STYLES.manual_review}`}>{screening?.label || "Manual review needed"}</span>;
}

function VerificationChecks({ document }) {
  const checks = document?.verification_result?.checks || {};
  const labels = { license_id: "Licence ID", hospital_name: "Hospital name", expiry_date: "Expiry date" };
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold text-navy-800">Document text checks</h3><span className="rounded-full border border-slate-300 bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600">OCR: {document?.ocr_status || "not run"}</span></div>
      <p className="text-xs leading-relaxed text-slate-500">These checks compare extracted text with the application. They do not confirm that a licence is genuine.</p>
      {Object.entries(labels).map(([key, label]) => {
        const check = checks[key] || { state: "not_checked", message: "No result available. Run the document checks." };
        return <div key={key} className={`rounded-lg border p-3 ${CHECK_STYLES[check.state] || CHECK_STYLES.not_checked}`}><div className="flex flex-wrap items-center justify-between gap-2"><span className="text-sm font-semibold">{label}</span><span className="text-[11px] font-bold uppercase tracking-wide">{check.state.replaceAll("_", " ")}</span></div><p className="mt-1 text-xs leading-relaxed">{check.message}</p>{check.expected && <p className="mt-1 break-words text-xs">Submitted: <strong>{check.expected}</strong>{check.found ? <> · Extracted: <strong>{check.found}</strong></> : null}</p>}</div>;
      })}
      {document?.verification_result?.ocr_message && <p className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-800">{document.verification_result.ocr_message}</p>}
    </div>
  );
}

export function HospitalApplicationsPage() {
  const { addToast } = useToast();
  const { user } = useAuth();
  const isRepresentative = user?.role === "rep";
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(null);
  const [details, setDetails] = useState(null);
  const [status, setStatus] = useState("");
  const [remarks, setRemarks] = useState("");
  const [manualConfirmed, setManualConfirmed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [checking, setChecking] = useState(false);
  const [preview, setPreview] = useState(null);
  const [previewLoading, setPreviewLoading] = useState(false);

  const loadApplications = async () => {
    setLoading(true);
    try {
      setApplications(await api.get("/hospital-applications"));
    } catch (error) {
      addToast(error.message || "Could not load hospital applications", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadApplications(); }, []);
  useEffect(() => () => { if (preview?.url) URL.revokeObjectURL(preview.url); }, [preview]);

  const openReview = async (application) => {
    setSelected(application);
    setDetails(null);
    setPreview(null);
    setManualConfirmed(false);
    setStatus(isRepresentative ? "" : application.status);
    setRemarks(isRepresentative ? "" : application.status_note || "");
    try {
      const full = await api.get(`/hospital-applications/${encodeURIComponent(application.application_number)}`);
      setDetails(full);
      setStatus(isRepresentative ? "" : full.status);
      setRemarks(isRepresentative ? "" : full.status_note || "");
    } catch (error) {
      addToast(error.message || "Could not load application details", "error");
      setSelected(null);
    }
  };

  const refreshDetails = async () => {
    if (!selected) return;
    const full = await api.get(`/hospital-applications/${encodeURIComponent(selected.application_number)}`);
    setDetails(full);
    setStatus(isRepresentative ? "" : full.status);
    if (!isRepresentative) setRemarks(full.status_note || "");
    setApplications((rows) => rows.map((row) => row.application_number === full.application_number ? full : row));
  };

  const reviewDocument = async () => {
    setChecking(true);
    try {
      await api.post(`/hospital-applications/${encodeURIComponent(selected.application_number)}/verify-document`, {});
      await refreshDetails();
      addToast("Document text checks are ready. Confirm the licence independently before approval.");
    } catch (error) {
      addToast(error.message || "Could not run document checks", "error");
    } finally {
      setChecking(false);
    }
  };

  const saveDecision = async () => {
    setSaving(true);
    try {
      const updated = await api.patch(`/hospital-applications/${encodeURIComponent(selected.application_number)}`, {
        status,
        status_note: remarks,
        manual_verification_confirmed: status === "Approved" && manualConfirmed,
      });
      setDetails((current) => ({ ...current, ...updated }));
      setApplications((rows) => rows.map((row) => row.application_number === updated.application_number ? { ...row, ...updated } : row));
      addToast(status === "Approved" ? "Hospital verified and portal access enabled" : status === "Correction Required" ? "Correction request sent to the hospital" : "Application updated");
      setSelected(null);
      setPreview(null);
    } catch (error) {
      addToast(error.message || "Could not update application", "error");
    } finally {
      setSaving(false);
    }
  };

  const viewDocument = async (document) => {
    setPreviewLoading(true);
    try {
      const blob = await api.download(`/hospital-applications/${encodeURIComponent(selected.application_number)}/documents/${document.id}`);
      if (preview?.url) URL.revokeObjectURL(preview.url);
      setPreview({ url: URL.createObjectURL(blob), type: document.content_type, filename: document.filename, blob });
    } catch (error) {
      addToast(error.message || "Could not open licence document", "error");
    } finally {
      setPreviewLoading(false);
    }
  };

  const downloadDocument = async (document) => {
    try {
      const blob = await api.download(`/hospital-applications/${encodeURIComponent(selected.application_number)}/documents/${document.id}`);
      downloadBlob(blob, document.filename);
    } catch (error) {
      addToast(error.message || "Could not download licence document", "error");
    }
  };

  if (loading) return <LoadingSkeleton rows={6} />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><div className="flex items-center gap-2 text-teal-700"><Building2 className="h-5 w-5" /><span className="text-xs font-semibold uppercase tracking-wider">Partner onboarding</span></div><h1 className="mt-1 text-2xl font-bold text-navy-800">Hospital licence verification</h1><p className="mt-1 text-sm text-slate-500">{isRepresentative ? "Review hospitals assigned to your territory, inspect their submitted documents and verify licences with the issuing authority." : "Review applications, inspect documents, record remarks and make the final verification decision."}</p></div>
        <button type="button" onClick={loadApplications} className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"><RefreshCw className="h-4 w-4" /> Refresh</button>
      </div>

      <div className="card-surface overflow-hidden">
        {applications.length === 0 ? <div className="px-6 py-16 text-center"><Building2 className="mx-auto h-9 w-9 text-slate-400" /><h2 className="mt-3 font-semibold text-navy-800">No hospital applications yet</h2><p className="mt-1 text-sm text-slate-500">New submissions will appear here for review.</p></div> : (
          <div className="overflow-x-auto">
            <table className="min-w-[1200px] w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="p-4">Application ID</th><th className="p-4">Hospital name</th><th className="p-4">Licence ID</th><th className="p-4">Territory / rep</th><th className="p-4">Document screening</th><th className="p-4">Application date</th><th className="p-4">Verification status</th><th className="p-4">Action</th></tr></thead>
              <tbody className="divide-y divide-slate-200">
                {applications.map((application) => <tr key={application.application_number} className="hover:bg-slate-50/70"><td className="p-4 font-mono text-xs font-semibold text-teal-700">{application.application_number}</td><td className="p-4"><p className="font-semibold text-navy-800">{application.hospital_name}</p><p className="mt-0.5 text-xs text-slate-500">{application.email}</p></td><td className="p-4 text-slate-700">{application.license_id}</td><td className="p-4"><p className="text-xs text-slate-600">{application.territory}</p><p className="mt-0.5 text-xs font-medium text-navy-800">{application.assigned_rep?.name || application.recommended_rep?.name || "No rep matched"}</p></td><td className="p-4"><ScreeningBadge screening={application.ai_screening} /></td><td className="whitespace-nowrap p-4 text-slate-500">{new Date(application.created_at).toLocaleDateString()}</td><td className="p-4"><StatusBadge status={application.status} /></td><td className="p-4"><button type="button" onClick={() => openReview(application)} className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"><Eye className="h-4 w-4" /> Review</button></td></tr>)}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal open={Boolean(selected)} onClose={() => { setSelected(null); setPreview(null); }} title={`Review ${selected?.application_number || "hospital application"}`} maxWidth="max-w-6xl">
        {!details ? <LoadingSkeleton rows={4} /> : (
          <div className="space-y-6">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {[ ["Hospital", details.hospital_name], ["Licence ID / KPME", details.license_id], ["Email", details.email], ["Contact number", details.phone], ["Application date", new Date(details.created_at).toLocaleString()], ["Current status", <StatusBadge status={details.status} />] ].map(([label, value]) => <div key={label} className="rounded-lg border border-slate-200 bg-slate-50 p-3"><p className="text-xs text-slate-500">{label}</p><div className="mt-1 break-words text-sm font-semibold text-navy-800">{value}</div></div>)}
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 sm:col-span-2 lg:col-span-3"><p className="text-xs text-slate-500">Hospital address</p><p className="mt-1 text-sm font-medium text-navy-800">{details.address}</p></div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div><h3 className="font-semibold text-navy-800">Document screening & location routing</h3><p className="mt-1 max-w-3xl text-xs leading-relaxed text-slate-600">{details.ai_screening?.message}</p></div>
                <ScreeningBadge screening={details.ai_screening} />
              </div>
              <div className="mt-3 grid gap-3 sm:grid-cols-2 text-xs">
                <p><span className="font-semibold text-slate-700">Territory from address:</span> <span className="text-slate-600">{details.territory}</span></p>
                <p><span className="font-semibold text-slate-700">{details.assigned_rep ? "Assigned representative:" : "Suggested representative:"}</span> <span className="text-slate-600">{details.assigned_rep?.name || details.recommended_rep?.name || "No active representative matched this location"}</span>{(details.assigned_rep || details.recommended_rep) && <span className="text-slate-500"> · {(details.assigned_rep || details.recommended_rep).territory} · {(details.assigned_rep || details.recommended_rep).availability}</span>}</p>
              </div>
              <p className="mt-3 text-xs leading-relaxed text-amber-800">Text matching cannot prove licence authenticity. Verify the registration directly with the issuing authority or other reliable evidence before approving. Hospitals are routed to an active representative with capacity in the closest matching territory.</p>
            </div>

            <div className="grid gap-6 xl:grid-cols-[1fr_1fr]">
              <section className="space-y-4">
                <div className="rounded-xl border border-slate-200 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2"><div><h3 className="font-semibold text-navy-800">Uploaded licence document</h3><p className="mt-1 text-xs text-slate-500">Documents are stored privately and accessible only to admins and the assigned representative.</p></div><button type="button" disabled={!details.document || previewLoading} onClick={() => details.document && viewDocument(details.document)} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"><Eye className="h-4 w-4" />{previewLoading ? "Opening…" : "Open document"}</button></div>
                  {details.document ? <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-50 p-3"><div className="min-w-0"><p className="truncate text-sm font-medium text-slate-700">{details.document.filename}</p><p className="text-xs text-slate-500">{(details.document.file_size / 1024).toFixed(0)} KB · {details.document.content_type}</p></div><button type="button" onClick={() => downloadDocument(details.document)} className="inline-flex items-center gap-1.5 text-xs font-semibold text-teal-700 hover:text-teal-900"><Download className="h-4 w-4" /> Download</button></div> : <p className="mt-3 text-sm text-amber-700">No document is attached.</p>}
                  {(details.documents || []).length > 1 && <div className="mt-3 space-y-2"><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Earlier document submissions</p>{details.documents.slice(1).map((document) => <div key={document.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2"><div><p className="text-xs font-medium text-slate-700">{document.filename}</p><p className="text-[11px] text-slate-500">{new Date(document.created_at).toLocaleString()}</p></div><div className="flex items-center gap-3"><button type="button" onClick={() => viewDocument(document)} className="text-xs font-semibold text-teal-700 hover:text-teal-900">Open</button><button type="button" onClick={() => downloadDocument(document)} className="text-xs font-semibold text-teal-700 hover:text-teal-900">Download</button></div></div>)}</div>}
                  {preview && <div className="mt-4 overflow-hidden rounded-lg border border-slate-200 bg-slate-100">{preview.type === "application/pdf" ? <iframe title="Hospital licence preview" src={preview.url} className="h-[480px] w-full" /> : <img src={preview.url} alt="Uploaded hospital licence" className="mx-auto max-h-[480px] max-w-full object-contain" />}</div>}
                </div>
                <div className="rounded-xl border border-slate-200 p-4"><VerificationChecks document={details.document} /><button type="button" disabled={!details.document || checking} onClick={reviewDocument} className="mt-4 inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"><RotateCw className="h-4 w-4" />{checking ? "Checking document…" : "Run text checks again"}</button></div>
              </section>

              <section className="space-y-4">
                <div className="rounded-xl border border-amber-300 bg-amber-50 p-4"><div className="flex gap-2"><ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" /><div><h3 className="font-semibold text-amber-900">Manual verification is required</h3><p className="mt-1 text-xs leading-relaxed text-amber-800">OCR only extracts and compares text. It cannot prove a licence is genuine. Check the issuing authority&apos;s records or other reliable evidence before approving.</p></div></div></div>
                <div className="rounded-xl border border-slate-200 p-4"><h3 className="font-semibold text-navy-800">Verification decision</h3><label htmlFor="hospital-status" className="mb-1 mt-3 block text-xs font-semibold text-slate-600">Status</label><select id="hospital-status" value={status} onChange={(e) => { setStatus(e.target.value); setManualConfirmed(false); }} disabled={details.status === "Approved" || details.status === "Rejected"} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-700 focus:border-teal-500 focus:outline-none focus:ring-2 focus:ring-teal-100">{isRepresentative && <option value="">Choose a decision</option>}{(isRepresentative ? ["Approved", "Correction Required"] : STATUSES).map((value) => <option key={value}>{value}</option>)}</select><label htmlFor="hospital-remarks" className="mb-1 mt-4 block text-xs font-semibold text-slate-600">{isRepresentative ? (status === "Approved" ? "Issuing-authority verification evidence" : "Verification remarks for hospital") : "Verification remarks for hospital"}</label><textarea id="hospital-remarks" rows={4} maxLength={500} value={remarks} onChange={(e) => setRemarks(e.target.value)} placeholder={isRepresentative ? (status === "Approved" ? "Describe where or how you confirmed this licence." : "Explain what the hospital needs to correct.") : "Explain the decision or specify the corrections required"} className="w-full resize-y rounded-lg border border-slate-300 px-3 py-2.5 text-sm text-slate-700 focus:border-teal-500 focus:outline-none focus:ring-2 focus:ring-teal-100" />
                  {status === "Approved" && <label className="mt-4 flex cursor-pointer items-start gap-2 rounded-lg border border-teal-300 bg-teal-50 p-3 text-xs leading-relaxed text-teal-900"><input type="checkbox" checked={manualConfirmed} onChange={(e) => setManualConfirmed(e.target.checked)} className="mt-0.5 h-4 w-4 accent-teal-700" /><span>I checked the issuing authority or other reliable evidence and manually confirmed this registration. OCR was not used as proof.</span></label>}
                  <button type="button" disabled={saving || (isRepresentative && !status) || (isRepresentative && !remarks.trim()) || (status === "Approved" && !manualConfirmed) || (details.status === "Approved" || details.status === "Rejected")} onClick={saveDecision} className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-navy-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-navy-700 disabled:cursor-not-allowed disabled:opacity-50">{saving ? "Saving decision…" : <><Check className="h-4 w-4" /> {isRepresentative ? (status === "Approved" ? "Verify hospital and enable portal" : "Send correction request") : "Save verification decision"}</>}</button>
                  {details.portal_access_enabled && <p className="mt-3 text-xs font-medium text-teal-700">Hospital portal access is active.</p>}
                </div>

                <div className="rounded-xl border border-slate-200 p-4"><h3 className="font-semibold text-navy-800">Verification history</h3><div className="mt-3 max-h-64 space-y-3 overflow-y-auto">{(details.verification_history || []).map((event) => <div key={event.id} className="border-l-2 border-slate-300 pl-3"><p className="text-xs font-semibold text-slate-700">{event.event_type.replaceAll("_", " ")}{event.to_status && <> · {event.to_status}</>}</p><p className="mt-0.5 text-[11px] text-slate-500">{new Date(event.created_at).toLocaleString()}</p>{event.remarks && <p className="mt-1 whitespace-pre-wrap text-xs text-slate-600">{event.remarks}</p>}</div>)}</div></div>
              </section>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
