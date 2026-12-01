# PharmaLead AI - Submission README

## Problem
Pharmaceutical and life-sciences sales teams lose time on fragmented lead capture, inconsistent qualification, manual territory assignment, compliance review, and hospital licence processing. Important opportunities can remain without clear ownership or timely follow-up.

## Solution
PharmaLead AI is an end-to-end pharmaceutical CRM and revenue intelligence application. It provides:

- Omnichannel lead capture, OCR, CSV import, duplicate detection, and lead merging
- Explainable lead qualification using machine learning and configurable business criteria
- Territory, specialization, workload, relationship, and win-rate-based representative assignment
- Opportunity tracking, follow-up management, notifications, analytics, and CSV exports
- Compliance-aware AI assistance for summaries, next actions, meeting briefs, email drafts, and MLR checks
- Hospital licence applications, OCR-assisted screening, representative routing, verification history, and portal activation
- Role-based access for administrators, managers, representatives, and hospital users

## Tech Stack
- **Frontend:** React, Vite, Tailwind CSS, Recharts
- **Backend:** Python, FastAPI, SQLAlchemy, Pydantic
- **Database:** SQLite for local/demo use
- **AI/ML:** Scikit-learn, gradient boosting/logistic scoring, deterministic rule-based fallback
- **Document/OCR:** PyMuPDF, Pillow, pytesseract/Tesseract
- **Authentication:** JWT, bcrypt
- **Testing:** pytest and FastAPI TestClient

## Datasets
- Deterministically generated synthetic pharmaceutical lead/conversion records
- Synthetic demo seed data for leads, opportunities, representatives, notifications, and audit trails
- Synthetic CSV and generated business-card files for import and OCR demonstrations
- No real patient data or proprietary CRM exports are included

Full dataset and third-party details are in `DATASETS_AND_ATTRIBUTION.md`.

## AI Tools and Models
- Scikit-learn conversion probability and configurable scoring logic
- Explainable score factors and priority calculation
- Rule-based sales-assistant fallback
- Optional OpenAI-assisted assignment and assistant features through `OPENAI_API_KEY`
- OCR and extracted-text checks for document intake
- Licence OCR is advisory only; final verification requires human authority confirmation

## Setup Instructions

### Prerequisites
- Windows
- Python 3.11 or newer
- Node.js 18 or newer and npm
- Optional: Tesseract OCR executable

### Windows setup
```powershell
cd <project-folder>
copy .env.example .env

uv pip install --python .\backend\.venv\Scripts\python.exe -r .\backend\requirements.txt
npm.cmd --prefix .\frontend install
npm.cmd --prefix .\frontend run build

.\backend\.venv\Scripts\python.exe .\run.py
```

Open:
- Unified application: `http://127.0.0.1:8000`
- API documentation: `http://127.0.0.1:8000/docs`

To use another port:
```powershell
$env:PHARMALEAD_PORT = "8001"
.\backend\.venv\Scripts\python.exe .\run.py
```

Optional environment settings can be placed in `.env`, including `OPENAI_API_KEY` and `TESSERACT_CMD`.

### Demo credentials
| Role | Email | Password |
|---|---|---|
| Admin | `admin@pharmalead.ai` | `Admin@123` |
| Sales Manager | `manager@pharmalead.ai` | `Manager@123` |
| Sales Representative | `rep@pharmalead.ai` | `Rep@123` |

## Testing
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

## Demo Assets
- Demo video: `docs/pharmalead_demo.mp4`
- UI screenshots: `docs/screenshots/`
- Import/OCR sample files: `sample_data/`

## Source Repository
Add the public source-repository URL here before final submission.
