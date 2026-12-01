import hashlib

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from .database import SessionLocal
from .models import HospitalApplication, HospitalLicenceDocument, HospitalVerificationHistory


def migrate_hospital_schema(engine: Engine) -> None:
    """Add hospital onboarding columns and preserve documents from the earlier feature."""
    tables = set(inspect(engine).get_table_names())
    with engine.begin() as connection:
        if "hospital_applications" in tables:
            columns = {column["name"] for column in inspect(connection).get_columns("hospital_applications")}
            if "applicant_password_hash" not in columns:
                connection.execute(text(
                    "ALTER TABLE hospital_applications ADD COLUMN applicant_password_hash VARCHAR(255)"
                ))
            if "assigned_rep_id" not in columns:
                connection.execute(text(
                    "ALTER TABLE hospital_applications ADD COLUMN assigned_rep_id INTEGER "
                    "REFERENCES sales_representatives(id)"
                ))
            connection.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_hospital_applications_assigned_rep_id "
                "ON hospital_applications (assigned_rep_id)"
            ))
            connection.execute(text(
                "UPDATE hospital_applications SET status = 'Pending Verification' WHERE status = 'Pending Review'"
            ))
            connection.execute(text(
                "UPDATE hospital_applications SET status = 'Correction Required' "
                "WHERE status = 'More Information Required'"
            ))

        if "users" in tables:
            columns = {column["name"] for column in inspect(connection).get_columns("users")}
            if "hospital_application_id" not in columns:
                connection.execute(text(
                    "ALTER TABLE users ADD COLUMN hospital_application_id INTEGER "
                    "REFERENCES hospital_applications(id)"
                ))
            connection.execute(text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_hospital_application_id "
                "ON users (hospital_application_id)"
            ))

    if "hospital_applications" not in tables:
        return

    db = SessionLocal()
    try:
        for application in db.query(HospitalApplication).all():
            if not application.documents and application.license_pdf:
                data = bytes(application.license_pdf)
                filename = application.license_filename or "hospital-license.pdf"
                content_type = "application/pdf" if filename.lower().endswith(".pdf") else "application/octet-stream"
                db.add(HospitalLicenceDocument(
                    application_id=application.id,
                    filename=filename,
                    content_type=content_type,
                    file_size=len(data),
                    sha256=hashlib.sha256(data).hexdigest(),
                    document_data=data,
                    extraction_method="legacy_import",
                    ocr_status="not_run",
                    verification_result={"checks": {}, "notice": "Legacy document. Run verification to inspect it."},
                ))

            if not application.verification_history:
                db.add(HospitalVerificationHistory(
                    application_id=application.id,
                    event_type="legacy_import",
                    to_status=application.status,
                    remarks=application.status_note,
                    details={"source": "existing hospital application"},
                ))
        db.commit()
    finally:
        db.close()
