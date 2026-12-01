# PharmaLead AI – System Architecture & API Reference

## 1. High-Level Architecture

```mermaid
flowchart LR
    subgraph Client ["Frontend (React + Vite + Tailwind + Recharts)"]
        UI["14 Role-Aware SaaS Views"]
        AuthCtx["JWT Auth & RBAC Guard"]
    end

    subgraph API ["Backend (Python FastAPI)"]
        Routers["REST API Routers (/api/*)"]
        Auth["JWT + Bcrypt Security"]
        NLP["OCR & NLP Enrichment Engine"]
        Dup["Duplicate Detection & Merge"]
        ML["Scikit-learn + Explainable Scoring"]
        Assign["Intelligent Territory & Workload Assignment"]
        GenAI["AI Sales Assistant + MLR Compliance Guardrail"]
    end

    subgraph Storage ["Persistence & Artifacts"]
        DB[("SQLite / PostgreSQL via SQLAlchemy")]
        Model[("Trained ML Pipeline (.joblib)")]
    end

    UI --> AuthCtx --> Routers
    Routers --> Auth
    Routers --> NLP
    Routers --> Dup
    Routers --> ML
    Routers --> Assign
    Routers --> GenAI
    ML --> Model
    Routers --> DB
```

## 2. Core Data Flow

1. **Omnichannel Capture (`POST /api/leads`, `/api/leads/import`, `/api/leads/ingest`, `/api/leads/ocr-extract`)**:
   - Captures HCP and institutional leads from web forms, conferences, webinars, field reps, CSV/JSON imports, CRM webhooks, and uploaded business cards/documents.
   - Runs OCR (Tesseract if present, automatic template/text fallback otherwise) and NLP entity/therapeutic extraction.
   - Runs duplicate detection across email, phone, and normalized organization + contact name.
2. **Explainable Qualification (`services/scoring_engine.py`)**:
   - Combines a trained Scikit-learn `GradientBoostingClassifier` / `LogisticRegression` conversion probability model with Admin-configurable business criteria weights (`ScoringConfig`).
   - Persists `score` (`0-100`), `priority` (`High`/`Medium`/`Low`), `ml_conversion_probability`, and factor-level JSON `score_explanation`.
3. **Intelligent Assignment (`services/assignment_engine.py`)**:
   - Scores available sales representatives on Territory match, Therapeutic specialization, Segment expertise, Workload headroom, Previous org relationship, and Win rate.
   - Prevents duplicate concurrent assignments and records `assigned_at` to calculate **Average Assignment Time**.
4. **Opportunity Acceleration & Compliance (`services/ai_assistant.py`)**:
   - Generates Lead Summaries, Next Best Actions (action + channel + timeline), Meeting Prep Briefs, Risk Alerts, and Editable Email Drafts.
   - Enforces `consent_status == "Opted In"` and checks drafts for Medical-Legal-Regulatory (MLR) promotional compliance violations before approval/logging.

## 3. REST API Summary

Interactive Swagger documentation is served automatically at `http://localhost:8000/docs`.

| Domain | Endpoints |
|---|---|
| Auth | `POST /api/auth/login`, `GET /api/auth/me` |
| Leads & Capture | `GET /api/leads`, `POST /api/leads`, `GET/PATCH/DELETE /api/leads/{id}`, `POST /api/leads/check-duplicate`, `POST /api/leads/merge`, `POST /api/leads/ocr-extract`, `POST /api/leads/import`, `POST /api/leads/ingest`, `POST /api/leads/{id}/activities`, `POST /api/leads/{id}/followups`, `PATCH /api/followups/{id}`, `GET /api/leads/export/csv` |
| Qualification | `POST /api/leads/{id}/rescore`, `POST /api/qualification/recalculate-all` |
| Assignment | `GET /api/assignments/recommendations/{lead_id}`, `POST /api/assignments/auto/{lead_id}`, `POST /api/assignments/manual`, `GET /api/assignments/history`, `GET /api/representatives` |
| Opportunities | `GET /api/opportunities`, `POST /api/opportunities`, `PATCH /api/opportunities/{id}`, `GET /api/opportunities/export/csv` |
| AI Assistant | `POST /api/assistant/insights/{lead_id}`, `POST /api/assistant/email-draft/{lead_id}`, `POST /api/assistant/compliance-check`, `POST /api/assistant/chat` |
| Analytics & Dashboard | `GET /api/analytics/dashboard`, `GET /api/analytics/reports`, `GET /api/analytics/export/csv` |
| Notifications | `GET /api/notifications`, `PATCH /api/notifications/{id}/read`, `POST /api/notifications/read-all` |
| Admin & Settings | `GET/POST/PATCH /api/users`, `GET /api/audit-logs`, `GET/PUT /api/settings/scoring`, `GET/PUT /api/settings/system` |
