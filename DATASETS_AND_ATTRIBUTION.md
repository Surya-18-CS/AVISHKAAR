# Datasets, Models, and Third-Party Attributions

## 1. Dataset Sources
- **Synthetic Pharmaceutical Lead & Conversion Training Dataset (`backend/app/services/scoring_engine.py`)**:
  - Generated deterministically in-app (`random_state=42`, 600 synthetic B2B/HCP pharmaceutical lead records) representing realistic Indian and global healthcare organizations (multispecialty hospitals, diagnostic laboratories, clinics, pharmacies, distributors, and research institutes) across oncology, cardiology, diagnostics, vaccines, immunology, and neurology.
  - No real patient data, Protected Health Information (PHI), or proprietary CRM exports are used.
- **Demo Seed Dataset (`backend/app/seed.py`)**:
  - 28 realistic sample leads, 18 healthcare organizations, 6 regional sales representatives (Bengaluru, Mumbai, Delhi NCR, Hyderabad, Chennai, Pune), active and stalled opportunities, follow-up tasks, notifications, and audit trails.
  - Includes the reference case: **ABC Multispecialty Hospital (Bengaluru)** requesting an **Oncology Diagnostics Portfolio** demo.
- **Sample Import & OCR Files (`sample_data/`)**:
  - `sample_leads_import.csv`: Multi-channel lead import sample.
  - `original_hospital_leads_synthetic.csv`: 16 original, import-ready synthetic hospital lead records. All names, organizations, email addresses (`.example`), and phone numbers are placeholders; consent is `Pending`. Do not treat these as real prospects or use them for outreach.
  - `business_card_oncology_bengaluru.png` & `business_card_diagnostics_mumbai.png`: Programmatically generated demo business cards for OCR testing.

## 2. Public Hospital Facility Data
- **OpenStreetMap (OSM) hospital facilities**: For real, publicly mapped facility names and locations in India, use [Overpass Turbo](https://overpass-turbo.eu/) with the query below. Results depend on community mapping and may be incomplete or out of date; verify each facility before business use.

  ```overpass
  [out:csv(::id,::type,name,addr:city,addr:state,::lat,::lon;true;",")][timeout:60];
  area["ISO3166-1"="IN"][admin_level=2]->.india;
  (
    nwr["amenity"="hospital"](area.india);
    nwr["healthcare"="hospital"](area.india);
  );
  out center;
  ```

- OSM's [hospital tagging reference](https://wiki.openstreetmap.org/wiki/Tag:amenity%3Dhospital) describes the facility tag. Data is licensed under the [Open Database License (ODbL)](https://www.openstreetmap.org/copyright); attribute OpenStreetMap and its contributors and follow the ODbL when redistributing adapted database data.
- OSM facility data is not a sales-lead dataset: it does not supply verified decision-maker contacts, product interest, purchase intent, deal values, or marketing consent. Do not infer consent or invent contact details to fill the CRM import template. The synthetic CSV above is the safe app-importable demonstration dataset.

## 3. AI/ML & Software Attributions
- **Scikit-learn** (BSD-3-Clause): Logistic Regression / Gradient Boosting pipeline for conversion probability prediction.
- **FastAPI** (MIT), **SQLAlchemy** (MIT), **Pydantic** (MIT), **Uvicorn** (BSD-3-Clause).
- **Passlib / Bcrypt** & **python-jose** (MIT): Password hashing and JWT authentication.
- **Pillow** (HPND) & **pytesseract** (Apache-2.0): Business card image handling and optional local Tesseract OCR.
- **React** (MIT), **Vite** (MIT), **Tailwind CSS** (MIT), **React Router** (MIT), **Recharts** (MIT), **Lucide React** (ISC).
