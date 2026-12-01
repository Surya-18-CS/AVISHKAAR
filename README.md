<<<<<<< HEAD
# AVISHKAAR
Hachathon of healthcare Domain
=======
# PharmaLead AI

**AI-Powered Lead Qualification, Intelligent Assignment and Opportunity Acceleration for the Life Sciences & Pharmaceutical Industry**

PharmaLead AI is an end-to-end enterprise pharmaceutical CRM and revenue intelligence platform built with **React + Vite + Tailwind CSS + Recharts** and **Python FastAPI + SQLAlchemy + Scikit-learn**.

---

## Core Capabilities

1. **Omnichannel Lead Capture, OCR & Enrichment (`/leads/new`)**
   - Supports Healthcare Professionals (HCPs) and Institutional accounts (Hospitals, Diagnostic Labs, Clinics, Pharmacies, Distributors, Research Institutions).
   - Business card image & document upload with Tesseract OCR + automatic pure-Python fallback parser.
   - Bulk CSV import (`sample_data/sample_leads_import.csv` and `sample_data/original_hospital_leads_synthetic.csv`) and external CRM webhook (`POST /api/leads/ingest`).
   - Duplicate detection (email, phone, normalized contact+org) and **Consolidate / Merge Duplicates** workflow.
2. **Explainable AI Lead Qualification (`/qualification`)**
   - Hybrid **Scikit-learn `GradientBoostingClassifier`** conversion probability model + configurable business-criteria scoring (`0–100`).
   - Factor-level score explainability bars + Admin-configurable scoring weights.
3. **Intelligent Lead Assignment (`/assignments`)**
   - Ranks available representatives by supported city-distance estimate or territory, specialization, segment expertise, workload capacity, prior relationships, and win rate.
   - When `OPENAI_API_KEY` is configured, OpenAI can select among locally eligible representatives for new and high-priority leads, including batch leave handovers. Without it, deterministic local ranking is used.
   - Only coarse area, lead priority/type/specialty, and anonymized representative eligibility, workload, and expertise are sent for selection; names, contact details, and credentials are excluded. Local checks enforce availability and capacity before assignments are saved.
   - Setting a representative to On Leave immediately redistributes their open leads, prioritizing high-priority leads; unavailable and over-capacity representatives are excluded.
   - Notifies administrators and assigned representatives, preserves previous/new representative details in assignment history, and flags leads for admin review if no suitable capacity is available. Admins and managers can override recommendations by assigning to another eligible representative.
4. **Compliance-Aware AI Sales Assistant (`/assistant`)**
   - Generates Lead Summaries, **Next Best Action** (with recommended Channel & Timeline), Meeting Prep Briefs, Risk Alerts, Interactive Q&A, and Editable Email Drafts.
   - Works out-of-the-box with a deterministic **Rule-Based AI Fallback** (or OpenAI API if `OPENAI_API_KEY` is configured).
   - Enforces **Consent Gating** and **MLR Promotional Compliance Checks** before logging outreach.
5. **Opportunity Management, Analytics & Dashboards (`/dashboard`, `/opportunities`, `/analytics`)**
   - Dynamic KPIs calculated from live database records, Recharts visualizations, stalled opportunity detection (>7 days inactive), follow-up scheduling, notifications, audit logs, and CSV exports.
6. **Hospital Registration & Licence Verification (`/hospital-access`, `/hospital-applications`)**
   - Hospitals submit their KPME/licence details and receive a sequential application ID; a PDF, JPG or PNG soft copy is optional on initial application. Applications are routed by location to an active, in-capacity representative and appear in that representative's Hospital Applications queue.
   - Assigned representatives can verify the licence with the issuing authority, record evidence, and activate hospital portal access, or request corrections. Admins retain oversight and can review protected document previews, text checks, verification history and public remarks.
   - PyMuPDF extracts searchable PDF text; pytesseract calls the free Tesseract OCR engine for scanned PDFs and images. OCR is advisory and never declares a licence genuine.
7. **Admin Account Security (`/settings`)**
   - Signed-in admins can change their login email or password after verifying their current password. Email addresses must be unique, password changes require at least 12 characters, and admins sign in again after updating credentials. No shared hard-coded recovery key is used.
8. **Manager & Representative Registration (`/login`)**
   - Managers and sales representatives can request accounts using a unique four-digit employee ID, email, phone, and password confirmation. Representatives also provide their street, locality, city, taluk, district, and state.
   - New accounts remain inactive until an administrator approves them in Team & Access; pending representatives are excluded from lead assignment.

---

## Demo Login Credentials

| Role | Email | Password | Access Scope |
|---|---|---|---|
| **Admin** | `admin@pharmalead.ai` | `Admin@123` | Full system, user management, scoring criteria, audit logs |
| **Sales Manager** | `manager@pharmalead.ai` | `Manager@123` | Team analytics, assignments, stalled deals, reports |
| **Sales Representative** | `rep@pharmalead.ai` | `Rep@123` | Assigned Bengaluru Oncology & Diagnostics leads and opportunities |

Quick one-click demo role buttons are also available on `/login`.
The login page also includes manager and representative account registration; administrator accounts can only be created or approved by an administrator.

---

## Local Setup Instructions (Windows)

### Prerequisites
- **Python 3.11+** (tested on Python 3.12)
- **Node.js 18+ LTS & npm** (for running the Vite React frontend)
- *(Optional for OCR)* Tesseract OCR executable. PyMuPDF PDF text extraction works without it; image and scanned-PDF OCR requires the executable.

### 1. Environment Configuration
```powershell
copy .env.example .env
```
To enable OpenAI-assisted assignment, add your own `OPENAI_API_KEY` to `.env`. The deterministic assignment rules remain active when no key is configured or the OpenAI request fails.

### 2. Unified Single-Server Launch (Merged Backend + Frontend)
From the project folder, update Python dependencies and build the website bundle:
```powershell
uv pip install --python .\backend\.venv\Scripts\python.exe -r .\backend\requirements.txt
npm.cmd --prefix .\frontend install
npm.cmd --prefix .\frontend run build
```

Then run the server from the project folder (or double-click `start_pharmalead.bat`):
```powershell
.\backend\.venv\Scripts\python.exe .\run.py
```
- Unified Web App: `http://127.0.0.1:8000`
- API Docs (Swagger UI): `http://127.0.0.1:8000/docs`
- If Node.js & npm are installed and `frontend/dist` is built (`npm run build`), FastAPI automatically serves the compiled React + Vite bundle; otherwise FastAPI serves its built-in zero-Node unified web UI at `/`.

If port 8000 is already in use, start the project on port 8001 in PowerShell:
```powershell
$env:PHARMALEAD_PORT = "8001"
.\backend\.venv\Scripts\python.exe .\run.py
```

For hospital licence OCR on Windows, install the open-source Tesseract engine from [UB Mannheim's Windows builds](https://github.com/UB-Mannheim/tesseract/wiki), then set `TESSERACT_CMD` in `.env` to its executable path, for example `C:\Program Files\Tesseract-OCR\tesseract.exe`. PyMuPDF extracts searchable PDF text without Tesseract. OCR results only flag text matches, mismatches and expiry dates; an administrator must confirm the issuing authority before approving.

### 3. Separate Dev Mode (Optional, requires Node.js)
```powershell
cd backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload --port 8000
```
And in a second terminal:
```powershell
cd frontend
npm install
npm run dev
```
- Vite Dev UI: `http://localhost:5173`

---

## Testing
```powershell
cd backend
.\.venv\Scripts\python -m pytest -v
```

---

## Documentation
- System Architecture & REST API Summary: [ARCHITECTURE.md](ARCHITECTURE.md)
- Dataset Sources & Third-Party Attributions: [DATASETS_AND_ATTRIBUTION.md](DATASETS_AND_ATTRIBUTION.md)
>>>>>>> fc95aa4 (Update PharmaLead AI project)
