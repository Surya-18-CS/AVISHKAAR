import json
import os
from pathlib import Path
from datetime import date
from io import BytesIO
from types import SimpleNamespace
import pytest
import pymupdf
from PIL import Image
from sqlalchemy import create_engine, text

TEST_DB = Path(__file__).resolve().parent / "test_pharmalead.db"
if TEST_DB.exists():
    TEST_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.services.assignment_engine import representative_distance_km  # noqa: E402
from app.services import assignment_ai  # noqa: E402
from app.services import license_verification  # noqa: E402
from app.user_migrations import migrate_user_profile_schema  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def cleanup_test_db():
    yield
    if TEST_DB.exists():
        try:
            TEST_DB.unlink()
        except Exception:
            pass


def _login(client: TestClient, email: str, password: str) -> dict:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_end_to_end_backend_workflow():
    with TestClient(app) as client:
        # 1. Unified Frontend + Health + Auth RBAC
        root_html = client.get("/")
        assert root_html.status_code == 200
        assert "PharmaLead AI" in root_html.text
        assert client.get("/api/health").status_code == 200

        admin_hdrs = _login(client, "admin@pharmalead.ai", "Admin@123")
        manager_hdrs = _login(client, "manager@pharmalead.ai", "Manager@123")
        rep_hdrs = _login(client, "rep@pharmalead.ai", "Rep@123")

        assert client.get("/api/users", headers=rep_hdrs).status_code == 403
        assert client.get("/api/users", headers=admin_hdrs).status_code == 200

        # 2. Dashboard KPIs & seeded flagship lead
        dash = client.get("/api/analytics/dashboard", headers=manager_hdrs)
        assert dash.status_code == 200
        kpis = dash.json()["kpis"]
        assert kpis["total_leads"] >= 26
        assert kpis["stalled_opportunities_count"] >= 3

        leads = client.get("/api/leads", headers=admin_hdrs).json()
        abc = next(l for l in leads if "ABC Multispecialty" in l["organization_name"])
        assert abc["score"] >= 75
        assert abc["priority"] == "High"

        # 3. Assignment recommendation
        recs = client.get(f"/api/assignments/recommendations/{abc['id']}", headers=manager_hdrs).json()
        assert len(recs["candidates"]) > 0
        assert recs["candidates"][0]["territory"] == "South - Bengaluru"

        # 4. Duplicate check, lead creation, follow-up, and opportunity lifecycle
        dup_check = client.post(
            "/api/leads/check-duplicate",
            headers=admin_hdrs,
            json={"email": abc["email"], "phone": abc["phone"]},
        )
        assert dup_check.json()["has_duplicates"] is True

        new_lead_resp = client.post(
            "/api/leads",
            headers=admin_hdrs,
            json={
                "lead_type": "Institution",
                "contact_name": "Dr. Test Researcher",
                "email": "test.research@biomed.org",
                "phone": "+91-99887-76655",
                "organization_name": "BioMed Test Institute",
                "organization_type": "Research Institution",
                "specialty": "Oncology",
                "product_interest": "Targeted Biologics",
                "estimated_value": 4500000,
                "purchase_intent": "Demo Request",
                "location": "Bengaluru",
                "lead_source": "Website & Landing Pages",
                "consent_status": "Opted In",
                "preferred_channel": "Virtual Meeting",
                "auto_assign": True,
            },
        )
        assert new_lead_resp.status_code == 201, new_lead_resp.text
        created = new_lead_resp.json()
        assert created["score"] > 0
        assert len(created["score_explanation"]) == 7

        # Follow-up creation & completion
        fu_resp = client.post(
            f"/api/leads/{created['id']}/followups",
            headers=admin_hdrs,
            json={
                "title": "Oncology Demo Call",
                "channel": "Virtual Meeting",
                "due_date": "2026-12-05T10:00:00Z",
            },
        )
        assert fu_resp.status_code == 200
        fu_id = fu_resp.json()["id"]
        assert client.patch(f"/api/leads/followups/{fu_id}", headers=admin_hdrs, json={"status": "Completed"}).status_code == 200

        # Opportunity creation & stage transition
        opp_resp = client.post("/api/opportunities", headers=admin_hdrs, json={"lead_id": created["id"]})
        assert opp_resp.status_code == 201
        opp_id = opp_resp.json()["id"]
        assert client.patch(f"/api/opportunities/{opp_id}", headers=admin_hdrs, json={"stage": "Scientific Demo"}).status_code == 200

        # 5. AI Assistant & Compliance Check
        insights = client.post(f"/api/assistant/insights/{created['id']}", headers=admin_hdrs)
        assert insights.status_code == 200
        assert "next_best_action" in insights.json()

        bad_compliance = client.post(
            "/api/assistant/compliance-check",
            headers=admin_hdrs,
            json={"subject": "Offer", "body": "Our drug offers a guaranteed cure with no side effects!"},
        )
        assert bad_compliance.json()["can_send"] is False
        assert len(bad_compliance.json()["violations"]) >= 2

        # 6. OCR Fallback extraction (raw text + generated PNG card)
        ocr_resp = client.post(
            "/api/leads/ocr-extract",
            headers=admin_hdrs,
            data={"raw_text": "Dr. Meera Iyer\nmeera@lab.org\n+91-98400-11223\nChennai Diagnostics Lab\nOncology PCR Demo"},
        )
        assert ocr_resp.status_code == 200
        assert ocr_resp.json()["extracted_fields"]["email"] == "meera@lab.org"

        card_path = Path(__file__).resolve().parents[2] / "sample_data" / "business_card_oncology_bengaluru.png"
        with open(card_path, "rb") as f:
            png_ocr = client.post(
                "/api/leads/ocr-extract",
                headers=admin_hdrs,
                files={"file": ("business_card_oncology_bengaluru.png", f, "image/png")},
            )
            assert png_ocr.status_code == 200
            assert png_ocr.json()["extracted_fields"]["specialty"] == "Oncology"

        # 7. CSV exports & reports
        assert client.get("/api/leads/export/csv", headers=admin_hdrs).status_code == 200
        assert client.get("/api/opportunities/export/csv", headers=admin_hdrs).status_code == 200
        assert client.get("/api/analytics/export/csv", headers=admin_hdrs).status_code == 200
        assert client.get("/api/analytics/reports", headers=admin_hdrs).status_code == 200

        # Clean up test lead
        assert client.delete(f"/api/leads/{created['id']}", headers=admin_hdrs).status_code == 200


def test_sqlite_persistence_across_restart():
    with TestClient(app) as client1:
        hdrs = _login(client1, "admin@pharmalead.ai", "Admin@123")
        r = client1.post(
            "/api/leads",
            headers=hdrs,
            json={
                "lead_type": "HCP",
                "contact_name": "Dr. Persist Check",
                "email": "persist.check@hospital.org",
                "phone": "+91-91111-22222",
                "organization_name": "Persistence Test Hospital",
                "organization_type": "Hospital",
                "specialty": "Cardiology",
                "product_interest": "Cardiac Biologics",
                "estimated_value": 2200000,
                "purchase_intent": "Quotation Request",
                "location": "Mumbai",
                "lead_source": "Website & Landing Pages",
                "consent_status": "Opted In",
                "preferred_channel": "Email",
            },
        )
        assert r.status_code == 201
        lead_id = r.json()["id"]

    with TestClient(app) as client2:
        hdrs2 = _login(client2, "admin@pharmalead.ai", "Admin@123")
        fetched = client2.get(f"/api/leads/{lead_id}", headers=hdrs2)
        assert fetched.status_code == 200
        assert fetched.json()["organization_name"] == "Persistence Test Hospital"
        assert client2.delete(f"/api/leads/{lead_id}", headers=hdrs2).status_code == 200


def test_mystery_challenge_two_reps_on_leave():
    with TestClient(app) as client:
        mgr_hdrs = _login(client, "manager@pharmalead.ai", "Manager@123")
        reps = client.get("/api/representatives", headers=mgr_hdrs).json()
        karthik = next(r for r in reps if "Karthik" in r["name"])
        raghav = next(r for r in reps if "Raghav" in r["name"])

        # Put two representatives on leave (triggers automatic handover of their high-priority leads)
        r1 = client.patch(
            f"/api/representatives/{karthik['id']}",
            headers=mgr_hdrs,
            json={"availability": "On Leave"},
        )
        assert r1.status_code == 200
        assert len(r1.json()["reassigned_high_priority_leads"]) > 0
        assert len(r1.json()["reassigned_leads"]) >= len(r1.json()["reassigned_high_priority_leads"])

        r2 = client.patch(
            f"/api/representatives/{raghav['id']}",
            headers=mgr_hdrs,
            json={"availability": "On Leave"},
        )
        assert r2.status_code == 200
        assert len(r2.json()["reassigned_high_priority_leads"]) > 0

        # Assign remaining unassigned high-priority leads while both reps are on leave
        bulk = client.post("/api/assignments/assign-high-priority", headers=mgr_hdrs)
        assert bulk.status_code == 200
        res = bulk.json()
        assert len(res["on_leave_reps"]) == 2
        assert res["assigned_count"] >= 3

        # Verify open leads are not left assigned to an On-Leave rep.
        on_leave_ids = {karthik["id"], raghav["id"]}
        all_leads = client.get("/api/leads?priority=High", headers=mgr_hdrs).json()
        for lead in all_leads:
            if lead["status"] in ("New", "Contacted", "Qualified"):
                assert lead["assigned_rep_id"] not in on_leave_ids, f"{lead['lead_code']} still assigned to On-Leave rep!"

        rejected_manual_assignment = client.post(
            "/api/assignments/manual",
            headers=mgr_hdrs,
            json={"lead_id": all_leads[0]["id"], "rep_id": karthik["id"], "reason": "Override test"},
        )
        assert rejected_manual_assignment.status_code == 409

        history = client.get("/api/assignments/history", headers=mgr_hdrs).json()
        leave_handover = next(item for item in history if item["assignment_type"] == "Leave Handover")
        assert leave_handover["lead_location"]
        assert leave_handover["priority"] == "High"
        assert leave_handover["previous_rep_name"]
        admin_hdrs = _login(client, "admin@pharmalead.ai", "Admin@123")
        admin_notifications = client.get("/api/notifications", headers=admin_hdrs).json()["items"]
        assert any("Leave Handover Update" in item["title"] for item in admin_notifications)


def test_openai_assignment_uses_anonymized_payload_and_eligible_rep(monkeypatch):
    monkeypatch.setattr(assignment_ai.settings, "OPENAI_API_KEY", "test-api-key")
    captured_request = {}

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            assignment_data = json.loads(
                captured_request["json"]["messages"][1]["content"]
            )
            assignments = [
                {
                    "lead_key": lead["lead_key"],
                    "rep_key": lead["eligible_rep_keys"][0],
                }
                for lead in assignment_data["leads"]
                if lead["eligible_rep_keys"]
            ]
            return {
                "choices": [{
                    "message": {
                        "content": json.dumps({"assignments": assignments})
                    }
                }]
            }

    def fake_post(_url, **kwargs):
        captured_request.update(kwargs)
        return FakeResponse()

    monkeypatch.setattr(assignment_ai.requests, "post", fake_post)

    with TestClient(app) as client:
        admin_hdrs = _login(client, "admin@pharmalead.ai", "Admin@123")
        lead_resp = client.post(
            "/api/leads",
            headers=admin_hdrs,
            json={
                "lead_type": "Institution",
                "contact_name": "Private Assignment Contact",
                "email": "private.assignment@example.org",
                "phone": "+91-90000-00001",
                "organization_name": "Private Assignment Hospital",
                "organization_type": "Hospital",
                "specialty": "Cardiology",
                "product_interest": "Cardiac Portfolio",
                "estimated_value": 1000000,
                "purchase_intent": "Demo Request",
                "location": "Shivamogga",
                "lead_source": "Website",
                "consent_status": "Opted In",
                "preferred_channel": "Email",
                "auto_assign": False,
            },
        )
        assert lead_resp.status_code == 201, lead_resp.text
        lead_id = lead_resp.json()["id"]
        recommendations = client.get(
            f"/api/assignments/recommendations/{lead_id}",
            headers=admin_hdrs,
        )
        assert recommendations.status_code == 200
        eligible_rep_ids = {
            candidate["rep_id"]
            for candidate in recommendations.json()["candidates"]
        }

        response = client.post(
            f"/api/assignments/auto/{lead_id}",
            headers=admin_hdrs,
        )

    assert response.status_code == 200, response.text
    assert response.json()["selection_source"] == "OpenAI"
    sent_payload = captured_request["json"]["messages"][1]["content"]
    for private_value in (
        "Private Assignment Contact",
        "private.assignment@example.org",
        "+91-90000-00001",
        "Private Assignment Hospital",
    ):
        assert private_value not in sent_payload
    assert response.json()["rep_id"] in eligible_rep_ids


def _licence_pdf(hospital_name: str, licence_id: str) -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        f"Hospital Licence\n{hospital_name}\nRegistration number: {licence_id}\n"
        f"Expiry date: 31/12/{date.today().year + 2}",
    )
    result = document.tobytes()
    document.close()
    return result


def test_license_verifier_flags_mismatches_and_expired_document():
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Other Clinic\nRegistration number: DIFFERENT-ID\nExpiry date: 01/01/2020")
    pdf = document.tobytes()
    document.close()
    result = license_verification.verify_license_document(
        pdf,
        "application/pdf",
        "Expected Hospital",
        "KPME-EXPECTED-1",
    )
    assert result["checks"]["hospital_name"]["state"] == "mismatch"
    assert result["checks"]["license_id"]["state"] == "mismatch"
    assert result["checks"]["expiry_date"]["state"] == "expired"
    assert "does not verify" in result["authenticity_notice"]


def test_hospital_application_can_be_submitted_without_licence_document():
    with TestClient(app) as client:
        form = {
            "hospital_name": "No Upload Test Hospital",
            "license_id": "KPME-NO-UPLOAD-1",
            "email": "no.upload.hospital@example.org",
            "phone": "+91 98765 12345",
            "address": "42 Test Road, Bengaluru, Karnataka 560001",
            "applicant_password": "HospitalSecure#2026",
            "password_confirmation": "HospitalSecure#2026",
        }
        submitted = client.post("/api/hospital-applications", data=form)
        assert submitted.status_code == 201, submitted.text
        record = submitted.json()
        assert record["status"] == "Pending Verification"
        assert record["ai_screening"]["status"] == "manual_review"
        assert record["ai_screening"]["label"] == "Licence document not provided"

        admin = _login(client, "admin@pharmalead.ai", "Admin@123")
        detail = client.get(
            f"/api/hospital-applications/{record['application_number']}",
            headers=admin,
        )
        assert detail.status_code == 200, detail.text
        assert detail.json()["document"] is None


def test_hospital_applications_route_to_local_reps_and_rep_verification_enables_portal():
    with TestClient(app) as client:
        form = {
            "hospital_name": "Territory Routing Test Hospital",
            "license_id": "KPME-TERRITORY-1",
            "email": "territory.routing@example.org",
            "phone": "+91 98765 12345",
            "address": "42 Test Road, Bengaluru, Karnataka 560001",
            "applicant_password": "HospitalSecure#2026",
            "password_confirmation": "HospitalSecure#2026",
        }
        submitted = client.post("/api/hospital-applications", data=form)
        assert submitted.status_code == 201, submitted.text
        application_number = submitted.json()["application_number"]
        mumbai_form = {
            **form,
            "hospital_name": "Mumbai Territory Routing Test Hospital",
            "license_id": "KPME-TERRITORY-2",
            "email": "territory.routing.mumbai@example.org",
            "address": "12 Test Road, Mumbai, Maharashtra 400001",
        }
        mumbai_submitted = client.post("/api/hospital-applications", data=mumbai_form)
        assert mumbai_submitted.status_code == 201, mumbai_submitted.text
        mumbai_application_number = mumbai_submitted.json()["application_number"]

        bengaluru_rep = _login(client, "rep@pharmalead.ai", "Rep@123")
        mumbai_rep = _login(client, "sneha.rep@pharmalead.ai", "Rep@123")
        admin = _login(client, "admin@pharmalead.ai", "Admin@123")
        own_queue = client.get("/api/hospital-applications", headers=bengaluru_rep)
        assert own_queue.status_code == 200, own_queue.text
        assert application_number in {row["application_number"] for row in own_queue.json()}
        assert mumbai_application_number not in {row["application_number"] for row in own_queue.json()}
        mumbai_queue = client.get("/api/hospital-applications", headers=mumbai_rep)
        assert mumbai_queue.status_code == 200, mumbai_queue.text
        assert application_number not in {row["application_number"] for row in mumbai_queue.json()}
        assert mumbai_application_number in {row["application_number"] for row in mumbai_queue.json()}
        mumbai_detail = client.get(
            f"/api/hospital-applications/{mumbai_application_number}",
            headers=admin,
        )
        assert mumbai_detail.status_code == 200, mumbai_detail.text
        assert mumbai_detail.json()["assigned_rep"]["email"] == "sneha.rep@pharmalead.ai"

        application_path = f"/api/hospital-applications/{application_number}"
        assert client.get(application_path, headers=mumbai_rep).status_code == 404
        unconfirmed = client.patch(
            application_path,
            headers=bengaluru_rep,
            json={"status": "Approved", "status_note": "Checked the state registry."},
        )
        assert unconfirmed.status_code == 422
        approved = client.patch(
            application_path,
            headers=bengaluru_rep,
            json={
                "status": "Approved",
                "status_note": "Confirmed active registration with the state issuing authority.",
                "manual_verification_confirmed": True,
            },
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["portal_access_enabled"] is True
        assert approved.json()["status"] == "Approved"

        hospital = _login(client, form["email"], form["applicant_password"])
        portal = client.get("/api/hospital-applications/portal/me", headers=hospital)
        assert portal.status_code == 200, portal.text
        assert portal.json()["application_number"] == application_number


def test_hospital_registration_verification_corrections_and_approved_portal(monkeypatch):
    with TestClient(app) as client:
        admin = _login(client, "admin@pharmalead.ai", "Admin@123")
        rep = _login(client, "rep@pharmalead.ai", "Rep@123")
        hospital_name = "Workflow Test Hospital"
        licence_id = "KPME-WF-2601"
        pdf = _licence_pdf(hospital_name, licence_id)
        form = {
            "hospital_name": hospital_name,
            "license_id": licence_id,
            "email": "workflow.hospital@example.org",
            "phone": "+91 98765 12345",
            "address": "42 Test Road, Bengaluru, Karnataka 560001",
            "applicant_password": "HospitalSecure#2026",
            "password_confirmation": "HospitalSecure#2026",
        }
        submitted = client.post(
            "/api/hospital-applications",
            data=form,
            files={"license_document": ("hospital-license.pdf", pdf, "application/pdf")},
        )
        assert submitted.status_code == 201, submitted.text
        record = submitted.json()
        app_id = record["application_number"]
        assert app_id.startswith(f"HOSP-{date.today().year}-")
        assert record["status"] == "Pending Verification"
        assert record["portal_access_enabled"] is False
        assert record["submitted_at"]
        assert record["ai_screening"]["status"] == "potential_match"
        assert record["ocr_status"] == "not_needed"
        assert "does not verify" in record["verification_notice"]
        admin_notifications = client.get("/api/notifications", headers=admin).json()["items"]
        assert any(
            item["category"] == "Hospital Application" and app_id in item["message"]
            for item in admin_notifications
        )

        tracked = client.get(f"/api/hospital-applications/track/{app_id}")
        assert tracked.status_code == 200
        assert tracked.json()["hospital_name"] == hospital_name
        assert tracked.json()["status"] == "Pending Verification"
        assert tracked.json()["admin_remarks"] is None
        assert tracked.json()["ai_screening"]["status"] == "potential_match"

        pending_login = client.post(
            "/api/auth/login",
            json={"email": form["email"], "password": form["applicant_password"]},
        )
        assert pending_login.status_code == 401
        assert client.get("/api/hospital-applications", headers=rep).status_code == 403

        listed = client.get("/api/hospital-applications", headers=admin)
        assert listed.status_code == 200
        row = next(item for item in listed.json() if item["application_number"] == app_id)
        assert row["license_id"] == licence_id
        detail = client.get(f"/api/hospital-applications/{app_id}", headers=admin)
        assert detail.status_code == 200
        assert detail.json()["territory"] == "South - Bengaluru"
        assert detail.json()["ai_screening"]["status"] == "potential_match"
        assert detail.json()["recommended_rep"] is not None
        document_meta = detail.json()["document"]
        checks = document_meta["verification_result"]["checks"]
        assert checks["license_id"]["state"] == "match"
        assert checks["hospital_name"]["state"] == "match"
        assert checks["expiry_date"]["state"] == "match"
        assert "does not verify" in document_meta["verification_result"]["authenticity_notice"]

        document_path = f"/api/hospital-applications/{app_id}/documents/{document_meta['id']}"
        assert client.get(document_path).status_code == 401
        downloaded = client.get(document_path, headers=admin)
        assert downloaded.status_code == 200
        assert downloaded.content == pdf
        assert downloaded.headers["content-type"] == "application/pdf"

        rejected_role_update = client.patch(
            f"/api/hospital-applications/{app_id}",
            headers=rep,
            json={"status": "Approved", "manual_verification_confirmed": True},
        )
        assert rejected_role_update.status_code == 403
        no_manual_check = client.patch(
            f"/api/hospital-applications/{app_id}",
            headers=admin,
            json={"status": "Approved", "status_note": "Looks okay"},
        )
        assert no_manual_check.status_code == 422

        correction = client.patch(
            f"/api/hospital-applications/{app_id}",
            headers=admin,
            json={"status": "Correction Required", "status_note": "Please correct the registration number."},
        )
        assert correction.status_code == 200, correction.text
        assert client.get(f"/api/hospital-applications/track/{app_id}").json()["admin_remarks"] == "Please correct the registration number."

        corrected_id = "KPME-WF-2601-R1"
        corrected_pdf = _licence_pdf(hospital_name, corrected_id)
        corrections = client.post(
            f"/api/hospital-applications/{app_id}/corrections",
            data={
                "email": form["email"],
                "hospital_name": hospital_name,
                "license_id": corrected_id,
                "phone": form["phone"],
                "address": form["address"],
                "applicant_password": "",
                "password_confirmation": "",
            },
            files={"license_document": ("corrected-license.pdf", corrected_pdf, "application/pdf")},
        )
        assert corrections.status_code == 200, corrections.text
        assert corrections.json()["status"] == "Pending Verification"
        assert client.get(f"/api/hospital-applications/{app_id}", headers=admin).json()["documents"][0]["filename"] == "corrected-license.pdf"
        updated_notifications = client.get("/api/notifications", headers=admin).json()["items"]
        assert any(item["title"] == f"Hospital application updated: {hospital_name}" for item in updated_notifications)

        approved = client.patch(
            f"/api/hospital-applications/{app_id}",
            headers=admin,
            json={
                "status": "Approved",
                "status_note": "Registration checked against issuing authority records.",
                "manual_verification_confirmed": True,
            },
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["portal_access_enabled"] is True
        assert approved.json()["assigned_rep"] is not None
        assert approved.json()["assigned_rep"]["territory"].startswith("South - ")
        assert client.get(f"/api/hospital-applications/track/{app_id}").json()["status"] == "Approved"

        hospital_headers = _login(client, form["email"], form["applicant_password"])
        portal = client.get("/api/hospital-applications/portal/me", headers=hospital_headers)
        assert portal.status_code == 200, portal.text
        assert portal.json()["hospital_name"] == hospital_name
        assert portal.json()["license_id"] == corrected_id


        assert client.get("/api/hospital-applications", headers=hospital_headers).status_code == 403
        assert client.get("/api/users", headers=hospital_headers).status_code == 403
        assert client.get("/api/leads", headers=hospital_headers).status_code == 403
        assigned_rep_headers = _login(client, approved.json()["assigned_rep"]["email"], "Rep@123")
        rep_notifications = client.get("/api/notifications", headers=assigned_rep_headers).json()["items"]
        assert any(item["title"] == f"Hospital assigned: {hospital_name}" for item in rep_notifications)

        history = client.get(f"/api/hospital-applications/{app_id}", headers=admin).json()["verification_history"]
        assert {event["event_type"] for event in history} >= {"application_submitted", "corrections_submitted", "application_approved"}

        image = Image.new("RGB", (120, 60), "white")
        image_buffer = BytesIO()
        image.save(image_buffer, format="PNG")
        monkeypatch.setattr(license_verification, "_run_ocr", lambda _image: f"Image OCR Hospital\n{corrected_id}\nExpiry date 31/12/{date.today().year + 2}")
        image_application = client.post(
            "/api/hospital-applications",
            data={
                **form,
                "hospital_name": "Image OCR Hospital",
                "license_id": corrected_id,
                "email": "image.ocr@example.org",
            },
            files={"license_document": ("image-license.png", image_buffer.getvalue(), "image/png")},
        )
        assert image_application.status_code == 201, image_application.text
        image_app_id = image_application.json()["application_number"]
        image_checks = client.get(f"/api/hospital-applications/{image_app_id}", headers=admin).json()["document"]["verification_result"]["checks"]
        assert image_checks["license_id"]["state"] == "match"
        assert image_checks["hospital_name"]["state"] == "match"

        bad_upload = client.post(
            "/api/hospital-applications",
            data={
                **form,
                "email": "fake.document@example.org",
            },
            files={"license_document": ("fake.png", b"not a png image", "image/png")},
        )
        assert bad_upload.status_code == 400

        rejected = client.patch(
            f"/api/hospital-applications/{image_app_id}",
            headers=admin,
            json={"status": "Rejected", "status_note": "The registration could not be confirmed."},
        )
        assert rejected.status_code == 200
        rejected_track = client.get(f"/api/hospital-applications/track/{image_app_id}").json()
        assert rejected_track["status"] == "Rejected"
        assert rejected_track["admin_remarks"] == "The registration could not be confirmed."


def test_staff_registration_requires_admin_approval_and_unique_employee_ids():
    with TestClient(app) as client:
        rep_email = "signup.rep@example.org"
        rep_payload = {
            "name": "Signup Representative",
            "employee_id": "7412",
            "email": rep_email,
            "phone": "+91 98765 43210",
            "role": "rep",
            "street_address": "12 Market Road",
            "locality": "Malleshwaram",
            "city": "Bengaluru",
            "taluk": "Bengaluru North",
            "district": "Bengaluru Urban",
            "state": "Karnataka",
            "password": "SignupSecure#2026",
            "password_confirmation": "SignupSecure#2026",
        }
        registered_rep = client.post("/api/auth/register", json=rep_payload)
        assert registered_rep.status_code == 201, registered_rep.text
        assert registered_rep.json()["status"] == "Pending Approval"

        pending_login = client.post(
            "/api/auth/login",
            json={"email": rep_email, "password": rep_payload["password"]},
        )
        assert pending_login.status_code == 403

        duplicate_id = {**rep_payload, "email": "signup.rep2@example.org"}
        assert client.post("/api/auth/register", json=duplicate_id).status_code == 409
        invalid_admin = {**rep_payload, "employee_id": "7414", "role": "admin"}
        assert client.post("/api/auth/register", json=invalid_admin).status_code == 422

        admin = _login(client, "admin@pharmalead.ai", "Admin@123")
        users = client.get("/api/users", headers=admin)
        assert users.status_code == 200
        rep = next(user for user in users.json() if user["email"] == rep_email)
        assert rep["employee_id"] == "7412"
        assert rep["city"] == "Bengaluru"
        assert rep["taluk"] == "Bengaluru North"
        assert rep["is_active"] is False
        assert rep["is_approved"] is False
        assert rep["rep_id"] is not None

        manager_headers = _login(client, "manager@pharmalead.ai", "Manager@123")
        lead = next(
            item for item in client.get("/api/leads", headers=manager_headers).json()
            if item["priority"] == "High"
        )
        recommendations = client.get(
            f"/api/assignments/recommendations/{lead['id']}",
            headers=manager_headers,
        ).json()["candidates"]
        assert all(candidate["email"] != rep_email for candidate in recommendations)

        manager = client.post(
            "/api/auth/register",
            json={
                "name": "Signup Manager",
                "employee_id": "7413",
                "email": "signup.manager@example.org",
                "phone": "+91 91234 56789",
                "role": "manager",
                "password": "ManagerSecure#2026",
                "password_confirmation": "ManagerSecure#2026",
            },
        )
        assert manager.status_code == 201, manager.text
        assert client.post(
            "/api/auth/login",
            json={"email": "signup.manager@example.org", "password": "ManagerSecure#2026"},
        ).status_code == 403

        approved = client.patch(f"/api/users/{rep['id']}", headers=admin, json={"is_active": True})
        assert approved.status_code == 200, approved.text
        approved_user = next(
            user for user in client.get("/api/users", headers=admin).json()
            if user["email"] == rep_email
        )
        assert approved_user["is_approved"] is True
        assert client.post(
            "/api/auth/login",
            json={"email": rep_email, "password": rep_payload["password"]},
        ).status_code == 200
        recommendations = client.get(
            f"/api/assignments/recommendations/{lead['id']}",
            headers=manager_headers,
        ).json()["candidates"]
        assert any(candidate["email"] == rep_email for candidate in recommendations)


def test_assignment_distance_prefers_nearby_karnataka_representatives():
    def representative(city):
        return SimpleNamespace(
            user=SimpleNamespace(city=city, locality=None),
            territory="South - Shivamogga",
        )

    nearby = representative_distance_km(
        "Shivamogga, Karnataka",
        representative("Bhadravathi"),
    )
    distant = representative_distance_km(
        "Shivamogga, Karnataka",
        representative("Bengaluru"),
    )

    assert nearby is not None
    assert distant is not None
    assert nearby < 30
    assert nearby < distant


def test_existing_users_migration_marks_accounts_approved_by_default():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY)"))
        connection.execute(text("INSERT INTO users (id) VALUES (1)"))

    migrate_user_profile_schema(engine)
    with engine.connect() as connection:
        approved = connection.execute(
            text("SELECT is_approved FROM users WHERE id = 1")
        ).scalar_one()
    engine.dispose()

    assert approved == 1


def test_admin_can_change_own_login_email_and_password():
    with TestClient(app) as client:
        admin = _login(client, "admin@pharmalead.ai", "Admin@123")
        manager = _login(client, "manager@pharmalead.ai", "Manager@123")

        assert client.patch(
            "/api/auth/account",
            headers=manager,
            json={"current_password": "Manager@123", "new_email": "manager.new@example.com"},
        ).status_code == 403

        incorrect_password = client.patch(
            "/api/auth/account",
            headers=admin,
            json={"current_password": "WrongPassword", "new_password": "NewAdminPassword123!"},
        )
        assert incorrect_password.status_code == 403

        duplicate_email = client.patch(
            "/api/auth/account",
            headers=admin,
            json={"current_password": "Admin@123", "new_email": "manager@pharmalead.ai"},
        )
        assert duplicate_email.status_code == 409

        changed = client.patch(
            "/api/auth/account",
            headers=admin,
            json={
                "current_password": "Admin@123",
                "new_email": "admin.updated@example.com",
                "new_password": "NewAdminPassword123!",
            },
        )
        assert changed.status_code == 200, changed.text
        assert client.post(
            "/api/auth/login",
            json={"email": "admin@pharmalead.ai", "password": "Admin@123"},
        ).status_code == 401

        updated_login = client.post(
            "/api/auth/login",
            json={"email": "admin.updated@example.com", "password": "NewAdminPassword123!"},
        )
        assert updated_login.status_code == 200, updated_login.text
        updated_admin = {"Authorization": f"Bearer {updated_login.json()['access_token']}"}
        assert client.get("/api/auth/me", headers=updated_admin).json()["email"] == "admin.updated@example.com"

        restored = client.patch(
            "/api/auth/account",
            headers=updated_admin,
            json={"current_password": "NewAdminPassword123!", "new_email": "admin@pharmalead.ai"},
        )
        assert restored.status_code == 200, restored.text
