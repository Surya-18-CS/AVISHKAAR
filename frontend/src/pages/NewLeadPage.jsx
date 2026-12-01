import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, FileText, ScanLine, Sparkles, Upload } from "lucide-react";
import { api } from "../api/client";
import { useToast } from "../context/ToastContext";

const SOURCES = [
  "Website & Landing Pages",
  "Medical Conferences & Exhibitions",
  "Digital Campaigns & Social Media",
  "Hospital & Diagnostic Lab Inquiries",
  "Distributor & Channel Partner Registrations",
  "Sales Representatives & Field Sales Teams",
  "Webinars & Scientific Engagements",
  "CRM & External Applications",
];

const ORG_TYPES = ["Hospital", "Diagnostic Laboratory", "Clinic", "Pharmacy", "Distributor", "Research Institution"];
const SPECIALTIES = ["Oncology", "Cardiology", "Diagnostics", "Vaccines", "Immunology", "Neurology", "General Medicine"];
const INTENTS = ["Demo Request", "Quotation Request", "Product Inquiry", "Partnership", "Research Collaboration"];

export function NewLeadPage() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [ocrLoading, setOcrLoading] = useState(false);
  const [ocrMeta, setOcrMeta] = useState(null);
  const [rawText, setRawText] = useState("");
  const [csvLoading, setCsvLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [duplicates, setDuplicates] = useState([]);

  const [form, setForm] = useState({
    lead_type: "Institution",
    contact_name: "",
    designation: "",
    email: "",
    phone: "",
    organization_name: "",
    organization_type: "Hospital",
    specialty: "Oncology",
    product_interest: "",
    estimated_value: 3500000,
    purchase_intent: "Demo Request",
    location: "",
    territory: "",
    lead_source: "Hospital & Diagnostic Lab Inquiries",
    business_requirements: "",
    notes: "",
    consent_status: "Opted In",
    preferred_channel: "Virtual Meeting",
    auto_assign: true,
  });

  const updateField = (key, val) => setForm((prev) => ({ ...prev, [key]: val }));

  const handleOcrFile = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setOcrLoading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await api.post("/leads/ocr-extract", fd);
      setOcrMeta(res.ocr_engine);
      setRawText(res.raw_text);
      setForm((prev) => ({ ...prev, ...res.extracted_fields }));
      addToast(`Extracted lead fields using ${res.ocr_engine}`);
    } catch (err) {
      addToast(err.message, "error");
    } finally {
      setOcrLoading(false);
    }
  };

  const handleTextExtract = async () => {
    if (!rawText.trim()) return;
    setOcrLoading(true);
    try {
      const fd = new FormData();
      fd.append("raw_text", rawText);
      const res = await api.post("/leads/ocr-extract", fd);
      setOcrMeta(res.ocr_engine);
      setForm((prev) => ({ ...prev, ...res.extracted_fields }));
      addToast("Enriched form fields from text via NLP");
    } catch (err) {
      addToast(err.message, "error");
    } finally {
      setOcrLoading(false);
    }
  };

  const handleBulkCsv = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setCsvLoading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("auto_assign", "true");
      const res = await api.post("/leads/import", fd);
      addToast(`Imported ${res.created_count} leads (${res.skipped_duplicates.length} duplicates skipped)`);
      if (res.created_count > 0) navigate("/leads");
    } catch (err) {
      addToast(err.message, "error");
    } finally {
      setCsvLoading(false);
    }
  };

  const submitLead = async (ignoreDuplicates = false) => {
    setSubmitting(true);
    try {
      const payload = {
        ...form,
        estimated_value: Number(form.estimated_value) || 0,
        ignore_duplicate_warning: ignoreDuplicates,
      };
      const created = await api.post("/leads", payload);
      addToast(`Lead ${created.lead_code} saved (AI Score: ${created.score}/100)`);
      navigate(`/leads/${created.id}`);
    } catch (err) {
      if (err.status === 409 && err.detail?.duplicates) {
        setDuplicates(err.detail.duplicates);
        addToast("Potential duplicate lead detected — review below", "error");
      } else {
        addToast(err.message, "error");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6 max-w-5xl">
      <div>
        <h1 className="text-2xl font-bold text-navy-800">Add a New Lead</h1>
        <p className="text-sm text-slate-500">Scan a business card, paste inquiry notes, upload a spreadsheet, or fill in details manually.</p>
      </div>

      {/* OCR & Bulk Import Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="card-surface p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 font-semibold text-navy-800">
              <ScanLine className="w-5 h-5 text-teal-600" />
              Scan Business Card or Notes
            </div>
            {ocrMeta && <span className="text-xs px-2 py-0.5 rounded bg-teal-50 text-teal-700">{ocrMeta}</span>}
          </div>
          <label className="flex items-center justify-center gap-2 p-4 border-2 border-dashed border-slate-300 rounded-xl cursor-pointer hover:border-teal-500 bg-slate-50 text-sm text-slate-600">
            <Upload className="w-4 h-4 text-teal-600" />
            <span>{ocrLoading ? "Reading details..." : "Upload Business Card Photo (.png/.jpg) or Notes (.txt)"}</span>
            <input type="file" accept=".png,.jpg,.jpeg,.txt,.csv" onChange={handleOcrFile} className="hidden" />
          </label>
          <textarea
            rows={3}
            value={rawText}
            onChange={(e) => setRawText(e.target.value)}
            placeholder="Or paste email or event inquiry notes here and click Auto-Fill..."
            className="w-full p-2.5 text-xs border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-teal-500"
          />
          <button
            type="button"
            onClick={handleTextExtract}
            disabled={ocrLoading}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-teal-600 hover:bg-teal-700 text-white text-xs font-medium rounded-lg"
          >
            <Sparkles className="w-3.5 h-3.5" />
            Auto-Fill Form from Text
          </button>
        </div>

        <div className="card-surface p-5 flex flex-col justify-between space-y-3">
          <div>
            <div className="flex items-center gap-2 font-semibold text-navy-800 mb-2">
              <FileText className="w-5 h-5 text-navy-800" />
              Upload Spreadsheet (CSV)
            </div>
            <p className="text-xs text-slate-500 mb-4">
              Upload a list of contacts from events, webinars, or spreadsheets. Duplicate contacts are skipped automatically.
            </p>
          </div>
          <label className="flex items-center justify-center gap-2 p-6 border-2 border-dashed border-slate-300 rounded-xl cursor-pointer hover:border-navy-600 bg-slate-50 text-sm text-slate-600">
            <Upload className="w-4 h-4 text-navy-800" />
            <span>{csvLoading ? "Uploading contacts..." : "Choose a CSV File to Import"}</span>
            <input type="file" accept=".csv" onChange={handleBulkCsv} className="hidden" />
          </label>
        </div>
      </div>

      {/* Duplicate Warning Banner */}
      {duplicates.length > 0 && (
        <div className="p-4 rounded-xl bg-amber-50 border border-amber-300 space-y-2">
          <div className="flex items-center gap-2 font-semibold text-amber-900">
            <AlertTriangle className="w-5 h-5 text-amber-600" />
            Potential Duplicate Prospect Detected
          </div>
          {duplicates.map((d) => (
            <div key={d.id} className="text-xs text-amber-800 flex flex-wrap justify-between items-center bg-white/80 p-2 rounded border border-amber-200">
              <span>
                <b>{d.lead_code}</b>: {d.contact_name} at {d.organization_name} ({d.email}) — {d.match_reasons.join(", ")}
              </span>
              <button onClick={() => navigate(`/leads/${d.id}`)} className="text-teal-700 font-semibold underline">
                Open Existing Lead
              </button>
            </div>
          ))}
          <button
            type="button"
            onClick={() => submitLead(true)}
            className="px-3 py-1.5 bg-amber-700 text-white text-xs font-medium rounded-lg"
          >
            Create Anyway (Override Duplicate Warning)
          </button>
        </div>
      )}

      {/* Main Lead Form */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          submitLead(false);
        }}
        className="card-surface p-6 space-y-5"
      >
        <h3 className="font-semibold text-navy-800 border-b border-slate-100 pb-2">Contact & Organization Details</h3>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Lead Type *</label>
            <select value={form.lead_type} onChange={(e) => updateField("lead_type", e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg">
              <option value="Institution">Hospital / Organization</option>
              <option value="HCP">Doctor / Healthcare Professional</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Contact Person Name *</label>
            <input required value={form.contact_name} onChange={(e) => updateField("contact_name", e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Designation / Role</label>
            <input value={form.designation} onChange={(e) => updateField("designation", e.target.value)} placeholder="e.g. Chief Oncologist" className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Email *</label>
            <input required type="email" value={form.email} onChange={(e) => updateField("email", e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Phone Number *</label>
            <input required value={form.phone} onChange={(e) => updateField("phone", e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Organization Name *</label>
            <input required value={form.organization_name} onChange={(e) => updateField("organization_name", e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Organization Type *</label>
            <select value={form.organization_type} onChange={(e) => updateField("organization_type", e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg">
              {ORG_TYPES.map((o) => <option key={o} value={o}>{o}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Healthcare Specialty *</label>
            <select value={form.specialty} onChange={(e) => updateField("specialty", e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg">
              {SPECIALTIES.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Product Interest *</label>
            <input required value={form.product_interest} onChange={(e) => updateField("product_interest", e.target.value)} placeholder="e.g. Oncology Diagnostics Portfolio" className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Estimated Deal Value (INR)</label>
            <input type="number" min="0" value={form.estimated_value} onChange={(e) => updateField("estimated_value", e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Purchase Intent *</label>
            <select value={form.purchase_intent} onChange={(e) => updateField("purchase_intent", e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg">
              {INTENTS.map((i) => <option key={i} value={i}>{i}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Location *</label>
            <input required value={form.location} onChange={(e) => updateField("location", e.target.value)} placeholder="e.g. Whitefield, Bengaluru" className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Lead Source *</label>
            <select value={form.lead_source} onChange={(e) => updateField("lead_source", e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg">
              {SOURCES.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Contact Permission</label>
            <select value={form.consent_status} onChange={(e) => updateField("consent_status", e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg">
              <option value="Opted In">Agreed to Receive Updates</option>
              <option value="Pending">Waiting for Confirmation</option>
              <option value="Opted Out">Do Not Contact</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Preferred Channel</label>
            <select value={form.preferred_channel} onChange={(e) => updateField("preferred_channel", e.target.value)} className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg">
              {["Virtual Meeting", "Email", "In-Person Visit", "Phone", "Webinar"].map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Business Requirements</label>
            <textarea rows={3} value={form.business_requirements} onChange={(e) => updateField("business_requirements", e.target.value)} className="w-full p-2.5 text-sm border border-slate-300 rounded-lg" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Additional Notes</label>
            <textarea rows={3} value={form.notes} onChange={(e) => updateField("notes", e.target.value)} className="w-full p-2.5 text-sm border border-slate-300 rounded-lg" />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4 pt-2">
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={form.auto_assign} onChange={(e) => updateField("auto_assign", e.target.checked)} className="rounded" />
            Automatically score this lead and assign it to the best team member
          </label>
          <button
            type="submit"
            disabled={submitting}
            className="px-6 py-2.5 bg-navy-800 hover:bg-navy-700 text-white text-sm font-medium rounded-lg disabled:opacity-60"
          >
            {submitting ? "Saving..." : "Save Lead"}
          </button>
        </div>
      </form>
    </div>
  );
}
